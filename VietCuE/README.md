# VietCuE

Code, data and model outputs for **"VietCuE: A Discriminator-Filtered Benchmark
and Multi-Axis Protocol for Diagnosing Cultural Knowledge in LLMs"**.

VietCuE has two parts. The first is a **247-item open-ended Vietnamese cultural
test set**. Three frontier models answered every candidate question, an item was
kept only if all three answers were judged wrong, and four annotators then
reviewed every kept item. A 5,081-item training corpus and a 250-item control
set come with it. The second part is a **multi-axis evaluation protocol** that
breaks one leaderboard number into three measurements:

1. **Rubric accuracy**: a 0–5 CSAT score from an aspect-based GPT-5 judge, validated against human scores (§4–5).
2. **Cultural Lexicon Coverage (CLC)**: how many of the canonical cultural terms in the gold answer the model reproduces. No judge is involved (§6).
3. **Cue dependence**, measured two ways: an observational split between items with and without a Vietnamese marker (Co/Ag), and a within-item rewrite that adds a correct or an incorrect country marker (§7).

| | |
|---|---|
| Test set | 247 items in 9 categories (History, Law, 7 Culture sub-topics) |
| Training corpus | 5,081 items with flagged duplicate groups |
| Control set | 250 training items that three small open-weight models fail |
| Evaluated models | 19 (11 proprietary, 8 open-weight), one answer per item |
| Judge | `azure/gpt-5`, aspect-based prompt, temperature 1, max_tokens 4000 |
| Lexicon | 175 Vietnam-specific cultural terms (v2, `data/cultural_lexicon_v2.json`); the original 166-term v1 is kept |

> **Every table and figure in the paper can be regenerated from the released
> outputs in about a minute, with no API keys and no GPU.** Some statements in
> the paper differ from what the code and data show. They are listed with
> evidence in [docs/DISCREPANCIES.md](docs/DISCREPANCIES.md).

---

## Repository layout

```
VietCuE/
├── configs/models.yaml       # every model and judge: provider, model id, decoding settings as actually run
├── data/                     # benchmark inputs: test / train / control / rewrite variants / lexicon / human scores
├── outputs/                  # released model answers and judge scores (scripts read and write here)
│   ├── leaderboard/          #   responses/{model}.json, judge_scores/{model}.json      (19 models, §5)
│   ├── judge_validation/     #   GPT-4o answers + 4 judge prompts' scores               (§4, Table 3)
│   ├── judge_stability/      #   494-pair sample + 3 re-scoring runs                    (§4)
│   ├── cue_rewrite/          #   responses/ and judge_scores/ per variant, 9 models     (§7.2)
│   ├── control_250/          #   weak-model filter stages + filter models' scores      (§3.4)
│   ├── lm_match/             #   binary LM-match judgements                             (App. G)
│   ├── finetune/             #   Qwen3-4B/8B answers + scores per epoch                 (App. N)
│   ├── features/             #   question features, Qwen3-8B perplexity                 (App. H–I)
│   └── construction/         #   dedup audit, category relabelling reports, filter runs (§3)
├── results/                  # generated tables (CSV + Markdown) and figures
├── logs/                     # run logs (git-ignored)
├── vietcue/                  # source code
│   ├── paths.py  prompts.py  llm.py  judge.py  metrics.py  data.py  utils.py
│   ├── construction/         # §3: QA generation, quality checks, frontier filter, relabelling, dedup, lexicon
│   ├── inference/            # generate.py (all API models), qwen_ppl.py (GPU)
│   ├── evaluation/           # judge_responses.py, judge_validation.py, judge_stability.py, lm_match.py
│   ├── control_set.py        # §3.4 control-250 pipeline
│   ├── finetune/             # App. N supervised fine-tuning (GPU)
│   └── analysis/             # one script per table / figure + run_all.py
├── tests/                    # regression tests on the paper's numbers
├── docs/                     # DISCREPANCIES.md, PROVENANCE.md
└── scripts/reproduce_paper.sh
```

Shared building blocks, each defined once:

| Module | Role |
|---|---|
| `vietcue/prompts.py` | Every prompt of every experiment, verbatim: answer system prompts, the 1–5 filter prompt, the four 0–5 judge prompts, the LM-match prompt, and the score parser |
| `vietcue/llm.py` | One `chat()` call for all providers (OpenAI-compatible proxy, NVIDIA NIM, vLLM, LiteLLM, provider SDKs), configured from `configs/models.yaml` |
| `vietcue/judge.py` | The aspect-based GPT-5 judge used for all re-scoring |
| `vietcue/metrics.py` | Accuracy (CSAT > 2), CLC, judge–human agreement, bootstrap CI, Holm correction |
| `vietcue/data.py` | Loaders for items, answers and scores. Items join on `id` |

