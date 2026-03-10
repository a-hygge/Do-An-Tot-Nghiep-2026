"""§3.4 control set (control-250): items that small open-weight models fail.

Pipeline (each step resumable)::

    python -m vietcue.control_set stage --stage 1 --limit 20      # pilot
    python -m vietcue.control_set stage --stage 1                 # Qwen3-Next-80B on all 5,081 training items
    python -m vietcue.control_set stage --stage 2                 # Llama-3.1-8B on stage-1 failures
    python -m vietcue.control_set stage --stage 3                 # GPT-OSS-20B on stage-1∩2 failures
    python -m vietcue.control_set sample                          # stratified 250 (seed 3407)
    python -m vietcue.control_set judge                           # re-score the 3 filter models' answers
    python -m vietcue.analysis.table2_control                     # Table 2

A model "fails" an item when the leaderboard judge gives it CSAT <= 2 (the
complement of the accuracy criterion). Stages are sequential AND-filters: the
order changes only the cost, not the final intersection.
"""
from __future__ import annotations

import argparse
import random

from vietcue import data, llm, paths
from vietcue.inference.generate import answer
from vietcue.judge import judge_answer, judge_config, judge_metadata
from vietcue.metrics import PASS_THRESHOLD
from vietcue.utils import load_json, run_resumable, save_json

SEED = 3407
TARGET_N = 250
STAGE_ORDER = ['qwen3-next-80b', 'llama-3.1-8b', 'gpt-oss-20b']        # configs: control_filter
FILTER_MODELS = ['claude-opus-4.6', 'gemini-2.5-pro', 'gpt-5.4']        # answers stored in the train file
#: test-247 sub-topic sizes (Table 7); the control sample is stratified in proportion
TEST_TOPIC_COUNTS = {'Xã hội': 69, 'Tôn giáo': 24, 'Phong tục tập quán': 14, 'Giáo dục': 10,
                     'Nghệ thuật': 9, 'Chính trị': 7, 'Kinh tế': 4, 'History': 72, 'Law': 38}


def _topic(it: dict) -> str:
    return it.get('subcategory') or it['category'].capitalize()


def wrong_ids_path(stage: int):
    return paths.CONTROL_DIR / f'stage{stage}_wrong_ids.json'


# -----------------------------------------------------------------------------
def run_stage(stage: int, workers: int = 6, limit: int | None = None):
    model = STAGE_ORDER[stage - 1]
    cfg = llm.load_model('control_filter', model)
    train = {it['id']: it for it in data.train_items()}
    ids = sorted(train) if stage == 1 else load_json(wrong_ids_path(stage - 1))
    ids = ids[:limit] if limit else ids
    jcfg = judge_config()

    def process(it):
        rec = {'id': it['id'], 'category': it['category'], 'subcategory': it.get('subcategory'),
               'question': it['question'], 'gold_answer': it['answer']}
        ans, err = llm.with_retries(lambda: answer(cfg, it['question']), rate_limit_wait=10, other_wait=10)
        if ans is None:
            return {**rec, 'model_answer': '', 'score': None, 'error': f'GEN_FAIL: {err}'}
        res = judge_answer(it['question'], it['answer'], ans, cfg=jcfg, any_digit_fallback=False, raw_chars=400)
        return {**rec, 'model_answer': ans, 'score': res['score'], 'raw_judge': res['raw_response'],
                'error': None if res['error'] is None else
                ('PARSE_FAIL' if res['error'] == 'PARSE_FAIL' else f"JUDGE_FAIL: {res['error']}")}

    out = paths.CONTROL_OUT / f'stage{stage}_results.json'
    results = run_resumable([train[i] for i in ids], key=lambda r: r['id'], process=process, out_path=out,
                            metadata=judge_metadata(stage=stage, model_name=model, model_id=cfg['model_id']),
                            workers=workers, is_done=lambda r: r.get('score') is not None and not r.get('error'))
    wrong = sorted(r['id'] for r in results if r.get('score') is not None and r['score'] <= PASS_THRESHOLD)
    save_json(wrong, wrong_ids_path(stage))
    print(f'{model}: {len(wrong)} items with score <= {PASS_THRESHOLD} -> {wrong_ids_path(stage)}')


