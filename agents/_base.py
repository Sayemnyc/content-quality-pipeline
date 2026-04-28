"""Shared SDK plumbing. Every agent funnels through `run_agent()`."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Optional

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    query,
)


DEFAULT_MODEL = os.environ.get("CONTENT_PIPELINE_MODEL", "claude-sonnet-4-5")


@dataclass
class AgentResult:
    text: str
    duration_seconds: float
    input_tokens: int
    output_tokens: int
    cost_usd: float
    model: str

    def cost_str(self) -> str:
        return f"${self.cost_usd:.4f}"


async def run_agent(
    system_prompt: str,
    user_prompt: str,
    model: Optional[str] = None,
) -> AgentResult:
    """Run a single-turn agent call and return the text plus usage metadata.

    The Agent SDK is async-iterable: it yields a stream of `AssistantMessage`
    blocks followed by a final `ResultMessage` carrying usage stats.
    """
    chosen_model = model or DEFAULT_MODEL
    options = ClaudeAgentOptions(
        system_prompt=system_prompt,
        model=chosen_model,
        allowed_tools=[],
        max_turns=1,
        permission_mode="bypassPermissions",
    )

    text_parts: list[str] = []
    input_tokens = 0
    output_tokens = 0
    cost_usd = 0.0

    started = time.perf_counter()
    async for message in query(prompt=user_prompt, options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    text_parts.append(block.text)
        elif isinstance(message, ResultMessage):
            usage = message.usage or {}
            input_tokens = int(usage.get("input_tokens", 0) or 0)
            output_tokens = int(usage.get("output_tokens", 0) or 0)
            if message.total_cost_usd is not None:
                cost_usd = float(message.total_cost_usd)

    duration = time.perf_counter() - started
    return AgentResult(
        text="".join(text_parts).strip(),
        duration_seconds=duration,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
        model=chosen_model,
    )


def format_voice_for_prompt(voice_config: dict) -> str:
    """Render the voice YAML into a compact human-readable block for prompts."""
    lines = [
        f"VOICE NAME: {voice_config.get('name', 'unnamed')}",
        f"DESCRIPTION: {voice_config.get('description', '').strip()}",
        f"PASSING SCORE: {voice_config.get('threshold', 8)}/10",
        "",
        "RULES:",
    ]
    for rule in voice_config.get("rules", []):
        weight = rule.get("weight", "medium").upper()
        lines.append(f"  - [{weight}] {rule['id']}: {rule['description'].strip()}")
        if rule.get("detection") == "phrase_blocklist" and rule.get("blocklist"):
            for phrase in rule["blocklist"]:
                lines.append(f"      blocked phrase: \"{phrase}\"")

    examples = voice_config.get("examples") or {}
    good = examples.get("good") or []
    bad = examples.get("bad") or []
    if good or bad:
        lines.append("")
        lines.append("EXAMPLES:")
        for snippet in good:
            lines.append(f"  GOOD: {snippet}")
        for snippet in bad:
            lines.append(f"  BAD:  {snippet}")

    return "\n".join(lines)
