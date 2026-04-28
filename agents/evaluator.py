"""Evaluator agent. Scores a draft against voice rules and returns structured failures."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from agents._base import AgentResult, format_voice_for_prompt, run_agent


SYSTEM_PROMPT_TEMPLATE = """You are a strict editor for a multi-agent writing pipeline.

Read the voice config below. Score the draft from 0 to 10 against each rule. \
Be harsh. A draft that "mostly" follows a critical rule still fails it.

Critical-weight failures cap the overall_score at 6. If any critical rule \
scores below 7, overall_score MUST be at most 6.

Return ONLY a single JSON object. No prose, no markdown fences, no commentary. \
The schema is:

{{
  "overall_score": <integer 0-10>,
  "rule_scores": {{ "<rule_id>": <integer 0-10>, ... }},
  "failures": [
    {{
      "rule_id": "<rule_id>",
      "location": "<short quote from the draft showing the violation>",
      "suggestion": "<concrete rewrite suggestion>"
    }}
  ],
  "summary": "<one sentence overall judgment>"
}}

Include an entry in `rule_scores` for every rule, even if it scored 10. \
Include in `failures` only rules that scored below 8. If the draft passes \
cleanly, `failures` is an empty array.

{voice_block}

{mechanical_findings_block}
"""


USER_PROMPT_TEMPLATE = """DRAFT TO SCORE:
---
{draft}
---

Score now. Return only the JSON object."""


@dataclass
class EvaluationResult:
    overall_score: int
    rule_scores: dict[str, int]
    failures: list[dict[str, str]]
    summary: str
    raw_text: str
    agent_result: AgentResult

    def passed(self, threshold: int) -> bool:
        return self.overall_score >= threshold


async def evaluate_draft(
    draft: str,
    voice_config: dict,
    model: str | None = None,
) -> EvaluationResult:
    mechanical = _run_mechanical_checks(draft, voice_config)
    mechanical_block = _format_mechanical_findings(mechanical)

    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        voice_block=format_voice_for_prompt(voice_config),
        mechanical_findings_block=mechanical_block,
    )
    user_prompt = USER_PROMPT_TEMPLATE.format(draft=draft)

    agent_result = await run_agent(system_prompt, user_prompt, model=model)
    parsed = _parse_evaluator_json(agent_result.text)

    parsed = _enforce_critical_cap(parsed, voice_config)
    parsed = _merge_mechanical_failures(parsed, mechanical, voice_config)

    return EvaluationResult(
        overall_score=int(parsed.get("overall_score", 0)),
        rule_scores={k: int(v) for k, v in (parsed.get("rule_scores") or {}).items()},
        failures=list(parsed.get("failures") or []),
        summary=str(parsed.get("summary", "")).strip(),
        raw_text=agent_result.text,
        agent_result=agent_result,
    )


def _parse_evaluator_json(raw: str) -> dict[str, Any]:
    """Tolerant JSON extractor. Handles fenced output, leading prose, etc."""
    if not raw:
        return {}
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.DOTALL)
    if fenced:
        candidate = fenced.group(1)
    else:
        first_brace = raw.find("{")
        last_brace = raw.rfind("}")
        candidate = raw[first_brace : last_brace + 1] if first_brace != -1 and last_brace != -1 else raw
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        return {
            "overall_score": 0,
            "rule_scores": {},
            "failures": [
                {
                    "rule_id": "evaluator_parse_error",
                    "location": "(evaluator output)",
                    "suggestion": "Evaluator returned non-JSON. Re-run the evaluator agent.",
                }
            ],
            "summary": "Evaluator returned malformed output.",
        }


def _run_mechanical_checks(draft: str, voice_config: dict) -> list[dict[str, str]]:
    """Deterministic pre-checks. Cheap, run before the LLM."""
    findings: list[dict[str, str]] = []
    lower = draft.lower()
    for rule in voice_config.get("rules", []):
        detection = rule.get("detection")
        if detection == "contains_em_dash":
            if "—" in draft:
                findings.append(
                    {
                        "rule_id": rule["id"],
                        "location": _snippet_around(draft, "—"),
                        "suggestion": "Replace the em dash with a period or comma.",
                    }
                )
        elif detection == "phrase_blocklist":
            for phrase in rule.get("blocklist", []) or []:
                if phrase.lower() in lower:
                    findings.append(
                        {
                            "rule_id": rule["id"],
                            "location": _snippet_around(draft, phrase, case_insensitive=True),
                            "suggestion": f"Remove the phrase \"{phrase}\".",
                        }
                    )
    return findings


def _snippet_around(text: str, needle: str, case_insensitive: bool = False) -> str:
    haystack = text.lower() if case_insensitive else text
    needle_search = needle.lower() if case_insensitive else needle
    idx = haystack.find(needle_search)
    if idx == -1:
        return needle
    start = max(0, idx - 30)
    end = min(len(text), idx + len(needle) + 30)
    snippet = text[start:end].replace("\n", " ").strip()
    return f"…{snippet}…"


def _format_mechanical_findings(findings: list[dict[str, str]]) -> str:
    if not findings:
        return "MECHANICAL PRE-CHECKS: none triggered."
    lines = ["MECHANICAL PRE-CHECKS (already detected, factor into your scoring):"]
    for f in findings:
        lines.append(f"  - {f['rule_id']}: {f['location']}")
    return "\n".join(lines)


def _enforce_critical_cap(parsed: dict[str, Any], voice_config: dict) -> dict[str, Any]:
    rule_weights = {r["id"]: r.get("weight", "medium") for r in voice_config.get("rules", [])}
    rule_scores = parsed.get("rule_scores") or {}
    has_critical_failure = any(
        rule_weights.get(rid) == "critical" and int(score) < 7
        for rid, score in rule_scores.items()
    )
    if has_critical_failure:
        capped = min(int(parsed.get("overall_score", 0)), 6)
        parsed["overall_score"] = capped
    return parsed


def _merge_mechanical_failures(
    parsed: dict[str, Any], mechanical: list[dict[str, str]], voice_config: dict
) -> dict[str, Any]:
    """Ensure mechanical findings always appear in failures, even if the LLM missed them."""
    if not mechanical:
        return parsed

    failures = list(parsed.get("failures") or [])
    seen = {(f.get("rule_id"), f.get("location")) for f in failures}
    for f in mechanical:
        key = (f["rule_id"], f["location"])
        if key not in seen:
            failures.append(f)
            seen.add(key)
    parsed["failures"] = failures

    rule_weights = {r["id"]: r.get("weight", "medium") for r in voice_config.get("rules", [])}
    rule_scores = parsed.get("rule_scores") or {}
    triggered_critical = any(
        rule_weights.get(f["rule_id"]) == "critical" for f in mechanical
    )
    if triggered_critical:
        for f in mechanical:
            if rule_weights.get(f["rule_id"]) == "critical":
                rule_scores[f["rule_id"]] = min(int(rule_scores.get(f["rule_id"], 10)), 4)
        parsed["rule_scores"] = rule_scores
        parsed["overall_score"] = min(int(parsed.get("overall_score", 0)), 6)

    return parsed
