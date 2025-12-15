# Differences between the paper and the code / data

Reference text: ARR submission 7093, *VietCuE: A Discriminator-Filtered Benchmark
and Multi-Axis Protocol for Diagnosing Cultural Knowledge in LLMs*. Each entry
gives what the paper says, what the code and released data show, and the
evidence. The refactoring did **not** change any of these behaviours. The code
reproduces what was actually run, and every reported number that can be
recomputed is recomputed from the released files (see
`tests/test_paper_numbers.py`).

Severity: **A** = changes a claim or a reported number; **B** = method detail that
the paper states differently; **C** = documentation or wording.

## Summary: what needs fixing, by severity

`#` refers to the detailed entries below. "Where to fix" is either the paper
text, a re-run, or the earlier public release.

| Sev. | # | Issue | Paper says | Code / data show | Where to fix |
|---|---|---|---|---|---|
| **A** | 1 | Who scores the frontier filter | A GPT-5 judge scores all three filter models' answers | Each filter model scored its own answer (temperature 0.1); GPT-5 played no part in filtering | Paper: §3.2, Fig. 2, App. E, §4 judge identity, App. F |
| **A** | 2 | Third filter model | GPT-5.4 Pro | GPT-5.4. The "GPT-5.4 Pro" row of Table 2 combines 5.4 Pro's test score with 5.4's control score | Paper: §3.2, Table 2, App. F, † marks in Table 4 |
| **A** | 7 | Human reference in Table 3 | Mean of 2 annotators, κq = 0.742 | Annotator A equals the pre-filled LLM scores. With annotator B only, κq = 0.678 (aspect is still the best prompt) | Paper: §4, Table 3 |
| **A** | 10 | Generation settings of the 19 models | Not stated | Four runs with different prompts, temperatures and max_tokens. Opus 4.6 and Gemini 2.5 Pro reuse their filter-stage answers | Paper: §5 Setup and App. A (state them), or re-run with one setting |
| **A** | 12 | GPT-OSS 120B / 20B | Scores and CLC come from the same answers | Scores come from an earlier, unsaved run; the released answers (used for CLC) come from a later run | Re-judge the released answers, or add a note |
| **A** | 13 | Scores used to validate CLC (5,973 pairs) | "GPT-5 with the direct prompt" | Self-scores of the three filter models | Paper: §6, Fig. 3, App. K |
| **A** | 19 | Table 9 (LM-match) | Both metrics on the same 4,693 answers | For GPT-5, Gemini 3.1 Pro, Qwen3.5 and Llama 3.3, LM-match judged another generation run (1 / 0 / 0 / 10 of 247 answers match) | Re-run LM-match on the leaderboard answers, or revise App. G |
| **A** | 20 | PPL in App. H | Teacher-forced over the gold answer | Over Qwen3-8B's own generated answer | Revise the text, or re-run as described |
| **A** | 22 | R² in App. I (0.168 / 0.140) | With domain indicators | Reproduced only with the earlier 3-way domain label (180/36/31); the released labels give 0.141 / 0.128 | Update the numbers, or name the label used |
| **A** | 4 | Train–test duplicate | "No confirmed pair involves a test item" | Group D132: train 4235 / test 4238 | Paper: §3.3 (fix the sentence or handle the pair) |
| **A** | 14 | App. L ("34 of 50", Table 12) | 50 outputs inspected, 34 with a substitution | No script or data; "Phong Châu" and "tình nghĩa" are not in the lexicon | Redo the analysis, or drop App. L |
| **A** | 23 | Partial correlation in App. I | ρ = +0.055 (p = .39); +0.151 (p = .018) | No script; not reproducible | Recompute, or remove |
| **B** | 3 | Screening vs filter order | The filter runs on the 5,983 screened items | The filter ran on all 6,126 items (561 unchanged) | Paper: Fig. 2 |
| **B** | 6 | Lexicon structure | Nine sub-topics; NER over gold references | Three keys (66/26/93); NER over the earlier 358-item pool | Paper: App. O |
| **B** | 9 | "All judging uses the same GPT-5" | Holds everywhere | Not for the filter (#1) or the training-pair scores (#13) | Paper: App. A |
| **B** | 18 | Cue-rewrite judging protocol | One protocol | 6 models score empty answers 0; the 3 open-weight models skip them and use a stricter parser | Add a note, or re-judge uniformly |
| **B** | 21 | Length definition | "Whitespace tokens" | Table 10 uses word-segmented counts; App. I uses `\w+` syllable counts | Paper: App. H / I |
| **B** | 26 | 8B fine-tuning script | The release README names the Unsloth script | Table 13 comes from the TRL script (`MODEL_NAME=Qwen/Qwen3-8B`) | Earlier release README (the paper text is correct) |
| **B** | 11 | Runner temperature in the release | — | The released `runner.py` sends no temperature; the original did | Earlier release code (fixed here) |
| **C** | 15 | Co/Ag p-value | p < 10⁻⁹ | p = 2.8 × 10⁻⁹ | Change to p < 10⁻⁸ |
| **C** | 16 | n in Table 6 | n ∈ [246, 247] | DeepSeek-R1 v2: 220; Qwen3.5 v2 / v3: 240 | Table 6 caption |
| **C** | 25 | Mean pairwise Spearman in App. J | 0.40 | 0.418 | Update the number |
| **C** | 24 | Q5 range in Table 11 | 1.24–1.35 | 1.24–1.498 | Update the number |
| **C** | 5 | Question-generation model | GPT-4 | `gpt-4o-2024-11-20` | Paper: §3.1, App. C |
| **C** | 8 | EM in Table 3 | "Exact integer match" | Against the human mean rounded with Python `round` | Add a method note |
| **C** | 17 | Holm correction | Applied | No original script applied it; now implemented and every asterisk matches | No paper change needed |
| **C** | 27 | Release dataset README | `category` has 9 sub-topics | `category` has 3 values; the sub-topic is in `subcategory` | Earlier release README (fixed here) |

Suggested order: #1, #2, #7, #10 and #13 need only text changes. #12, #19
and #20 need a re-run (judge or GPU) to keep the claim. #14 and #23 have no
evidence behind them and should be redone or removed.

## Dataset construction (§3, App. C–F)

| # | Sev. | Paper | Code / data | Evidence |
|---|---|---|---|---|
| 1 | A | "A GPT-5 judge scores each answer against the gold with a direct-scoring prompt" (§3.2, Fig. 2, App. E). The same GPT-5 is the filter judge, the leaderboard judge and an evaluated model (§4). | Each filter model scored **its own** answer with the direct 1–5 prompt (temperature 0.1, max_tokens 8192, provider SDKs). GPT-5 played no part in filtering. | Original harness `version 02/LLM-as-judge/judge_models.py` uses `MODEL` for both phases. Its README says "Cùng một MODEL đảm nhận cả 2 phase". Reproduced by `vietcue/construction/frontier_filter.py`. The 561-item selection is reproduced exactly. |
| 2 | A | Filter models are Gemini 2.5 Pro, Claude Opus 4.6 and **GPT-5.4 Pro**. | The third filter model is **GPT-5.4** (`gpt-5.4_answer`, output folder `gpt-5.4`). The GPT-5.4 Pro row of Table 2 therefore combines GPT-5.4 Pro's test-247 score with GPT-5.4's control-250 score. App. F also counts GPT-5.4 Pro as a filter answerer. | `data/VietCuE_train_5081.json` fields. `vietcue/analysis/table2_control.py` (`TEST_COLUMN`). |
| 3 | B | Fig. 2: screening (6,126 → 5,983) happens before the frontier filter. | The filter outputs cover all **6,126** candidates. The count of 561 that pass is the same either way. | `version 02/LLM-as-judge/output/*/results.json` (6,126 items each). |
| 4 | A | "No confirmed pair involves a test item" (§3.3). | `duplicate_groups.json` group **D132** flags a near-duplicate pair across train and test (train 4235, test 4238). It also has an exact-duplicate pair D131 (61, 1452) on top of the 130 groups built from the 139 confirmed pairs. | `data/duplicate_groups.json`. No script builds this file; it was assembled by hand from `outputs/construction/dedup_audit/REVIEW_ME.md`. |
| 5 | C | Questions were "generated by GPT-4". | The generation scripts call `gpt-4o-2024-11-20` (Azure). | `vietcue/construction/generate_qa*.py`. |
| 6 | B | The lexicon is "partitioned across the nine sub-topics … Economy has no entries", and it was extended "with NER over gold references" (App. O). | The JSON file has three keys: History 66, Law 26, Culture 93 (166 unique terms). The NER extension ran over the earlier **358-item** pool, not over the released references. | `data/cultural_lexicon_166.json`; `vietcue/construction/build_lexicon.py`. |

## Judge validation (§4, App. D–E)

| # | Sev. | Paper | Code / data | Evidence |
|---|---|---|---|---|
| 7 | A | The human reference averages two annotators (κq = 0.748 between them). The aspect prompt reaches κq = 0.742 and α = 0.734 (Table 3). | Annotator A's 175 scores equal the LLM scores that were pre-filled in the annotation sheet, so they are not independent. With annotator B alone (175 items), the aspect prompt gives κq = **0.678** and α = 0.673, and it is still the best of the four prompts. | `data/human_annotations/excluded/README.md`. `python -m vietcue.analysis.table3_judge_agreement --reference AB` reproduces the paper's table and `--reference B` gives the B-only table. |
| 8 | C | EM is "exact integer match". | EM (and κq) compare against the human mean **rounded with Python `round`** (ties to even). This is what reproduces 41.3 / 42.5 / 51.4 / 61.1. | `vietcue/metrics.py::agreement`. |
| 9 | B | All judging uses the same GPT-5 model. | This holds for the leaderboard, the stability check, the rewrite, the control set and fine-tuning (`azure/gpt-5`, temperature 1, max_tokens 4000). It does not hold for the filter (#1) or for the training-pair scores used in §6 and App. K (#13). | `configs/models.yaml → judges`. |

## Leaderboard (§5, Table 4)

| # | Sev. | Paper | Code / data | Evidence |
|---|---|---|---|---|
| 10 | A | "Each model gives one answer per question." No generation settings are reported. | The 19 models were answered in **four runs with different prompts and decoding settings**. (a) 12 models went through the proxy harness: system prompt "Bạn là một chuyên gia trả lời câu hỏi…", user message prefixed with "Câu hỏi:", max_tokens 4000, provider-default temperature. (b) Claude Opus 4.6 and Gemini 2.5 Pro reuse the **filter-stage answers**: same prompt, temperature 0.1, max_tokens 8192, so their items were selected on these very answers. (c) GPT-5 (temperature 1, max_tokens 16000) and Gemini 3.1 Pro (temperature 0.3, max_tokens 16000) went through LiteLLM with system prompt "Bạn là trợ lý AI chuyên về…" and the raw question. (d) Qwen3.5-397B, Qwen3-Next-80B and Llama-3.3-70B went through NVIDIA NIM (temperature 0.3, max_tokens 600). | Metadata of `outputs/leaderboard/responses/*.json`; the original runner in `table1_workspace/code/run_models/`. All of this is recorded in `configs/models.yaml`. |
| 11 | B | — | The public release's `run_models/runner.py` sends **no temperature**, although its outputs record `temperature: 0.3`. The original runner did send it. | Fixed in `configs/models.yaml` / `vietcue/inference/generate.py`. The requests are verified to be identical to the original runner's. |
| 12 | A | Table 5 (CLC) and Table 4 refer to the same answers. | The leaderboard scores of **GPT-OSS 120B and 20B** come from an earlier generation run whose answers were not kept. The released answers, and so their CLC, come from a later run. | Note in the release's dataset README; `configs/models.yaml`. |

## CLC (§6, App. K–L)

| # | Sev. | Paper | Code / data | Evidence |
|---|---|---|---|---|
| 13 | A | The 5,973 training pairs are "scored by GPT-5 with the direct-scoring prompt". | They are the filter run's **self-scores** (#1). | `{model}_csat_score` in the train file; `vietcue/analysis/clc_validation.py`. |
| 14 | A | App. L: 50 GPT-5 outputs were inspected and 34 contain a substitution. Table 12 gives the examples "Phong Châu" and "tình nghĩa". | No script or data exists for this inspection. Neither term is in the 166-term lexicon. | `Lexicon().terms`. |

## Cue dependence (§7, App. M)

| # | Sev. | Paper | Code / data | Evidence |
|---|---|---|---|---|
| 15 | C | Δ_Co–Ag = +0.121 with p < 10⁻⁹. | Δ = +0.121 reproduces. The two-sided Mann–Whitney p is **2.8 × 10⁻⁹**. | `vietcue/analysis/co_ag.py`. |
| 16 | C | Table 6: n ∈ [246, 247] items per model. | n = **220** for DeepSeek-R1 v2, and n = **240** for Qwen3.5 397B v2 and v3. | `vietcue/analysis/table6_cue_rewrite.py`. |
| 17 | C | Holm correction across the 18 tests. | No original script applied Holm. It is implemented in `metrics.holm` and reproduces every asterisk in Table 6. | `table6_cue_rewrite.py`. |
| 18 | B | One judging protocol. | The six proxy models (judged first) and the three open-weight models (judged later) treat empty answers and unparsable replies differently. Empty answers score 0 in the first group and are skipped in the second. The parser also differs (with or without the any-digit fallback). | `vietcue/evaluation/judge_responses.py::PROFILES`. |

## Appendices G–N

| # | Sev. | Paper | Code / data | Evidence |
|---|---|---|---|---|
| 19 | A | Table 9 compares the two metrics "on the same 4,693 outputs". | For **GPT-5, Gemini 3.1 Pro, Qwen3.5 397B and Llama 3.3 70B**, the released LM-match judgements were made on another generation run. Only 1, 0, 0 and 10 of the 247 judged answers, respectively, match the leaderboard answers. The original builder also hard-coded Acc_C. | `outputs/lm_match/per_model/*.json` compared with `outputs/leaderboard/responses/*.json`. |
| 20 | A | App. H: PPL and entropy are computed "over the gold answer, teacher-forced". | The code computes them over **Qwen3-8B's own greedy answer** (max 256 new tokens, thinking off). It does not use the gold answer. | `vietcue/inference/qwen_ppl.py`; the `answer` column of `outputs/features/qwen3_8b_ppl_entropy.csv`. |
| 21 | B | App. H: `q_len`, `ref_len` are "whitespace-token counts". | Table 10 and ρ(PPL, ref_len) = +0.248 use **word-segmented** counts (mean 13.2 / 24.7). The App. I correlations and regression use `\w+` syllable counts (mean 17.2 / 30.8). | `vietcue/analysis/difficulty.py`. |
| 22 | A | App. I: R² = 0.168 vs 0.140 "with domain indicators". | This is reproduced only with an **earlier 3-way domain label** (Culture 180 / Law 36 / History 31). That label is not part of the released test set and differs from Table 7 (Culture 137 / History 72 / Law 38). The released labels give 0.141 vs 0.128. The same earlier label drives the stability sample and the dedup groups. It now ships in `outputs/features/question_features.csv`. | `vietcue/data.py::domain_v1`. |
| 23 | A | App. I: the partial correlation drops to ρ = +0.055 (p = .39), with a residual ρ = +0.151 (p = .018). | No script exists. Not reproduced. | — |
| 24 | C | Table 11: Q5 PPL range is 1.24–1.35. | The data's maximum is 1.498. All means and percentages match. | `difficulty.py`. |
| 25 | C | App. J: mean pairwise Spearman = 0.40. | The released scores give **0.418** (range 0.14–0.65). The 5 hard items and 0 easy items match. | `vietcue/analysis/model_agreement.py`. |
| 26 | B | App. A: the two SFT runs use identical settings. | Every Table 13 number comes from the TRL script (`sft_qwen3.py`; 8B run with `MODEL_NAME=Qwen/Qwen3-8B --batch-size 4 --grad-acc-steps 8`). The release's Unsloth `qwen3-8b/main.py`, documented there as the 8B setup, produced no reported number. It is kept as `legacy_sft_qwen3_8b_unsloth.py`. | Source mapping in the original `judge_finetune*.py`. |
| 27 | C | The dataset README says the test `category` is one of nine sub-topics. | The file stores `category` ∈ {History, Law, Culture} plus a Vietnamese `subcategory`. | `data/VietCuE_test_247.json`. The new `data/README.md` describes it correctly. |

## Numbers verified as reproduced exactly

Table 2 (including the CIs), Table 3 (A+B reference), the judge-stability numbers
(±0.071, max 0.152, ρ̄ = 0.863, range 0.80–0.96), Table 4 and the group means,
Finding 1 (0/247 items, 14/19 models), Table 5, Figure 3 and the App. B bins
(ρ = 0.116), the App. K lifts, Δ_Co–Ag, Table 6 and App. M, Table 7, Table 8,
Table 9 (as computed from the released files), Table 10, the App. I
correlations and R², the Table 11 means, App. J (except #25), and Table 13.
