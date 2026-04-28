<!--
PLACEHOLDER_FROM_BUILD: This example was hand-crafted to show the shape of a real
pipeline run before the first live API call. Once you set ANTHROPIC_API_KEY and
run the pipeline once, replace the contents below with the real captured output.
Search the repo for "PLACEHOLDER_FROM_BUILD" to find every placeholder.
-->

# Example: TikTok hook (SayemFlow)

## Input

```bash
python orchestrator.py \
  --topic "why most career advice is broken" \
  --format "tiktok-hook" \
  --voice sayemflow
```

## Run trace

```
content quality pipeline
  topic           why most career advice is broken
  format          tiktok-hook
  platform        tiktok
  voice           SayemFlow
  threshold       8/10
  max iterations  5

────────────── Iteration 1 · Generator ──────────────
[14:02:11] generator   in:   612  out:    44  cost:$0.0021  3.10s
[14:02:14] evaluator   in:   784  out:   178  cost:$0.0042  2.84s
6/10  close
  Lead-with-problem rule passed but draft contains a hedging phrase.
  ✗ no_hedging: …it might be that most career advice…

────────────── Iteration 2 · Refiner ──────────────
[14:02:18] refiner     in:   902  out:    41  cost:$0.0028  2.41s
[14:02:21] evaluator   in:   790  out:   122  cost:$0.0040  2.30s
9/10  PASS
  Hook lands fast. No hedging, no AI phrases, opens with the wrong move.

────────────── Result ──────────────
PASS  final score 9/8  after 2 iteration(s)  total cost: $0.0131
final draft saved to output/20260427-140221-sayemflow-why-most-career-advice-is-broken.md
```

## Final draft

> Most career advice was written for a job market that no longer exists.
>
> Stop following it. Here's what actually works in 2026.

## What changed between iterations

**v1 (score 6/10):** opened with "It might be that most career advice was designed for…" — flagged for `no_hedging`.

**v2 (score 9/10):** rewrote the opener as a flat claim. Cut the hedge, kept the structure.
