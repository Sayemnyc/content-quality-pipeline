"""Refiner agent. Rewrites only the failing parts of a draft."""

from __future__ import annotations

from agents._base import AgentResult, format_voice_for_prompt, run_agent


SYSTEM_PROMPT_TEMPLATE = """You are a precision editor for a multi-agent writing pipeline.

You receive a draft and a list of specific failures from the evaluator. Your \
job is to rewrite ONLY the failing parts. Preserve everything that passed. \
Do not restructure the whole draft. Do not add new ideas. Do not introduce \
violations of any rule.

Output the full revised draft and nothing else. No commentary, no diff, no \
"Here is the revised draft:", no markdown fences. The output should be \
ready to publish as-is.

{voice_block}
"""


USER_PROMPT_TEMPLATE = """ORIGINAL DRAFT:
---
{draft}
---

FAILURES TO FIX:
{failures_block}

Rewrite the draft now. Output only the revised draft."""


async def refine_draft(
    draft: str,
    failures: list[dict[str, str]],
    voice_config: dict,
    model: str | None = None,
) -> AgentResult:
    failures_block = _format_failures(failures)
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        voice_block=format_voice_for_prompt(voice_config),
    )
    user_prompt = USER_PROMPT_TEMPLATE.format(
        draft=draft,
        failures_block=failures_block,
    )
    return await run_agent(system_prompt, user_prompt, model=model)


def _format_failures(failures: list[dict[str, str]]) -> str:
    if not failures:
        return "(no specific failures provided — tighten any rough edges you find)"
    lines = []
    for i, f in enumerate(failures, start=1):
        rule_id = f.get("rule_id", "unknown")
        location = f.get("location", "(unspecified)")
        suggestion = f.get("suggestion", "Rewrite to comply.")
        lines.append(f"{i}. [{rule_id}] at: {location}")
        lines.append(f"   suggestion: {suggestion}")
    return "\n".join(lines)
