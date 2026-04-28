# Write Your Own Voice

A voice config is a YAML file that tells the pipeline what your writing should sound like — and what it should never sound like. The evaluator agent reads this file and uses it to score every draft.

## Minimum viable voice

Five lines is enough to start:

```yaml
name: MyVoice
description: How I write.
threshold: 8

rules:
  - id: no_em_dashes
    description: Never use em dashes.
    weight: critical
    detection: contains_em_dash
```

Save it as `voices/myvoice.yaml` and run:

```bash
python orchestrator.py --topic "your topic" --format "linkedin-post" --voice myvoice
```

## Anatomy of a voice config

| Field | Purpose |
| --- | --- |
| `name` | Display name (shown in terminal output and saved frontmatter). |
| `description` | One paragraph the agents read as orientation. |
| `threshold` | Score 0–10 a draft must hit to pass. Default 8. |
| `rules` | The list of things that get scored. Each has an `id`, `description`, `weight`, and `detection`. |
| `examples` | Optional `good:` and `bad:` snippets. The agents use them as anchors. |

### Rule weights

| Weight | Meaning |
| --- | --- |
| `critical` | A failure caps the overall score at 6. The draft cannot pass with a critical violation. |
| `high` | Heavily penalized but recoverable. |
| `medium` | Lightly penalized. |

### Detection types

| Type | What it does |
| --- | --- |
| `contains_em_dash` | Mechanical check for `—`. |
| `phrase_blocklist` | Mechanical check against `blocklist:` array. Substring match, case-insensitive. |
| `sentence_length_variance` | Evaluator agent judges sentence rhythm. |
| `structural` | Evaluator agent judges structure (opening, paragraph shape, person, etc.). |

Mechanical detections run before the LLM evaluator and are cheap. Structural detections rely on the evaluator agent's judgment.

## Tips

- **Be specific.** "Don't sound like AI" is unenforceable. "No em dashes, no hedging, no `delve into`" is.
- **Use blocklists for the obvious stuff.** Anything mechanical belongs in `phrase_blocklist`. Save the LLM's attention for structural judgment.
- **Anchor with examples.** Two `good:` and two `bad:` examples sharpen the evaluator more than ten paragraphs of description.
- **Tune the threshold.** Start at 8. Raise it if the pipeline passes drafts that still feel off. Lower it if the loop hits max iterations on every run.

## Shipped voices

- [`sayemflow.yaml`](sayemflow.yaml) — Direct, warm, no-AI-tells. The default.
- [`corporate.yaml`](corporate.yaml) — Professional, third-person, structured.
- [`casual.yaml`](casual.yaml) — Conversational, contractions, short.

Read them. Fork the closest one. Rename it. Edit until it sounds like you.
