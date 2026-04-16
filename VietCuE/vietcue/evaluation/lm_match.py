"""App. G binary LM-match judge: GPT-5 answers ``true`` / ``false`` to "does
the model answer have the same meaning as the gold?" for every leaderboard
answer (19 models x 247 items).

Input : outputs/leaderboard/responses/{model}.json
Output: outputs/lm_match/per_model/{model}.json  (list of {id, category,
        question, gold, model_answer, lm_match})
Table : python -m vietcue.analysis.table9_lm_match

    python -m vietcue.evaluation.lm_match --model gpt-4o --out-dir outputs/_pilot
    python -m vietcue.evaluation.lm_match --model all --workers 20
"""
from __future__ import annotations

import argparse
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from vietcue import data, llm, paths
from vietcue.prompts import prompt_lm_match
from vietcue.utils import load_json, save_json


def judge_match(cfg: dict, question: str, gold: str, model_answer: str) -> bool | None:
    """True/False from GPT-5; ``None`` after 5 failed attempts (original policy)."""
    prompt = prompt_lm_match(question, gold, model_answer)
    for attempt in range(5):
        try:
            return llm.chat(cfg, prompt, system=None).strip().lower() == 'true'
        except Exception:  # noqa: BLE001
            time.sleep(2 ** attempt)
    return None


def run(model: str, workers: int = 20, out_dir: Path | None = None):
    cfg = llm.load_model('judges', 'gpt5_lm_match')
    items = data.test_items()
    answers = data.responses(model)
    out = (out_dir or paths.LM_MATCH / 'per_model') / f'{model}.json'
    results = {r['id']: r for r in load_json(out)} if out.exists() else {}
    todo = [i for i in items if results.get(i, {}).get('lm_match') is None]
    print(f'{model}: {len(items) - len(todo)}/{len(items)} done')
    lock = threading.Lock()

    def proc(qid):
        it, ans = items[qid], answers.get(qid, '').strip()
        rec = {'id': qid, 'category': it['category'], 'question': it['question'],
               'gold': it['gold_answer'], 'model_answer': ans}
        rec['lm_match'] = False if not ans else judge_match(cfg, it['question'], it['gold_answer'], ans)
        return rec

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for n, fut in enumerate(as_completed([ex.submit(proc, q) for q in todo]), 1):
            with lock:
                rec = fut.result()
                results[rec['id']] = rec
                if n % 50 == 0:
                    save_json(sorted(results.values(), key=lambda r: r['id']), out)
    save_json(sorted(results.values(), key=lambda r: r['id']), out)
    t = sum(1 for r in results.values() if r.get('lm_match') is True)
    print(f'  match rate {100 * t / len(results):.1f}% -> {out}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--model', default='all', help="leaderboard model key or 'all'")
    ap.add_argument('--workers', type=int, default=20)
    ap.add_argument('--out-dir', type=Path)
    args = ap.parse_args()
    models = data.leaderboard_models() if args.model == 'all' else [args.model]
    for m in models:
        run(m, args.workers, args.out_dir)


if __name__ == '__main__':
    main()
