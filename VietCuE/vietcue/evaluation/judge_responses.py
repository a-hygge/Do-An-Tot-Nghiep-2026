"""Score model answers with the aspect-based GPT-5 judge (§4-§7, App. N).

One script for every judged set of answers:

    leaderboard  outputs/leaderboard/responses/{model}.json
                 -> outputs/leaderboard/judge_scores/{model}.json          (Table 4, 8)
    cue_rewrite  outputs/cue_rewrite/responses/{version}/{model}.json
                 -> outputs/cue_rewrite/judge_scores/{version}/{model}.json (Table 6)
    finetune     outputs/finetune/responses/{name}.json
                 -> outputs/finetune/judge_scores/{name}.json               (Table 13)

Examples
--------
    python -m vietcue.evaluation.judge_responses leaderboard gpt-4o --limit 10 --out-dir outputs/_pilot
    python -m vietcue.evaluation.judge_responses cue_rewrite qwen3.5-397b --version all
    python -m vietcue.evaluation.judge_responses finetune qwen3-8b-sft-epoch5

The judge call is identical everywhere (``vietcue.judge``). What differed
between the original runs is only how empty answers and unparsable replies
were handled; ``PROFILES`` reproduces each run exactly.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from vietcue import paths
from vietcue.judge import judge_answer, judge_config, judge_metadata
from vietcue.utils import load_json, run_resumable

# empty: 'judge' = send the empty answer to the judge,
#        'zero'  = score 0 (rubric: refusal / no answer) without calling the judge,
#        'skip'  = leave the item out (it is then missing from the paired tests).
PROFILES = {
    'leaderboard':            dict(empty='judge', any_digit_fallback=True,  raw_chars=300),
    'finetune':               dict(empty='zero',  any_digit_fallback=True,  raw_chars=300),
    'cue_rewrite':            dict(empty='zero',  any_digit_fallback=True,  raw_chars=300),
    'cue_rewrite_openweight': dict(empty='skip',  any_digit_fallback=False, raw_chars=500),
}
#: cue-rewrite models answered and judged in the later open-weight run (§7.2)
OPENWEIGHT_CUE_MODELS = {'qwen3.5-397b', 'qwen3-next-80b', 'llama-3.3-70b'}


def _answer_of(rec: dict) -> str:
    return (rec.get('model_answer') or rec.get('answer') or '').strip()


def judge_file(src: Path, dst: Path, profile: str, workers: int = 3, limit: int | None = None) -> Path:
    prof = PROFILES[profile]
    recs = load_json(src)['details']
    if prof['empty'] == 'skip':
        recs = [r for r in recs if _answer_of(r) and not r.get('error')]
    recs = recs[:limit] if limit else recs
    cfg = judge_config()

    def process(rec):
        base = {'id': rec['id'], 'category': rec.get('category')}
        ans = _answer_of(rec)
        if not ans and prof['empty'] == 'zero':
            return {**base, 'score': 0, 'raw_response': '[EMPTY ANSWER -> score 0]', 'error': None}
        res = judge_answer(rec['question'], rec['gold_answer'], ans, cfg=cfg,
                           any_digit_fallback=prof['any_digit_fallback'], raw_chars=prof['raw_chars'])
        return {**base, **res}

    meta = judge_metadata(source_file=src.relative_to(paths.ROOT).as_posix()
                          if src.is_relative_to(paths.ROOT) else src.name, profile=profile)
    run_resumable(recs, key=lambda r: r['id'], process=process, out_path=dst, metadata=meta,
                  workers=workers, is_done=lambda r: r.get('score') is not None and not r.get('error'))
    return dst


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('target', choices=['leaderboard', 'cue_rewrite', 'finetune'])
    ap.add_argument('name', help="model key (leaderboard / cue_rewrite) or response file stem (finetune); 'all' for every file")
    ap.add_argument('--version', choices=paths.CUE_VERSIONS + ['all'], default='all')
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--limit', type=int, help='first N answers only (pilot)')
    ap.add_argument('--out-dir', type=Path, help='write scores here instead of outputs/')
    args = ap.parse_args()

    jobs = []  # (src, dst, profile)
    if args.target == 'cue_rewrite':
        versions = paths.CUE_VERSIONS if args.version == 'all' else [args.version]
        for v in versions:
            srcs = sorted((paths.CUE_REWRITE_OUT / 'responses' / v).glob('*.json')) if args.name == 'all' \
                else [paths.CUE_REWRITE_OUT / 'responses' / v / f'{args.name}.json']
            for src in srcs:
                prof = 'cue_rewrite_openweight' if src.stem in OPENWEIGHT_CUE_MODELS else 'cue_rewrite'
                dst = (args.out_dir or paths.CUE_REWRITE_OUT / 'judge_scores') / v / src.name
                jobs.append((src, dst, prof))
    else:
        src_dir = paths.RESPONSES if args.target == 'leaderboard' else paths.FINETUNE_OUT / 'responses'
        dst_dir = args.out_dir or (paths.JUDGE_SCORES if args.target == 'leaderboard'
                                   else paths.FINETUNE_OUT / 'judge_scores')
        srcs = sorted(src_dir.glob('*.json')) if args.name == 'all' else [src_dir / f'{args.name}.json']
        jobs = [(s, dst_dir / s.name, args.target) for s in srcs]

    for src, dst, prof in jobs:
        if not src.exists():
            print(f'[skip] {src} not found - run vietcue.inference.generate first')
            continue
        judge_file(src, dst, prof, args.workers, args.limit)


if __name__ == '__main__':
    main()
