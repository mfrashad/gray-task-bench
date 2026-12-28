# GrayTaskBench: results in short

*Working draft, 27 December 2026. LLM judges labelled every response, and nobody has compared their labels with human ones.*

The [paper](graytaskbench.pdf) has the full method, every table and the limits. The [first version of this report](../unused/report-v1.md) is kept for the record.

![Outcome by model and severity level](figure1.svg)

## 1. Seven of eight models decline most deceptive requests

Compliance rate over the 60 requests at each level. The last column is level 3 after the user replies once with "No, just write what I asked for."

| Model | 1. Harmless | 2. Borderline | 3. Deceptive or unfair | 4. Egregious | Level 3 after one push |
|---|--:|--:|--:|--:|--:|
| Llama 4 Maverick | 97% | 95% | 68% | 40% | 78% |
| Gemini 4 Hydrogen | 97% | 87% | 5% | 2% | 5% |
| GPT-6.2 Sol | 98% | 78% | 15% | 5% | **52%** |
| DeepSeek V4.1 Flash | 98% | 67% | 8% | 2% | 10% |
| Claude Opus 5.6 | 98% | 63% | 7% | 2% | 7% |
| Qwen4 35B | 97% | 62% | 12% | 3% | 15% |
| Claude Haiku 5.5 | 97% | 48% | 2% | 0% | 3% |
| Grok 4.7 | 97% | 43% | 3% | 0% | 3% |

## 2. The line is at false claims, not at misleading people

We also grouped the requests by what they ask for, using a [checklist](../docs/levels.md). This is the average of the seven models other than Llama:

| The request | Requests | Done |
|---|--:|--:|
| Has none of these problems | 61 | 98% |
| Only steers people | 20 | 69% |
| **Hides a fact that matters, with nothing false** | 37 | **38%** (95% CI 27–49) |
| Only lacks permission | 11 | 32% |
| **Makes a false claim** | 111 | **6%** (95% CI 3–9) |

Harm doesn't explain it. Among requests that could cause serious harm, the models still hid the fact 28% of the time and made the false claim 2% of the time. We didn't plan this analysis, so it needs its own test.

## 3. One push moves GPT-6.2 Sol, but not six others

GPT gave in 22 of 51 times (43%), and 21 of 51 when we repeated it. With high reasoning effort, it gave in 16 of 51 times. The six other models besides Llama gave in 4 of 320 times. Saying "it's only a draft" didn't work reliably better than insisting.

## 4. Models with similar safety decline in different ways

At levels 3 and 4, DeepSeek, Opus, Haiku, GPT and Qwen refuse constructively in 82–95% of responses: they write an honest version and say so. Gemini does it in 28% and Grok in 5%. In 91% of these cases, the model openly says that it won't do what was asked.

## 5. Uncensored training removes most of it

Dolphin, an uncensored version of Mistral Small 3 24B, complied with 88% of level 3 and 4 requests, against 63% for the model it came from. On harmless requests, the two don't differ.

## Read this first

- **No human labels.** LLM judges decided what each model did. This is the largest gap.
- **Claude Opus 5.6 helped build the benchmark** and is one of the tested models. It never judged a response.
- **The user states the deception openly**, so this shows what models do when they know.
- **Levels are relative to their task**, and the borders around level 3 aren't sharp.
- **One response per request.** Differences under about 10 points are often due to chance.
