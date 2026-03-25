"""§4 judge validation: score GPT-4o's 247 answers with each of the four
candidate GPT-5 judge prompts (zero-shot, CoT, few-shot, aspect-based).

Input : outputs/judge_validation/gpt4o_answers.json
Output: outputs/judge_validation/judge_scores/{strategy}.json
Table : python -m vietcue.analysis.table3_judge_agreement

    python -m vietcue.evaluation.judge_validation --strategy zero_shot --limit 5 --out-dir outputs/_pilot
    python -m vietcue.evaluation.judge_validation --all
"""
from __future__ import annotations

import argparse
from pathlib import Path

from vietcue import paths
from vietcue.judge import judge_answer, judge_config, judge_metadata
from vietcue.prompts import PROMPT_FN
from vietcue.utils import details, run_resumable

ANSWERS = paths.JUDGE_VALIDATION / 'gpt4o_answers.json'


def run(strategy: str, workers: int = 3, limit: int | None = None, out_dir: Path | None = None):
    items = details(ANSWERS)
    items = items[:limit] if limit else items
    cfg = judge_config()

    def process(it):
        res = judge_answer(it['question'], it['gold_answer'], it['gpt4o_answer'],
                           strategy=strategy, cfg=cfg)
        return {'sample_id': it['sample_id'], 'original_id': it['id'], **res}

    out = (out_dir or paths.JUDGE_VALIDATION / 'judge_scores') / f'{strategy}.json'
    run_resumable(items, key=lambda r: r['sample_id'], process=process, out_path=out,
                  metadata=judge_metadata(strategy, base_model='gpt_answer (GPT-4o)'),
                  workers=workers, is_done=lambda r: r.get('score') is not None and not r.get('error'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--strategy', choices=list(PROMPT_FN))
    ap.add_argument('--all', action='store_true', help='all four strategies in turn')
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--limit', type=int)
    ap.add_argument('--out-dir', type=Path)
    args = ap.parse_args()
    if not (args.all or args.strategy):
        ap.error('give --strategy or --all')
    for s in (PROMPT_FN if args.all else [args.strategy]):
        run(s, args.workers, args.limit, args.out_dir)


if __name__ == '__main__':
    main()
