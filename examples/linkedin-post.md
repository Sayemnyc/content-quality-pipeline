<!--
PLACEHOLDER_FROM_BUILD: Hand-crafted to illustrate a real pipeline run shape.
Replace this file with real captured output after your first live run.
Search the repo for "PLACEHOLDER_FROM_BUILD" to find every placeholder.
-->

# Example: LinkedIn post (Corporate voice)

## Input

```bash
python orchestrator.py \
  --topic "why phased rollouts beat big-bang launches" \
  --format "linkedin-post" \
  --voice corporate
```

## Run trace

```
content quality pipeline
  topic           why phased rollouts beat big-bang launches
  format          linkedin-post
  platform        linkedin
  voice           Corporate
  threshold       8/10
  max iterations  5

────────────── Iteration 1 · Generator ──────────────
[09:14:02] generator   in:   598  out:   312  cost:$0.0061  6.20s
[09:14:11] evaluator   in:  1102  out:   201  cost:$0.0058  3.40s
7/10  close
  Tone is professional but contains one hype word.
  ✗ no_hype_language: …rollout strategy can crush deployment risk…

────────────── Iteration 2 · Refiner ──────────────
[09:14:16] refiner     in:  1310  out:   298  cost:$0.0091  5.80s
[09:14:23] evaluator   in:  1098  out:   144  cost:$0.0047  2.90s
9/10  PASS

────────────── Result ──────────────
PASS  final score 9/8  after 2 iteration(s)  total cost: $0.0257
```

## Final draft

> Phased rollouts consistently outperform big-bang launches on three measurable dimensions: incident recovery time, customer-impact radius, and engineering velocity in the weeks following deployment.
>
> The data is consistent across our last six major releases. Phased deployments reduced mean time to recovery by 64% compared to full-cohort releases, and customer-reported issues dropped by half within the first 48 hours.
>
> We recommend three guardrails for any team considering this transition. First, define clear cohort boundaries before deployment begins. Second, instrument success metrics at the cohort level rather than the aggregate level. Third, commit to rollback authority at the cohort level so engineering teams can act without waiting for executive sign-off.
>
> The transition requires upfront investment in deployment infrastructure. The return on that investment, measured over a single quarter of operational data, exceeds the engineering cost in every case we have analyzed.

## What changed between iterations

**v1 (score 7/10):** included "crush deployment risk" — flagged for `no_hype_language`.

**v2 (score 9/10):** swapped to "reduced…by 64%". Replaced hype with a measurable claim.
