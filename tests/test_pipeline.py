"""Tests for deterministic pipeline logic. Live SDK calls are not mocked here.

Run: pytest -q
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from agents.evaluator import (
    _enforce_critical_cap,
    _merge_mechanical_failures,
    _parse_evaluator_json,
    _run_mechanical_checks,
)
from agents._base import format_voice_for_prompt
from orchestrator import _slugify, _yaml_escape, load_voice


VOICES_DIR = Path(__file__).resolve().parents[1] / "voices"


@pytest.fixture
def sayemflow():
    with (VOICES_DIR / "sayemflow.yaml").open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_every_shipped_voice_loads():
    for path in VOICES_DIR.glob("*.yaml"):
        with path.open("r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        assert cfg["name"]
        assert "rules" in cfg and len(cfg["rules"]) > 0
        assert isinstance(cfg.get("threshold", 8), int)
        for rule in cfg["rules"]:
            assert rule["id"]
            assert rule["weight"] in {"critical", "high", "medium"}
            assert rule["detection"] in {
                "contains_em_dash",
                "phrase_blocklist",
                "sentence_length_variance",
                "structural",
            }


def test_load_voice_unknown_raises():
    with pytest.raises(Exception):
        load_voice("does-not-exist-voice-xyz")


def test_em_dash_detection(sayemflow):
    draft = "I love this idea — but here's the catch."
    findings = _run_mechanical_checks(draft, sayemflow)
    rule_ids = [f["rule_id"] for f in findings]
    assert "no_em_dashes" in rule_ids


def test_em_dash_clean_passes(sayemflow):
    draft = "I love this idea. Here's the catch though."
    findings = _run_mechanical_checks(draft, sayemflow)
    em_dash_findings = [f for f in findings if f["rule_id"] == "no_em_dashes"]
    assert em_dash_findings == []


def test_blocklist_detection_case_insensitive(sayemflow):
    draft = "Let me Delve Into the topic."
    findings = _run_mechanical_checks(draft, sayemflow)
    rule_ids = [f["rule_id"] for f in findings]
    assert "no_ai_phrases" in rule_ids


def test_blocklist_no_false_positive(sayemflow):
    draft = "This is a clean sentence with normal language."
    findings = _run_mechanical_checks(draft, sayemflow)
    blocklist_findings = [f for f in findings if f["rule_id"] in ("no_ai_phrases", "no_hedging")]
    assert blocklist_findings == []


def test_critical_cap_applies(sayemflow):
    parsed = {
        "overall_score": 9,
        "rule_scores": {"no_em_dashes": 3, "no_ai_phrases": 10, "no_hedging": 9},
    }
    out = _enforce_critical_cap(parsed, sayemflow)
    assert out["overall_score"] == 6


def test_critical_cap_skipped_when_no_critical_failure(sayemflow):
    parsed = {
        "overall_score": 9,
        "rule_scores": {"no_em_dashes": 10, "no_ai_phrases": 10, "no_hedging": 6},
    }
    out = _enforce_critical_cap(parsed, sayemflow)
    assert out["overall_score"] == 9


def test_merge_mechanical_failures_dedupes(sayemflow):
    parsed = {
        "overall_score": 8,
        "rule_scores": {"no_em_dashes": 10},
        "failures": [
            {"rule_id": "no_em_dashes", "location": "test", "suggestion": "fix"}
        ],
    }
    mechanical = [{"rule_id": "no_em_dashes", "location": "test", "suggestion": "fix"}]
    out = _merge_mechanical_failures(parsed, mechanical, sayemflow)
    assert len(out["failures"]) == 1


def test_merge_mechanical_failures_caps_critical(sayemflow):
    parsed = {"overall_score": 9, "rule_scores": {"no_em_dashes": 10}, "failures": []}
    mechanical = [
        {
            "rule_id": "no_em_dashes",
            "location": "draft contains —",
            "suggestion": "remove",
        }
    ]
    out = _merge_mechanical_failures(parsed, mechanical, sayemflow)
    assert out["overall_score"] <= 6
    assert out["rule_scores"]["no_em_dashes"] <= 4


def test_evaluator_json_plain():
    raw = '{"overall_score": 8, "rule_scores": {"a": 8}, "failures": [], "summary": "ok"}'
    parsed = _parse_evaluator_json(raw)
    assert parsed["overall_score"] == 8


def test_evaluator_json_fenced():
    raw = '```json\n{"overall_score": 7, "rule_scores": {}, "failures": [], "summary": "x"}\n```'
    parsed = _parse_evaluator_json(raw)
    assert parsed["overall_score"] == 7


def test_evaluator_json_with_prose():
    raw = 'Sure, here is the evaluation:\n{"overall_score": 6, "rule_scores": {}, "failures": [], "summary": "y"}\nLet me know if you need more.'
    parsed = _parse_evaluator_json(raw)
    assert parsed["overall_score"] == 6


def test_evaluator_json_malformed_returns_safe_default():
    raw = "this is not json at all"
    parsed = _parse_evaluator_json(raw)
    assert parsed["overall_score"] == 0
    assert any(f["rule_id"] == "evaluator_parse_error" for f in parsed["failures"])


def test_format_voice_includes_blocklist_phrases(sayemflow):
    rendered = format_voice_for_prompt(sayemflow)
    assert "delve into" in rendered
    assert "PASSING SCORE" in rendered
    assert "EXAMPLES:" in rendered


def test_slugify_strips_punctuation():
    assert _slugify("Why most career advice is broken!") == "why-most-career-advice-is-broken"


def test_slugify_handles_unicode_and_empty():
    assert _slugify("") == "untitled"
    assert _slugify("---") == "untitled"


def test_yaml_escape_quotes_problematic():
    assert _yaml_escape("simple text") == "simple text"
    assert _yaml_escape("has: colon").startswith('"')
    assert _yaml_escape('has "quotes"').startswith('"')