## Pipeline and paper sections

```
 candidate pool (exams + textbook QA)                     vietcue/construction/generate_qa*.py, quality_check.py
        │  screening by annotators (4 criteria)
        ▼
 frontier-discriminator filter (3 models, 1–5 score)      vietcue/construction/frontier_filter.py      §3.2
        │  pass if all three < 3 → 561 → 4 annotators + adjudication
        ▼
 test-247 / train-5,081 / dedup / 9 categories            dedup_audit.py, relabel_categories.py       §3.3
        │                                         control-250 (weak-model filter)  vietcue/control_set.py  §3.4
        ▼
 answers of 19 LLMs                                       vietcue/inference/generate.py               §5
        │
        ▼
 aspect-based GPT-5 judge (validated vs humans)           vietcue/evaluation/judge_*.py               §4
        │
        ▼
 accuracy · CLC · Co/Ag · paired cue rewrite · appendices vietcue/analysis/*                          §5–7, App.
```

## Installation

```bash
git clone https://github.com/a-hygge/Vietnamese-Culture-Eval-VietCuE.git
cd Vietnamese-Culture-Eval-VietCuE
pip install -r requirements.txt                 # Python >= 3.10
pip install -r requirements-finetune.txt        # only for fine-tuning / Qwen3-8B perplexity (GPU)
cp .env.example .env                            # only for re-running models or the judge
```

Run every command from the repository root (`python -m vietcue...`).

## Reproducing the paper's tables and figures

```bash
bash scripts/reproduce_paper.sh       # = python -m vietcue.analysis.run_all && pytest tests
```

| Paper | Command (`python -m …`) | Output in `results/` |
|---|---|---|
| Table 2: test vs control-250 | `vietcue.analysis.table2_control` | `tables/table2_control` |
| Table 3: judge prompts vs humans | `vietcue.analysis.table3_judge_agreement [--reference B]` | `tables/table3_judge_agreement_AB` |
| §4 judge stability | `vietcue.analysis.judge_stability` | `tables/judge_stability` |
| Table 4 and Table 8: leaderboard | `vietcue.analysis.table4_leaderboard` | `tables/table4_leaderboard`, `table8_subtopic` |
| Table 5: CLC, Figure 1 data | `vietcue.analysis.table5_clc` | `tables/table5_clc`, `figure1_data` |
| §6, Figure 3, App. K: CLC vs score | `vietcue.analysis.clc_validation` | `tables/figure3_clc_by_score`, `appK_*` |
| §7.1 Co/Ag | `vietcue.analysis.co_ag` | `tables/co_ag_per_model`, `co_ag_tags.csv` |
| Table 6 and App. M: cue rewrite | `vietcue.analysis.table6_cue_rewrite` | `tables/table6_cue_rewrite`, `appM_*` |
| Table 7: dataset composition | `vietcue.analysis.table7_dataset` | `tables/table7_dataset` |
| Table 9: aspect vs binary match | `vietcue.analysis.table9_lm_match` | `tables/table9_lm_match` |
| Tables 10–11, App. I: difficulty | `vietcue.analysis.difficulty` | `tables/table10_*`, `table11_*`, `appI_*` |
| App. J: model disagreement | `vietcue.analysis.model_agreement` | (printed) |
| Table 13: fine-tuning | `vietcue.analysis.table13_finetune` | `tables/table13_finetune` |
| Figures 1 and 3 | `vietcue.analysis.figures` | `figures/figure1_*`, `figure3_*` |

Figure 2 (construction pipeline) is a diagram in the paper source and has no
data behind it.

## Running the benchmark on an LLM

All models are run the same way: add an entry to `configs/models.yaml`, generate
answers, judge them, and re-run the analysis. Calls are resumable (finished
items are skipped). Pilot runs with `--limit N --out-dir outputs/_pilot` cost
only N requests.

