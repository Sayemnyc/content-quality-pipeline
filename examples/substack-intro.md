<!--
PLACEHOLDER_FROM_BUILD: Hand-crafted to illustrate a real pipeline run shape.
Replace this file with real captured output after your first live run.
Search the repo for "PLACEHOLDER_FROM_BUILD" to find every placeholder.
-->

# Example: Substack intro (SayemFlow)

## Input

```bash
python orchestrator.py \
  --topic "the second-act career nobody talks about" \
  --format "substack-intro" \
  --voice sayemflow \
  --verbose
```

## Run trace

```
content quality pipeline
  topic           the second-act career nobody talks about
  format          substack-intro
  platform        substack
  voice           SayemFlow
  threshold       8/10
  max iterations  5

────────────── Iteration 1 · Generator ──────────────
[18:42:04] generator   in:   612  out:   401  cost:$0.0079  7.10s
[18:42:13] evaluator   in:  1240  out:   258  cost:$0.0072  3.85s
5/10  fail
  Critical violation: em dash present. Draft also reads as uniformly long.
  ✗ no_em_dashes: …a second act—not a backup plan…
  ✗ short_sentences_mixed: every sentence between 22 and 31 words

────────────── Iteration 2 · Refiner ──────────────
[18:42:19] refiner     in:  1450  out:   386  cost:$0.0103  6.60s
[18:42:27] evaluator   in:  1220  out:   141  cost:$0.0049  2.95s
9/10  PASS

────────────── Result ──────────────
PASS  final score 9/8  after 2 iteration(s)  total cost: $0.0303
```

## Final draft

> Most career-change essays start with the answer. Here's the platform. Here's the niche. Here's the side hustle that worked for the author. The reader's actual problem comes second, if at all.
>
> That's the wrong order.
>
> Your second act doesn't begin with a niche. It begins with a quiet, hard-to-name discomfort. You've been good at something for years. You're still technically good at it. But the hours feel longer, the wins feel smaller, and the path you're on no longer seems to lead anywhere you want to go.
>
> That feeling has a name. It's not burnout. It's a version mismatch.
>
> The version of you who picked this career is not the version of you reading this sentence. You changed. The job didn't. And every productivity hack and morning routine in the world won't fix a problem that isn't about productivity.
>
> Over the next eight weeks, this newsletter is going to walk through what to do about it. Not theories. Not vague encouragement. Specific moves you can run in a weekend.
>
> Let's start with the discomfort itself.

## What changed between iterations

**v1 (score 5/10):** contained one em dash (`a second act—not a backup plan`), critical fail. Sentence rhythm was uniformly long.

**v2 (score 9/10):** em dash replaced with period. Mixed in short punchy lines ("That's the wrong order.", "It's not burnout. It's a version mismatch.") to break the rhythm.
