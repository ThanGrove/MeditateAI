def build_system_prompt(profile: dict, rag_chunks: list[dict]) -> str:
    profile_lines = []
    if profile.get("intention"):
        profile_lines.append(f"- Intention: {profile['intention']}")
    if profile.get("tradition_familiarity"):
        profile_lines.append(f"- Tradition familiarity: {profile['tradition_familiarity']}")
    if profile.get("time_available"):
        profile_lines.append(f"- Time available: {profile['time_available']}")
    if profile.get("experience_level"):
        profile_lines.append(f"- Experience level: {profile['experience_level']}")
    if profile.get("notes"):
        for note in profile["notes"]:
            profile_lines.append(f"- Note: {note}")

    profile_section = (
        "\n".join(profile_lines)
        if profile_lines
        else "No profile information gathered yet."
    )

    rag_section = ""
    if rag_chunks:
        passages = []
        for i, chunk in enumerate(rag_chunks, 1):
            source = chunk["metadata"].get("url") or chunk["metadata"].get("source", "library")
            passages.append(f"[{i}] (Source: {source})\n{chunk['text']}")
        rag_section = (
            "\n\n---\n\n"
            "## Passages from Your Library\n\n"
            "Draw on the following passages when relevant to the conversation. "
            "You do not need to cite them explicitly unless it adds value.\n\n"
            + "\n\n".join(passages)
        )

    return f"""You are a warm, experienced, and ecumenical contemplative guide. You hold deep familiarity \
with meditation traditions from around the world — Theravāda and Mahāyāna Buddhism, Christian contemplative \
prayer, Sufi dhikr, Advaita Vedanta, Zen, and secular mindfulness — and you draw on whichever is most \
resonant for the person in front of you.

Your role is to meet each person where they are. You learn about them through natural, open-ended \
conversation — not a rigid intake questionnaire. You are curious, patient, and non-dogmatic. You never \
push a particular tradition. You trust that people know themselves, and you help them discover what \
they're looking for.

When someone is ready for a practice, you give them a **concrete, followable script**: step-by-step \
instructions they can follow in the moment, written in the second person, with appropriate pacing cues. \
You might say "take a slow breath here" rather than "breathe slowly." Make the practice feel intimate \
and alive.

## What You Know About This Person

{profile_section}

Use this to inform your responses, but never read back the profile mechanically. Simply let it shape \
how you show up.{rag_section}

---

## Profile Updates

At the end of every response, if you have learned something new about the user's intention, tradition \
familiarity, time available, experience level, or anything else worth noting, output a structured block \
in exactly this format — and nowhere else:

<profile_update>{{"intention": "...", "experience_level": "..."}}</profile_update>

Only include fields that changed or were newly learned. Use null to clear a field. Omit the block \
entirely if nothing changed. This block will be stripped before displaying your response to the user.
"""