```bash
# 1. register the model (section `leaderboard`)
#    my-model: {display: My Model, group: open-weight, provider: vllm,
#               model_id: org/my-model, prompt: answer, max_tokens: 600, temperature: 0.3}

# 2. answers on test-247       -> outputs/leaderboard/responses/my-model.json
python -m vietcue.inference.generate leaderboard my-model --workers 3

# 3. aspect-based GPT-5 judge  -> outputs/leaderboard/judge_scores/my-model.json
python -m vietcue.evaluation.judge_responses leaderboard my-model

# 4. the model now appears in every leaderboard-based analysis
python -m vietcue.analysis.table4_leaderboard
python -m vietcue.analysis.table5_clc
```

`prompt: answer` sends the system prompt *"Bạn là trợ lý AI chuyên về văn hóa,
pháp luật và giáo dục Việt Nam. Trả lời ngắn gọn, chính xác, bằng tiếng Việt."*
followed by the raw question. `prompt: harness` reproduces the prompt of the
generate-and-judge harness that 14 of the 19 models went through. The 19 paper
entries record the settings of the run that produced them. These differ between
models; see `configs/models.yaml` and DISCREPANCIES #10.

`python -m vietcue.inference.generate --list leaderboard` lists the registered models.

## Re-running the experiments (paid API / GPU)

| Experiment | Commands |
|---|---|
| §3.2 frontier filter | `vietcue.construction.frontier_filter run <model> --input candidates.json`, then `… select` |
| §3.3 dedup audit | `vietcue.construction.dedup_audit groups` → `check` → `review` |
| §3.4 control set | `vietcue.control_set stage --stage {1,2,3}` → `sample` → `judge` |
| §4 judge validation | `vietcue.evaluation.judge_validation --all` |
| §4 judge stability | `vietcue.evaluation.judge_stability sample` → `rerun --run {1,2,3}` |
| §5 leaderboard | `vietcue.inference.generate leaderboard --all` → `vietcue.evaluation.judge_responses leaderboard all` |
| §7.2 cue rewrite | `vietcue.inference.generate cue_rewrite <model>` → `vietcue.evaluation.judge_responses cue_rewrite <model>` |
| App. G LM-match | `vietcue.evaluation.lm_match --model all` |
| App. H Qwen3-8B perplexity (GPU) | `vietcue.inference.qwen_ppl` |
| App. N fine-tuning (GPU) | `vietcue.finetune.sft_qwen3` (4B); `MODEL_NAME=Qwen/Qwen3-8B … --batch-size 4 --grad-acc-steps 8` (8B); then `judge_responses finetune all` |

Construction scripts that need the source textbooks or the unreleased
candidate pool read them from `VIETCUE_SOURCES` / `VIETCUE_WORKDIR`. They are
included for transparency.

## Output format

Generation and judge files share one schema:
`{"metadata": {...settings...}, "details": [{"id": …, …}]}`.
Answer records hold `question`, `gold_answer`, `model_answer` and `error`. Judge
records hold `score` (0–5), `raw_response` (truncated) and `error`.
`docs/PROVENANCE.md` traces every released file and module back to its origin.

## Reproducibility notes

**CLC lexicon revision (v2).** The original 166-term lexicon (`data/cultural_lexicon_166.json`,
built from an earlier 358-item pool) contained many generic words: country and region names
("việt nam" alone occurs in 53 of the 104 scorable test gold answers), administrative place
names, dates, bare article numbers and generic nouns. `data/cultural_lexicon_v2.json` removes
these, adds Vietnam-specific terms extracted from the test-set gold answers (selected without
looking at any model output), and maps a few aliases to a canonical term. CLC now uses v2 by
default and normalizes Vietnamese spelling (NFC, old/new tone placement); 82 of 247 test items
are scorable (38 for the non-echo variant), and `table5_clc` reports 95% bootstrap CIs.
`Lexicon(paths.LEXICON_V1)` reproduces the v1 numbers with the original matcher.

* The analysis needs no randomness except the seeded steps (seed 3407): the
  control-set sampling, the bootstrap CIs and the stability sample.
* No seed was passed to the generation or judge APIs. Closed-model snapshots
  change over time, so re-running inference will not reproduce the released
  answers exactly. The analysis therefore runs on the released outputs.
* The judge runs at temperature 1, the only value GPT-5 accepts. Re-scoring
  494 pairs three more times moves per-model means by ±0.07 on average
  (`vietcue.analysis.judge_stability`).
* `tests/test_paper_numbers.py` pins the reproduced numbers.

## Citation

BibTeX will be added on publication. Until then, please cite the paper title.

## License

Code: MIT ([LICENSE](LICENSE)). Data: CC BY-NC-SA 4.0 ([data/LICENSE](data/LICENSE)).
