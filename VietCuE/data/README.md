# VietCuE data

Benchmark inputs released with the paper. Model answers and judge scores are in
`../outputs/`. Licence: CC BY-NC-SA 4.0 ([LICENSE](LICENSE)). Items taken from
standardised examinations keep the licence of their primary sources.

| File | Content |
|---|---|
| `VietCuE_test_247.json` | **Test set** (247 items). Top-level `{dataset, description, n_items, fields, items}`. Each item has `id`, `category` (History / Law / Culture), `subcategory` (a Culture sub-topic in Vietnamese, `null` otherwise), `question` and `gold_answer`. |
| `VietCuE_train_5081.json` | **Training corpus** (5,081 items). Each item has `id`, `category`, `subcategory`, `question` and `answer`, plus `gpt_answer` and the answers of the three filter models. These are `{model}_answer`, `{model}_csat_score` and `{model}_csat_reasoning` for `claude-opus-4.6`, `gemini-2.5-pro` and `gpt-5.4`. The 1–5 scores are LLM self-scores from the filter run, not human scores. |
| `cultural_lexicon_166.json` | Lexicon for Cultural Lexicon Coverage, keyed `History` (66), `Law` (26) and `Culture` (93): 166 unique terms. |
| `duplicate_groups.json` | Groups of flagged near-duplicates. Items are flagged, not deleted, and every paper count includes them. D001–D130 come from the audit (172 proposed pairs, 139 confirmed). D131 is an exact duplicate in train. D132 is a near-duplicate pair spanning train and test (train 4235 / test 4238). |
| `control_250/` | `control_250.json`: 250 training items that Qwen3-Next-80B, Llama-3.1-8B and GPT-OSS-20B all fail (CSAT ≤ 2), stratified by sub-topic, with the filter models' existing answers. `stage{1,2,3}_wrong_ids.json` hold the sequential filter stages. |
| `cue_rewrite/` | Three parallel versions of the 247 test items: `v1_original`, `v2_vn_explicit` (prefixed with "Ở Việt Nam,") and `v3_tq_explicit` (prefixed with "Ở Trung Quốc,"). Gold answers are unchanged. |
| `human_annotations/annotator_B.xlsx` | Human CSAT scores (0–5) for GPT-4o's answers, sample_id 73–247. |
| `human_annotations/excluded/` | Annotator A (sample_id 1–175) and the agreement report between A and B. A's scores coincide with LLM scores that were pre-filled in the annotation sheet, so they are not an independent human judgement. They are kept to reproduce Table 3 of the paper; see `../docs/DISCREPANCIES.md` #7. |

Category labels: the nine leaderboard categories are History, Law, and the
seven Culture sub-topics (`Xã hội` Society, `Tôn giáo` Religion,
`Phong tục tập quán` Customs, `Giáo dục` Education, `Nghệ thuật` Arts,
`Chính trị` Politics, `Kinh tế` Economy). `vietcue.data.topic()` maps an item to
its English label.

Item `id`s are stable across every file in `data/` and `outputs/`. Join on `id`.

Sources: Vietnamese National High School Graduation Examinations and
high-school semester exams, plus questions generated from five Vietnamese
textbooks on history, culture and law (paper App. C). The textbooks and the
6,126-item candidate pool are not redistributed.
