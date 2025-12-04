# Provenance: original scripts → this repository

This repository was rebuilt from the earlier public release
(`Vietnamese-Culture-Eval-VietCuE`, code in `code/`, data in `dataset/`) and
from the working scripts that produced numbers missing from that release.
The research logic is unchanged. The following were checked:

* **API requests**: for 27 request types (every judge, every generation path,
  the filter, LM-match and dedup), the refactored code sends exactly the same
  model id, messages, max_tokens, temperature and endpoint as the original
  script. This was checked with mocked clients.
* **Deterministic steps**: the stability sample, the dedup batches, the
  control-250 sample and stage filters, and the 561-item filter selection are
  regenerated identically from the released inputs.
* **Reported numbers**: see `tests/test_paper_numbers.py` and the list at the
  end of `docs/DISCREPANCIES.md`.

## Code

| New module | Original source(s) | Change |
|---|---|---|
| `vietcue/prompts.py` | `judge_ablation/judge_prompts.py`, `pipeline/config.py`, `lm_match/run_lm_match.py` | Prompts kept verbatim. The five verbatim copies of the aspect prompt and parser were removed. |
| `vietcue/llm.py` | `pipeline/call_model.py`, `run_models/runner.py`, `version 02/.../call_model.py`, the `call_gpt5_azure` copies | One transport layer driven by `configs/models.yaml`. |
| `vietcue/judge.py` | `call_gpt5_azure` + `parse_score` in 7 scripts | One function. `any_digit_fallback` keeps both parser variants. |
| `vietcue/inference/generate.py` | `run_models/{runner,run_all}.py`, `pipeline/judge_models.py` (generation phase), `framing/run_framing.py`, `framing/openweight/run_inference.py` | One CLI for every model and split. |
| `vietcue/evaluation/judge_responses.py` | `run_judge_all_models.py`, `judge_framing.py`, `framing/openweight/judge.py`, `judge_finetune*.py` | One CLI. `PROFILES` keeps the per-run handling of empty answers. |
| `vietcue/evaluation/judge_validation.py` | `judge_ablation/run_judge.py` | Reads `outputs/judge_validation/gpt4o_answers.json`. |
| `vietcue/evaluation/judge_stability.py` | `exp1_judge_stability/{build_sample,rerun_judge}.py` | Same seed and quotas. |
| `vietcue/evaluation/lm_match.py` | `lm_match/run_lm_match.py` | Reads the leaderboard answers (see DISCREPANCIES #19). |
| `vietcue/control_set.py` | `control_set/{weak_models,run_stage,build_control_sample,judge_frontier}.py` | Merged into one module with subcommands. |
| `vietcue/construction/frontier_filter.py` | `version 02/LLM-as-judge/{judge_models,config,call_model,extract_low_csat}.py` | Merged. Self-judging kept. |
| `vietcue/construction/dedup_audit.py` | `exp5_duplicate_check/{build_groups,check_duplicates,analyze}.py` | Merged. |
| `vietcue/construction/{generate_qa,generate_qa_ban_sac,quality_check,auto_validation}.py` | `data_generation/*` | Verbatim except input paths (`VIETCUE_SOURCES`). |
| `vietcue/construction/{relabel_categories,redistribute_culture}.py` | `llm_match_scripts/{recategorize_v2,redistribute_vanhoa}.py` | Verbatim except paths (`VIETCUE_WORKDIR`). |
| `vietcue/construction/build_lexicon.py` | `tonghop/model1/analysis/build_gold_terms.py` | Loader inlined. Its input (the earlier 358-item pool) is not released. |
| `vietcue/inference/qwen_ppl.py` | `run_models/compute_qwen_ppl.py` | Paths only. |
| `vietcue/finetune/sft_qwen3.py` | `finetune/qwen3-4b/main.py` | Paths only. Used for both 4B and 8B. |
| `vietcue/finetune/legacy_sft_qwen3_8b_unsloth.py` | `finetune/qwen3-8b/main.py` | Paths only. Not used for reported numbers. |
| `vietcue/analysis/table2_control.py` | `control_set/analyze.py` | — |
| `vietcue/analysis/table3_judge_agreement.py` | `build_table1_final.py`, `build_table_judge_annotatorB.py` | One script with `--reference AB|B`. All 7 metrics for both references. |
| `vietcue/analysis/judge_stability.py` | `exp1_judge_stability/analyze_stability.py` | — |
| `vietcue/analysis/table4_leaderboard.py` | `paper_emnlp/analysis_v2/recompute_per_subcategory.py` | Reads the released scores instead of absolute paths. |
| `vietcue/analysis/table5_clc.py` | `analysis/exp_c1_clc_v2.py`, `analysis/clc_question_echo.py` | Shared `metrics.Lexicon`. |
| `vietcue/analysis/clc_validation.py` | `exp_c1_clc_csat_validation.py`, `clc_csat_per_subcat.py` | Reads the released train file. |
| `vietcue/analysis/co_ag.py` | `analysis/exp_c2_co_ag_v2.py` | Markers verbatim. |
| `vietcue/analysis/table6_cue_rewrite.py` | `analyze_framing_all4.py`, `framing/openweight/analyze.py` | Computes all 9 models from the judge files. Adds the Holm step that the paper reports. |
| `vietcue/analysis/table9_lm_match.py` | `compare_csat_vs_lmmatch.py`, `find_csat_vs_lmmatch_examples.py` | Acc_C computed instead of hard-coded. |
| `vietcue/analysis/difficulty.py` | `exp_c3_difficulty_v3_with_ppl.py`, `build_feature_table.py`, `recompute_question_chars.py`, `compute_ppl_csat.py` | Merged. Precomputed features in `outputs/features/`. |
| `vietcue/analysis/model_agreement.py` | `table1_workspace/code/llm_judge/analyze_table2_deep.py` (correlation part) | — |
| `vietcue/analysis/table13_finetune.py`, `table7_dataset.py`, `figures.py` | (no script, or hard-coded plots) | New. They compute the reported numbers and figures from released files. |

### Not ported (with reason)

| Original | Reason |
|---|---|
| `analysis/clc_bootstrap_ci.py` | The CI on the CLC gap between correct and incorrect answers is not reported in the paper. |
| `judge_ablation/build_table2.py` | Early 6-model leaderboard, superseded (stated in the release README). |
| `run_models/merge_outputs.py`, `pipeline/sample_data.json`, `pipeline/run.sh` | Format-conversion and smoke-test helpers, superseded by `generate.py` and `--limit`. |
| `analysis/load_data_v2.py` | Replaced by `vietcue/data.py`. It pointed to working paths outside the release. |
| `analysis/recompute_question_chars.py`, `build_feature_table.py` | Merged into `analysis/difficulty.py`. |
| `run_models/models_config.py` (release version) | It listed models that are not in the paper (gpt-5.5, claude-opus-4.7, …). The 19 paper models are now in `configs/models.yaml`. |

The original files remain in the earlier release and the working
directory. Nothing was deleted.

## Data and outputs

| Path | Source |
|---|---|
| `data/*`, `outputs/leaderboard/*`, `outputs/judge_validation/judge_scores/*`, `outputs/cue_rewrite/judge_scores/*`, `outputs/control_250/control_250_scores.json`, `outputs/lm_match/*.json`, `outputs/finetune/judge_scores/*` | Earlier public release. Byte-identical apart from file names (canonical model keys) and redaction of local paths in `metadata` (`outputs/MANIFEST_*.json`). |
| `outputs/cue_rewrite/responses/*` | Raw answers of the cue rewrite: collaborator run folder for the 6 proxy models, rebuttal Exp. 2 for the 3 open-weight models. |
| `outputs/lm_match/per_model/*` | Per-item LM-match judgements (collaborator run folder). |
| `outputs/finetune/responses/*` | Qwen3 base / per-epoch / final answers (collaborator run folder). |
| `outputs/control_250/stage{1,2,3}_results.json` | Weak-model answers and scores per filter stage (rebuttal Exp. 6). |
| `outputs/judge_stability/*` | Rebuttal Exp. 1 (sample, three re-runs, summary). |
| `outputs/construction/dedup_audit/*` | Rebuttal Exp. 5. |
| `outputs/construction/category_relabel/*` | Reports of the 9-category labelling (Table 7 counts). |
| `outputs/features/*` | `paper_emnlp/analysis_v2/results/` (question features, Qwen3-8B PPL). |
| `outputs/judge_validation/gpt4o_answers.json` | Extracted (id, question, gold, GPT-4o answer) from the original working test file. `sample_id` follows the judge run. |
