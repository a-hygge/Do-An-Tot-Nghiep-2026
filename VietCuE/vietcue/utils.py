"""Small shared helpers: JSON I/O and the resumable parallel loop used by every
generation and judging script."""
from __future__ import annotations

import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Callable, Hashable, Iterable

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')


def load_json(path: Path | str):
    """Read JSON; ``utf-8-sig`` accepts the BOM that several released files carry."""
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def save_json(obj, path: Path | str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def write_table(df, name: str, title: str = '', float_format: str = '%.3f') -> None:
    """Print a pandas table and save it as results/tables/{name}.csv and .md."""
    from vietcue import paths
    paths.TABLES.mkdir(parents=True, exist_ok=True)
    df.to_csv(paths.TABLES / f'{name}.csv', float_format=float_format)
    try:
        md = df.to_markdown(floatfmt=float_format.lstrip('%'))
    except ImportError:  # `tabulate` not installed
        md = '```\n' + df.to_string() + '\n```'
    (paths.TABLES / f'{name}.md').write_text((f'# {title}\n\n' if title else '') + md + '\n', encoding='utf-8')
    print(f'\n{title or name}\n{df.to_string(float_format=lambda x: float_format % x)}')
    print(f'-> results/tables/{name}.csv|.md')


def details(path: Path | str) -> list[dict]:
    """``details`` list of a ``{"metadata": ..., "details": [...]}`` file."""
    return load_json(path)['details']


def run_resumable(items: Iterable[dict], key: Callable[[dict], Hashable],
                  process: Callable[[dict], dict], out_path: Path, metadata: dict,
                  workers: int = 3, is_done: Callable[[dict], bool] | None = None,
                  save_every: int = 20) -> list[dict]:
    """Apply ``process`` to every item not yet done in ``out_path`` and save.

    The output file is ``{"metadata": {...}, "details": [records]}``; records
    are kept sorted by ``key``. Re-running the same command resumes: records
    for which ``is_done(record)`` is true are kept and their items skipped
    (default: no ``error`` field set). Progress is saved every ``save_every``
    records so an interrupted run loses little work.
    """
    is_done = is_done or (lambda r: not r.get('error'))
    items = list(items)
    done = {}
    if out_path.exists():
        done = {key(r): r for r in load_json(out_path).get('details', []) if is_done(r)}
    todo = [it for it in items if key(it) not in done]
    print(f'{out_path.name}: {len(items) - len(todo)}/{len(items)} done, {len(todo)} to run')

    results = list(done.values())
    lock = threading.Lock()
    start = time.time()

    def save():
        meta = {**metadata, 'total': len(items), 'evaluated': len(results),
                'errors': sum(1 for r in results if r.get('error')),
                'last_update': datetime.now().isoformat()}
        save_json({'metadata': meta, 'details': sorted(results, key=key)}, out_path)

    if todo:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = [ex.submit(process, it) for it in todo]
            for n, fut in enumerate(as_completed(futures), 1):
                with lock:
                    results.append(fut.result())
                    if n % save_every == 0 or n == len(todo):
                        rate = n / max(time.time() - start, 1e-9)
                        eta = (len(todo) - n) / rate / 60 if rate else 0
                        print(f'  [{n}/{len(todo)}] {rate:.2f}/s eta={eta:.1f}min', flush=True)
                        save()
    save()
    return results