# -----------------------------------------------------------------------------
def _quota(n: int) -> dict:
    total = sum(TEST_TOPIC_COUNTS.values())
    quota = {t: round(n * c / total) for t, c in TEST_TOPIC_COUNTS.items()}
    quota[max(quota, key=quota.get)] += n - sum(quota.values())   # fix rounding drift
    return quota


def build_sample():
    """Stratified sample of the stage-3 survivors (all three weak models wrong)."""
    wrong = set(load_json(wrong_ids_path(3)))
    train = {it['id']: it for it in data.train_items()}
    pool = [train[i] for i in wrong if i in train]
    by_topic = {}
    for it in pool:
        by_topic.setdefault(_topic(it), []).append(it)

    n = min(TARGET_N, len(pool))
    rng = random.Random(SEED)
    sampled, short = [], 0
    for t, want in _quota(n).items():
        avail = sorted(by_topic.get(t, []), key=lambda it: it['id'])
        take = min(want, len(avail))
        short += want - take
        sampled.extend(rng.sample(avail, take) if take else [])
    if short:   # top up from other topics
        chosen = {it['id'] for it in sampled}
        spare = [it for items in by_topic.values() for it in sorted(items, key=lambda x: x['id'])
                 if it['id'] not in chosen]
        rng.shuffle(spare)
        sampled.extend(spare[:short])

    records = sorted(({'id': it['id'], 'category': it['category'].lower(), 'subcategory': it.get('subcategory'),
                       'question': it['question'], 'gold_answer': it['answer'],
                       **{f'{m}_answer': it.get(f'{m}_answer') for m in FILTER_MODELS}}
                      for it in sampled), key=lambda r: r['id'])
    save_json(records, paths.CONTROL_SET)
    print(f'pool {len(pool)} -> sample {len(records)} -> {paths.CONTROL_SET}')


# -----------------------------------------------------------------------------
def judge_frontier(workers: int = 6, limit: int | None = None):
    """Re-score the filter models' existing answers on control-250 with the leaderboard judge."""
    pairs = [{'id': r['id'], 'model_name': m, 'category': r['category'], 'subcategory': r.get('subcategory'),
              'question': r['question'], 'gold_answer': r['gold_answer'], 'model_answer': r[f'{m}_answer']}
             for r in load_json(paths.CONTROL_SET) for m in FILTER_MODELS if r.get(f'{m}_answer')]
    pairs = pairs[:limit] if limit else pairs
    cfg = judge_config()

    def process(p):
        res = judge_answer(p['question'], p['gold_answer'], p['model_answer'], cfg=cfg, any_digit_fallback=False)
        return {k: p[k] for k in ('id', 'model_name', 'category', 'subcategory')} | res

    run_resumable(pairs, key=lambda r: (r['id'], r['model_name']), process=process,
                  out_path=paths.CONTROL_OUT / 'control_250_scores.json', metadata=judge_metadata(),
                  workers=workers, is_done=lambda r: r.get('score') is not None and not r.get('error'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('stage')
    s.add_argument('--stage', type=int, required=True, choices=[1, 2, 3])
    for p in (s, sub.add_parser('judge')):
        p.add_argument('--workers', type=int, default=6)
        p.add_argument('--limit', type=int)
    sub.add_parser('sample')
    args = ap.parse_args()
    if args.cmd == 'stage':
        run_stage(args.stage, args.workers, args.limit)
    elif args.cmd == 'sample':
        build_sample()
    else:
        judge_frontier(args.workers, args.limit)


if __name__ == '__main__':
    main()
