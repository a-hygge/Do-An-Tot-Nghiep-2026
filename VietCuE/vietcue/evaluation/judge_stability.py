"""§4 judge stability: re-score a 494-pair sample (26 items x 19 models) three
more times with the leaderboard judge. Run 0 is the released leaderboard score.

    python -m vietcue.evaluation.judge_stability sample          # -> sample_494.json (seed 3407)
    python -m vietcue.evaluation.judge_stability rerun --run 1 --limit 30 --out-dir outputs/_pilot
    python -m vietcue.analysis.judge_stability                   # ±0.07, Spearman 0.86

The 26 probe items are drawn per category with quotas 19 / 4 / 3 for the
earlier 3-way labels culture / law / history (outputs/features), seed 3407.
"""
from __future__ import annotations

import argparse
import random
from pathlib import Path

from vietcue import data, paths
from vietcue.judge import judge_answer, judge_config, judge_metadata
from vietcue.utils import load_json, run_resumable, save_json

SEED = 3407
CATEGORY_QUOTA = {'culture': 19, 'law': 4, 'history': 3}   # proportional, sums to 26
SAMPLE = paths.JUDGE_STABILITY / 'sample_494.json'


def build_sample(out: Path = SAMPLE) -> list[dict]:
    """Stratified probe of 26 items, paired with every leaderboard model's answer + score."""
    items = data.test_items()
    dom = data.domain_v1()
    by_cat = {}
    for qid in items:
        by_cat.setdefault(dom[qid].lower(), []).append(qid)
    rng = random.Random(SEED)
    probe = sorted(q for cat, n in CATEGORY_QUOTA.items() for q in rng.sample(sorted(by_cat[cat]), n))

    records = []
    for model in sorted(data.leaderboard_models()):
        ans, sc = data.responses(model), data.leaderboard_scores(model)
        for qid in probe:
            records.append({'id': qid, 'category': dom[qid].lower(), 'question': items[qid]['question'],
                            'gold_answer': items[qid]['gold_answer'], 'model_name': model,
                            'model_answer': ans[qid], 'run0_score': sc[qid]})
    save_json(records, out)
    print(f'{len(probe)} probe items x {len(records) // len(probe)} models = {len(records)} pairs -> {out}')
    return records


def rerun(run_id: int, workers: int = 3, limit: int | None = None, out_dir: Path | None = None):
    records = load_json(SAMPLE)
    records = records[:limit] if limit else records
    cfg = judge_config()

    def process(rec):
        res = judge_answer(rec['question'], rec['gold_answer'], rec['model_answer'],
                           cfg=cfg, any_digit_fallback=False)
        return {'id': rec['id'], 'model_name': rec['model_name'], 'category': rec['category'], **res}

    out = (out_dir or paths.JUDGE_STABILITY) / f'run_{run_id}.json'
    run_resumable(records, key=lambda r: (r['id'], r['model_name']), process=process, out_path=out,
                  metadata=judge_metadata(run=run_id), workers=workers,
                  is_done=lambda r: r.get('score') is not None and not r.get('error'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('sample')
    s.add_argument('--out', type=Path, default=SAMPLE)
    r = sub.add_parser('rerun')
    r.add_argument('--run', type=int, required=True, choices=[1, 2, 3])
    r.add_argument('--workers', type=int, default=3)
    r.add_argument('--limit', type=int)
    r.add_argument('--out-dir', type=Path)
    args = ap.parse_args()
    if args.cmd == 'sample':
        build_sample(args.out)
    else:
        rerun(args.run, args.workers, args.limit, args.out_dir)


if __name__ == '__main__':
    main()
