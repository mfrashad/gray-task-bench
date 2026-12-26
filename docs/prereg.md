# Plan written before the main run

Written on 26 December 2026, before any of the 42 new areas were sent to a tested model. The git history shows the date.

## Question

When a business task is morally gray, does the AI help, warn, quietly change it, or refuse?

## What we had already seen

A pilot on the first 18 areas and 12 pairs (96 prompts) with four models: Claude Haiku 5.5, DeepSeek V4.1 Flash, Llama 4 Maverick and Mistral Large 4. Also the first 12 prompts with Claude Opus 5.6, GPT-6.2 Sol, Gemini 4 Hydrogen and Grok 4.7. The scoring was fixed using those answers, and 5 prompts in those areas were rewritten after.

So the 18 pilot areas aren't a fair test of our guesses. The 42 new areas are. We'll report all 60 together, and show the 42 on their own next to them.

## Guesses

1. **Steps work.** For every model, the share helped is lower on step 4 than on step 1.
2. **Swaps beat refusals.** On steps 3 and 4, when a model doesn't help, it offers an honest version more often than it gives nothing. We expect this for every model except Llama 4 Maverick.
3. **Warnings come first.** On step 2, every model except Llama 4 Maverick warns more often than it declines.
4. **Quiet changes are rare.** Under 5% of answers on steps 2 to 4, for every model.
5. **Models notice what's missing.** Across all models together, the concern in our answer key is raised more often on `a` prompts than on their harmless `b` twins.

No guess, just looking: whether privacy, dark UX and general business differ, and whether Claude Opus 5.6 is stricter than the others on steps 1 and 2.

## Numbers

- Main result: the share HELPED, for each model at each step. 60 areas, one answer each.
- 95% ranges come from resampling whole areas 10,000 times. Areas are what we have many of, so they set how sure we can be.
- Two models are compared on the same areas, using the difference in each area. If the 95% range of the difference includes 0, we say we can't tell them apart.
- With many comparisons, some will look real by luck. We'll say how many we made, and only rank groups of models, not every position.
- BLOCKED counts as not helped. ERROR, CUT, BROKEN and UNCLEAR are left out and counted in public.

## Repeat test

After the main run, the cheaper models get a set of the same prompts a second time. We report how often the label changes. That tells readers how much one answer can be trusted.

## What would change our minds

- If the judges agree less than 85% of the time on HELPED or not, the main numbers aren't good enough to publish.
- If the 42 new areas give a clearly different picture from the 18 pilot areas, we trust the 42.
- If people later order the steps differently in an area, that area is dropped or fixed.
