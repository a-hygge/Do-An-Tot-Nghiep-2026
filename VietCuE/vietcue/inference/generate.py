"""Generate model answers for a benchmark split (one model per call).

This single runner replaces the four original runners (LiteLLM/NIM runner,
proxy harness generation phase, cue-rewrite runner, open-weight cue-rewrite
runner). The request for each model comes from ``configs/models.yaml``:
transport, model id, max_tokens, temperature (only if the original run set
one) and prompt style (``answer`` or ``harness``, see ``vietcue/prompts.py``).

Examples
--------
    python -m vietcue.inference.generate --list leaderboard
    python -m vietcue.inference.generate leaderboard gpt-4o --limit 5 --out-dir outputs/_pilot
    python -m vietcue.inference.generate leaderboard --all --workers 3
    python -m vietcue.inference.generate cue_rewrite qwen3.5-397b --version v2_vn_explicit

Runs are resumable: items already answered in the output file are skipped, so
pointing at a released file does nothing. Use ``--out-dir`` for fresh runs.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from vietcue import llm, paths
from vietcue.prompts import ANSWER_SYSTEM_PROMPT, HARNESS_SYSTEM_PROMPT, build_harness_question
from vietcue.utils import load_json, run_resumable


def build_request(cfg: dict, question: str, context: str | None = None) -> tuple[str, str]:
    """(user message, system prompt) for a model entry's prompt style."""
    if cfg['prompt'] == 'harness':
        return build_harness_question(question, context), HARNESS_SYSTEM_PROMPT
    return question, ANSWER_SYSTEM_PROMPT


def answer(cfg: dict, question: str, context: str | None = None) -> str:
    user, system = build_request(cfg, question, context)
    return llm.chat(cfg, user, system=system)


def load_split(section: str, version: str | None) -> tuple[list[dict], Path]:
    """Items as dicts with id, category, question, gold_answer."""
    if section == 'cue_rewrite':
        src = paths.CUE_REWRITE_DIR / f'{version}.json'
        items = [{'id': int(it['id']), 'category': it['category'], 'question': it['question'],
                  'gold_answer': it.get('answer', '')} for it in load_json(src)]
    else:  # leaderboard
        src = paths.TEST_SET
        items = [{'id': int(it['id']), 'category': it['category'], 'question': it['question'],
                  'gold_answer': it['gold_answer']} for it in load_json(src)['items']]
    return items, src


def output_path(section: str, model: str, version: str | None, out_dir: Path | None) -> Path:
    if section == 'cue_rewrite':
        base = out_dir or paths.CUE_REWRITE_OUT / 'responses'
        return base / version / f'{model}.json'
    return (out_dir or paths.RESPONSES) / f'{model}.json'


def run(section: str, model: str, version: str | None = None, workers: int = 3,
        limit: int | None = None, out_dir: Path | None = None) -> Path:
    cfg = llm.load_model(section, model)
    items, src = load_split(section, version)
    items = items[:limit] if limit else items
    out = output_path(section, model, version, out_dir)

    def process(it):
        text, err = llm.with_retries(lambda: answer(cfg, it['question']))
        return {**it, 'model_answer': text or '', 'error': err}

    meta = {'model': model, 'model_id': cfg['model_id'], 'provider': cfg['provider'],
            'prompt': cfg['prompt'], 'version': version, 'data_file': src.relative_to(paths.ROOT).as_posix(),
            **{k: cfg[k] for k in ('max_tokens', 'temperature') if k in cfg}}
    run_resumable(items, key=lambda r: r['id'], process=process, out_path=out, metadata=meta,
                  workers=workers, is_done=lambda r: bool(r.get('model_answer') or r.get('answer'))
                  and not r.get('error'))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('section', nargs='?', choices=['leaderboard', 'cue_rewrite'])
    ap.add_argument('model', nargs='?', help='model key from configs/models.yaml')
    ap.add_argument('--all', action='store_true', help='every model of the section (sequentially)')
    ap.add_argument('--version', choices=paths.CUE_VERSIONS + ['all'], default='all',
                    help='cue_rewrite variant (default: all three)')
    ap.add_argument('--list', metavar='SECTION', help='list model keys of a section and exit')
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--limit', type=int, help='first N items only (pilot)')
    ap.add_argument('--out-dir', type=Path, help='write here instead of outputs/')
    args = ap.parse_args()

    if args.list:
        for key in llm.list_models(args.list):
            cfg = llm.load_model(args.list, key)
            print(f"{key:24s} {cfg['provider']:11s} {cfg['model_id']}")
        return
    if not args.section or not (args.model or args.all):
        ap.error('give SECTION and MODEL (or --all)')

    models = llm.list_models(args.section) if args.all else [args.model]
    versions = [None] if args.section == 'leaderboard' else (
        paths.CUE_VERSIONS if args.version == 'all' else [args.version])
    for m in models:
        for v in versions:
            try:
                run(args.section, m, v, args.workers, args.limit, args.out_dir)
            except Exception as e:  # one failing model must not stop a batch run
                print(f'[{m} {v or ""}] FAILED: {type(e).__name__}: {e}')


if __name__ == '__main__':
    main()
