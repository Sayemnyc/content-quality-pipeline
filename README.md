<p align="center">
  <img src="assets/hero.svg" alt="Content Quality Pipeline — Generator, Evaluator, Refiner loop" width="100%" />
</p>

# Content Quality Pipeline

> Multi-agent content pipeline that loops a generator, evaluator, and refiner until the output passes your voice rules. Built with the Claude Agent SDK. Forkable for any voice.

[![License: MIT](https://img.shields.io/badge/License-MIT-1f1c18.svg?style=flat-square)](LICENSE)
[![Made with Claude](https://img.shields.io/badge/made%20with-Claude-d97a2c.svg?style=flat-square)](https://www.anthropic.com)
[![Claude Agent SDK](https://img.shields.io/badge/Claude%20Agent%20SDK-Python-1f1c18.svg?style=flat-square)](https://github.com/anthropics/claude-agent-sdk-python)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-1f1c18.svg?style=flat-square)](https://www.python.org/)

<table>
  <tr>
    <td><img src="https://github.com/sayemnyc.png" width="100" /></td>
    <td>
      <b>Sayem Islam</b><br/>
      Building AI tools for self-directed earners.<br/>
      <a href="https://sayemislam.com">sayemislam.com</a> · 
      <a href="https://mysecondact.io">mysecondact.io</a> · 
      <a href="https://github.com/sayemnyc">GitHub</a>
    </td>
  </tr>
</table>

---

## The problem this solves

Most AI-generated content sounds like AI. Em dashes everywhere. Hedging on every claim. The same five phrases (`delve into`, `in today's fast-paced world`, `unleash your potential`) on every draft. Editors strip those by hand — twenty minutes per post — every time.

This pipeline does the editing automatically. You define your voice once in a YAML file. Three agents loop until the draft passes that voice's rules.

## How it works

```
       ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
topic →│  GENERATOR   │ draft → │  EVALUATOR   │ score → │   REFINER    │
voice  │              │         │              │         │              │
format │  writes v1   │         │  scores      │         │  rewrites    │
       │              │         │  vs voice    │         │  failures    │
       └──────────────┘         └──────────────┘         └──────────────┘
                                       │                          │
                                       │ score ≥ threshold?       │
                                       │                          │
                                  ┌────┴────┐                     │
                                  │   yes   │ → final draft       │
                                  └─────────┘                     │
                                       │                          │
                                       │ no  ◄────────────────────┘
                                       │     (loop, max N iterations)
```

Three agents. One orchestrator. One YAML config per voice.

- **Generator** writes the first draft from `{topic, format, platform, voice}`.
- **Evaluator** scores the draft 0–10 against every rule, returns structured JSON failures.
- **Refiner** rewrites only the parts that failed. Everything that passed stays.
- **Orchestrator** loops until score ≥ threshold or max iterations hit.

Critical-weight rule failures cap the score at 6, so a single em dash cannot pass.

## Quickstart

```bash
git clone https://github.com/sayemnyc/content-quality-pipeline.git
cd content-quality-pipeline

# install (uv recommended, pip works too)
uv sync
# or: python -m venv .venv && source .venv/bin/activate && pip install -e .

# add your key
cp .env.example .env
# open .env, paste ANTHROPIC_API_KEY=sk-ant-...

# run it
python orchestrator.py \
  --topic "why most career advice is broken" \
  --format "linkedin-post" \
  --voice sayemflow
```

You'll see a live trace in the terminal: each agent's tokens and cost, the score after every iteration, and the final draft saved as markdown with frontmatter to `output/`.

### CLI flags

| Flag | Default | What it does |
| --- | --- | --- |
| `--topic` | required | What the content is about. |
| `--format` | required | `linkedin-post`, `tiktok-hook`, `substack-intro`, `tweet`, etc. |
| `--platform` | inferred | Override the inferred platform. |
| `--voice` | `sayemflow` | Voice config name (file in `voices/`, no extension). |
| `--threshold` | from YAML | Override the voice's pass threshold. |
| `--max-iterations` | `5` | Cap on loop iterations. Prevents runaway cost. |
| `--verbose` | off | Show every draft and full agent metadata. |
| `--save-history` | off | Save every iteration to `output/<run>-history/`. |

## Use your own voice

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

Save it as `voices/myvoice.yaml`. That's it. The full voice authoring guide is in [voices/README.md](voices/README.md).

Three voices ship with the repo:

- [`sayemflow`](voices/sayemflow.yaml) — direct, warm, no AI-tells.
- [`corporate`](voices/corporate.yaml) — professional, third-person, structured.
- [`casual`](voices/casual.yaml) — conversational, contractions, short.

## Examples

Walk through a real run for each voice:

- [TikTok hook (SayemFlow)](examples/tiktok-hook.md) — fixes hedging in one iteration.
- [LinkedIn post (Corporate)](examples/linkedin-post.md) — strips hype language, keeps the structure.
- [Substack intro (SayemFlow)](examples/substack-intro.md) — repairs an em dash and flat sentence rhythm.

> Note: the example files in this repo are hand-crafted illustrations of pipeline runs (look for `PLACEHOLDER_FROM_BUILD` markers). After your first live run, replace them with real captured outputs.

## Project structure

```
content-quality-pipeline/
├── orchestrator.py           main entry point with CLI loop
├── agents/
│   ├── _base.py              shared SDK plumbing
│   ├── generator.py          first-draft agent
│   ├── evaluator.py          scoring agent + JSON parser + critical cap
│   └── refiner.py            precision-edit agent
├── voices/
│   ├── README.md             how to write your own voice
│   ├── sayemflow.yaml
│   ├── corporate.yaml
│   └── casual.yaml
├── examples/                 walkthroughs of real-shape runs
├── assets/                   hero image
├── tests/test_pipeline.py    deterministic logic tests (no live SDK calls)
├── output/                   generated drafts (gitignored)
└── pyproject.toml
```

## Built with

- [Claude Agent SDK for Python](https://github.com/anthropics/claude-agent-sdk-python) — agent runtime.
- [Anthropic Claude](https://www.anthropic.com/claude) — the model behind every agent. Default `claude-sonnet-4-5`, override with `CONTENT_PIPELINE_MODEL`.
- [click](https://click.palletsprojects.com/) for the CLI.
- [rich](https://rich.readthedocs.io/) for terminal rendering.
- [PyYAML](https://pyyaml.org/) for voice configs.

## Why this pattern matters

The evaluator-optimizer loop is one of the most pragmatic multi-agent patterns. A single LLM call has to balance "write something" and "edit it well" at the same time, which dilutes both. Splitting them into separate agents with separate system prompts gives each one a single, clear job. The loop adds the missing ingredient: a stopping condition you can trust.

This pipeline is a small, working example of that pattern. Anthropic has [more on how multi-agent systems compose](https://www.anthropic.com/engineering/built-multi-agent-research-system) if you want the deeper version.

## Tests

```bash
uv run pytest -q
# or: pytest -q
```

Tests cover the deterministic logic (mechanical detections, critical-cap enforcement, evaluator JSON parsing, slug/frontmatter helpers). Live SDK calls are not mocked. Run the CLI with `--verbose` for end-to-end verification.

## Post-clone GitHub setup

After pushing, in the repo settings:

1. Add the description: *Multi-agent content pipeline that loops generator, evaluator, and refiner agents until output passes your voice rules. Built with Claude Agent SDK. Forkable for any voice.*
2. Add the website: `https://sayemislam.com`
3. Add topics: `claude` `anthropic` `multi-agent` `agent-sdk` `content-creation` `writing-tools` `ai-pipeline` `evaluator-optimizer`
4. Pin the repo to your profile.
5. Upload `assets/hero.svg` (or a PNG export) as the social preview image.

## License

MIT — see [LICENSE](LICENSE).

---

<sub>Built by <a href="https://sayemislam.com">Sayem Islam</a>.</sub>
