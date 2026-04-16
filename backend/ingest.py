import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .rag import add_chunks

SOURCES_DIR = Path("sources")
MANIFEST_PATH = Path("data/ingested.json")
CHUNK_SIZE = 400  # words
CHUNK_OVERLAP = 50  # words


# ---------------------------------------------------------------------------
# Manifest helpers
# ---------------------------------------------------------------------------

def _load_manifest() -> dict:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MANIFEST_PATH.exists():
        with open(MANIFEST_PATH) as f:
            return json.load(f)
    return {}


def _save_manifest(manifest: dict) -> None:
    with open(MANIFEST_PATH, "w") as f:
        json.dump(manifest, f, indent=2)


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def _chunk_text(text: str, source_meta: dict) -> list[dict]:
    words = text.split()
    chunks = []
    start = 0
    chunk_index = 0
    while start < len(words):
        end = min(start + CHUNK_SIZE, len(words))
        chunk_words = words[start:end]
        chunk_text = " ".join(chunk_words)
        chunk_id = hashlib.sha256(
            f"{source_meta.get('source', '')}-{chunk_index}".encode()
        ).hexdigest()
        metadata = {**source_meta, "chunk_index": chunk_index}
        chunks.append({"id": chunk_id, "text": chunk_text, "metadata": metadata})
        chunk_index += 1
        if end == len(words):
            break
        start = end - CHUNK_OVERLAP
    return chunks


# ---------------------------------------------------------------------------
# PDF ingestion
# ---------------------------------------------------------------------------

def _ingest_pdf(path: Path) -> list[dict]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    all_chunks = []
    for page_num, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if not text.strip():
            continue
        meta = {"source": path.name, "page": page_num + 1}
        all_chunks.extend(_chunk_text(text, meta))
    return all_chunks


# ---------------------------------------------------------------------------
# Plain text ingestion
# ---------------------------------------------------------------------------

def _ingest_text(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    meta = {"source": path.name}
    return _chunk_text(text, meta)


# ---------------------------------------------------------------------------
# Web ingestion
# ---------------------------------------------------------------------------

HEADERS = {"User-Agent": "MeditationGuideBot/1.0"}
BINARY_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".zip", ".exe", ".mp3", ".mp4"}


def _extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    body = soup.find("body") or soup
    text = body.get_text(separator=" ")
    return re.sub(r"\s+", " ", text).strip()


def _same_domain(base: str, url: str) -> bool:
    return urlparse(url).netloc == urlparse(base).netloc


def _is_binary_url(url: str) -> bool:
    path = urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in BINARY_EXTENSIONS)


def _ingest_url(url: str) -> list[dict]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"[ingest] Failed to fetch {url}: {e}")
        return []
    text = _extract_text(resp.text)
    if not text:
        return []
    meta = {"source": "web", "url": url}
    return _chunk_text(text, meta)


def _crawl_site(start_url: str, max_depth: int = 2) -> list[dict]:
    visited: set[str] = set()
    queue = [(start_url, 0)]
    all_chunks: list[dict] = []

    while queue:
        url, depth = queue.pop(0)
        if url in visited or depth > max_depth or _is_binary_url(url):
            continue
        visited.add(url)

        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
        except Exception as e:
            print(f"[ingest] Failed to fetch {url}: {e}")
            continue

        text = _extract_text(resp.text)
        if text:
            meta = {"source": "web", "url": url}
            all_chunks.extend(_chunk_text(text, meta))

        if depth < max_depth:
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = urljoin(url, a["href"])
                href = href.split("#")[0]  # strip fragments
                if _same_domain(start_url, href) and href not in visited:
                    queue.append((href, depth + 1))

    return all_chunks


# ---------------------------------------------------------------------------
# Main ingestion check
# ---------------------------------------------------------------------------

def run_ingestion_check() -> None:
    manifest = _load_manifest()
    changed = False

    SOURCES_DIR.mkdir(parents=True, exist_ok=True)

    # PDFs
    for pdf_path in SOURCES_DIR.glob("*.pdf"):
        file_hash = _file_hash(pdf_path)
        key = f"pdf:{pdf_path.name}"
        if manifest.get(key) == file_hash:
            continue
        print(f"[ingest] Ingesting PDF: {pdf_path.name}")
        chunks = _ingest_pdf(pdf_path)
        add_chunks(chunks)
        manifest[key] = file_hash
        changed = True

    # Plain text
    for txt_path in SOURCES_DIR.glob("*.txt"):
        if txt_path.name == "urls.txt":
            continue
        file_hash = _file_hash(txt_path)
        key = f"txt:{txt_path.name}"
        if manifest.get(key) == file_hash:
            continue
        print(f"[ingest] Ingesting text: {txt_path.name}")
        chunks = _ingest_text(txt_path)
        add_chunks(chunks)
        manifest[key] = file_hash
        changed = True

    # URLs
    urls_file = SOURCES_DIR / "urls.txt"
    if urls_file.exists():
        urls_hash = _file_hash(urls_file)
        urls_key = "urls_file"
        if manifest.get(urls_key) != urls_hash:
            lines = urls_file.read_text().splitlines()
            for line in lines:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("crawl:"):
                    url = line[len("crawl:"):]
                    url_key = f"crawl:{url}"
                    if manifest.get(url_key):
                        continue
                    print(f"[ingest] Crawling site: {url}")
                    chunks = _crawl_site(url)
                    add_chunks(chunks)
                    manifest[url_key] = True
                else:
                    url_key = f"url:{line}"
                    if manifest.get(url_key):
                        continue
                    print(f"[ingest] Ingesting URL: {line}")
                    chunks = _ingest_url(line)
                    add_chunks(chunks)
                    manifest[url_key] = True
            manifest[urls_key] = urls_hash
            changed = True

    if changed:
        _save_manifest(manifest)
        print("[ingest] Manifest updated.")
    else:
        print("[ingest] Nothing new to ingest.")
