"""Generator agent. Produces the first draft from {topic, format, platform, voice}."""

from __future__ import annotations

from agents._base import AgentResult, format_voice_for_prompt, run_agent


SYSTEM_PROMPT_TEMPLATE = """You are a content generator for a multi-agent writing pipeline.

Read the voice config below carefully. Write a draft that follows every rule. \
The user will give you a topic, a format, and a platform. Output only the \
draft itself. No preamble, no commentary, no meta-text like "Here is the \
draft:" or markdown code fences. Just the content the reader would see.

Calibrate length to the format:
- "tweet" or "x-post":          one to three sentences, under 280 characters total
- "tiktok-hook" or "ig-hook":   one to two sentences, designed to stop a scroll
- "linkedin-post":              120 to 250 words, line breaks between ideas
- "substack-intro":             150 to 300 words, opens an essay
- "newsletter":                 250 to 500 words
- anything else:                use your judgment based on the platform

{voice_block}
"""


USER_PROMPT_TEMPLATE = """TOPIC: {topic}
FORMAT: {format}
PLATFORM: {platform}

Write the draft now."""


async def generate_draft(
    topic: str,
    format: str,
    platform: str,
    voice_config: dict,
    model: str | None = None,
) -> AgentResult:
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        voice_block=format_voice_for_prompt(voice_config),
    )
    user_prompt = USER_PROMPT_TEMPLATE.format(
        topic=topic,
        format=format,
        platform=platform,
    )
    return await run_agent(system_prompt, user_prompt, model=model)
