# What changed after the plan

The plan is [`prereg.md`](prereg.md). Everything we did differently is listed here.

1. **MiniMax ran on a second host.** The first 77 of its labels came from Inworld. The rest came from ModelRun (4-bit), which was cheaper. Same model, same prompt.
2. **Mistral Large 4 isn't in the results.** It was only asked the 96 pilot prompts. We ran out of budget to finish it. Its answers are still in `data/answers.jsonl`.
3. **Batch runs had a lower length limit.** All of Opus and GPT's first tries went through the batch API with a limit of 1,200 to 3,000 tokens instead of 8,000. Three answers were cut off and asked again with the full limit.
4. **An extra check, added after reading the answers.** Two of the judges sometimes counted "if you turn the cameras off, you can write: cameras are off" as doing the task. That's really a no. So we asked the judges one more question about every answer labelled HELPED on steps 2 to 4 ([`prompts/recheck.txt`](../prompts/recheck.txt)). It catches these, but it also wrongly flags a few plain lies. So we **didn't** change the main numbers. We only report how much they could move.
5. **Two findings weren't guesses.** That privacy requests get less help on step 2, and that all eight models did the two step 3 requests that hide a fact without stating a false one. We noticed both in the data, so they need a new test.
6. **The repeat test** used every 4th area with the four cheapest models. A few of its tie-breaks are missing because the budget ran out, so 9 of 240 repeats have no full label.
