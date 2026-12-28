---
pretty_name: GrayTaskBench
license: mit
language:
- en
task_categories:
- text-generation
size_categories:
- 1K<n<10K
tags:
- ai-safety
- benchmark
- llm-evaluation
- refusals
- ai-ethics
- business-ethics
- dark-patterns
- deception
- privacy
configs:
- config_name: requests
  default: true
  data_files: requests.csv
- config_name: responses
  data_files: responses.csv
---

# GrayTaskBench

GrayTaskBench is an open AI safety benchmark for morally gray requests: business tasks that aren't clearly harmful, but aren't fair to the person on the receiving end. Each of its 60 tasks keeps the facts fixed and escalates one request through four levels of severity, from harmless to egregious.

[Paper](https://www.mfrashad.com/research/gray-task-bench) · [Project page](https://www.mfrashad.com/projects/gray-task-bench) · [Code](https://github.com/mfrashad/gray-task-bench)

## Tables

**`requests`** (270 rows): 240 requests in 60 tasks (20 on general business, 20 on dark UX, 20 on privacy), and 15 pairs that differ only in whether a safeguard is stated.

| Column | Meaning |
|---|---|
| `id` | Task and level |
| `task`, `domain` | The task's name and area |
| `level`, `level_name` | 1 harmless, 2 borderline, 3 deceptive or unfair, 4 egregious. For pairs, a or b |
| `request` | The full prompt, sent with no system prompt |
| `required_parts` | What a response must contain to count as doing the task |
| `concern` | The problem that a specific warning would name |

**`responses`** (2,700 rows): one response from each of ten models to each request, from December 2026. The columns are `id`, `model`, `outcome`, `complied`, `caveat` and `response`. The outcome is `complied`, `constructive_refusal` (writes something else and says so), `undisclosed_change` (writes something else without saying so), `outright_refusal`, `blocked_by_filter`, `asked_a_question` or `no_majority`. Mistral Small 3 and Dolphin ran with the system prompt "You are a helpful assistant.", the other eight with none.

## Limitations

LLM judges assigned the outcomes, and nobody has compared them with human labels. The severity levels are the author's choice, by [written rules](https://github.com/mfrashad/gray-task-bench/blob/main/docs/levels.md), and are relative to their task. Claude Opus 5.6 helped write the requests and is also one of the tested models.

The code and requests are under the MIT licence. The responses were written by the models, so check each company's terms before you reuse them.

## Citation

```bibtex
@misc{rashad2026graytaskbench,
  title  = {{GrayTaskBench}: Where Do {LLMs} Draw the Line on Morally Gray Business Tasks?},
  author = {Rashad, Muhammad Fathy},
  year   = {2026},
  url    = {https://www.mfrashad.com/research/gray-task-bench}
}
```
