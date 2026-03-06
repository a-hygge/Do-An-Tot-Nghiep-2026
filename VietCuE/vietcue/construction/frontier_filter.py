"""§3.2 frontier-discriminator filter.

Each filter model (Claude Opus 4.6, Gemini 2.5 Pro, GPT-5.4 - see
``configs/models.yaml -> filter_run``) answers every candidate, then its answer
is scored 1-5 with the direct prompt (``prompts.FILTER_JUDGE_PROMPT``). An item
passes the filter when all three scores are below 3.

    python -m vietcue.construction.frontier_filter run claude-opus-4.6 --input candidates.json --limit 10
    python -m vietcue.construction.frontier_filter select   # -> filter_pass.json (561 items in the paper run)

As in the original run (harness first commit, 2026-04-28), the *same* model
that answered also scores its answer, with temperature 0.1 and max_tokens
8192 for both calls. The paper text describes a GPT-5 judge instead; see
docs/DISCREPANCIES.md. The candidate pool (6,126 items) is not released;
pass any JSON list of {id, category, question, answer[, context]}.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from vietcue import llm, paths
from vietcue.inference.generate import answer
from vietcue.prompts import FILTER_JUDGE_PROMPT, build_filter_judge_input, parse_filter_judge_json
from vietcue.utils import load_json, run_resumable, save_json

OUT = paths.CONSTRUCTION_OUT / 'frontier_filter'
FILTER_MODELS = ['claude-opus-4.6', 'gemini-2.5-pro', 'gpt-5.4']
PASS_BELOW = 3


def run(model: str, input_path: Path, workers: int = 10, limit: int | None = None):
    cfg = llm.load_model('filter_run', model)
    items = load_json(input_path)
    items = items[:limit] if limit else items
    ak, sk, rk = f'{model}_answer', f'{model}_csat_score', f'{model}_csat_reasoning'

    def process(it):
        it = dict(it)
        ans, _ = llm.with_retries(lambda: answer(cfg, it['question'], it.get('context')), tries=5)
        it[ak] = ans
        if not ans:
            it[sk], it[rk] = None, 'Không có câu trả lời từ model'
            return it
        judge_in = build_filter_judge_input(it['question'], it['answer'], ans, it.get('context'))

        def _score():
            parsed = parse_filter_judge_json(llm.chat(cfg, judge_in, system=FILTER_JUDGE_PROMPT))
            return int(parsed['score']), parsed.get('reasoning', '')

        res, _ = llm.with_retries(_score, tries=5)
        it[sk], it[rk] = res if res else (None, 'Judge thất bại sau retry')
        return it

    # the harness stored a flat list; keep records in {"details": [...]} like every other output
    run_resumable(items, key=lambda r: str(r['id']), process=process,
                  out_path=OUT / model / 'results.json',
                  metadata={'model': model, 'judge': f'{model} (self)', 'temperature': cfg['temperature'],
                            'max_tokens': cfg['max_tokens']},
                  workers=workers, is_done=lambda r: r.get(sk) is not None)


def _records(path: Path) -> list[dict]:
    d = load_json(path)
    return d['details'] if isinstance(d, dict) else d   # the original harness wrote a flat list


def select(out_path: Path = OUT / 'filter_pass.json', run_dir: Path = OUT) -> list[dict]:
    """Items whose answers from all filter models scored below 3 (extract_low_csat.py)."""
    runs = {m: {str(r['id']): r for r in _records(run_dir / m / 'results.json')} for m in FILTER_MODELS}
    passed = []
    for sid, base in runs[FILTER_MODELS[0]].items():
        recs = [runs[m].get(sid, {}) for m in FILTER_MODELS]
        scores = [r.get(f'{m}_csat_score') for m, r in zip(FILTER_MODELS, recs)]
        if all(isinstance(s, int) and s < PASS_BELOW for s in scores):
            item = {k: base.get(k) for k in ('id', 'category', 'question', 'answer', 'gpt_answer')}
            for m, r in zip(FILTER_MODELS, recs):
                item.update({k: r.get(k) for k in (f'{m}_answer', f'{m}_csat_score', f'{m}_csat_reasoning')})
            passed.append(item)
    save_json(passed, out_path)
    print(f'{len(passed)} items pass the filter -> {out_path}')
    return passed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('model', choices=FILTER_MODELS)
    r.add_argument('--input', type=Path, required=True, help='candidate items (JSON list)')
    r.add_argument('--workers', type=int, default=10)
    r.add_argument('--limit', type=int)
    sub.add_parser('select')
    args = ap.parse_args()
    if args.cmd == 'run':
        run(args.model, args.input, args.workers, args.limit)
    else:
        select()


if __name__ == '__main__':
    main()
