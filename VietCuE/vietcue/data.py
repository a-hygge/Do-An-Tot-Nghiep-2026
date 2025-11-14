"""Loaders for the benchmark data and the released model outputs.

Item ids are stable across every file; join on ``id``.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from vietcue import llm, paths
from vietcue.utils import load_json

#: Culture sub-topics are stored in Vietnamese in the data files.
SUBTOPIC_EN = {
    'Xã hội': 'Society', 'Tôn giáo': 'Religion', 'Phong tục tập quán': 'Customs',
    'Giáo dục': 'Education', 'Nghệ thuật': 'Arts', 'Chính trị': 'Politics', 'Kinh tế': 'Economy',
}
#: Column order of Tables 7, 8 and 10.
TOPICS = ['Society', 'Religion', 'Customs', 'Education', 'Arts', 'Politics', 'Economy', 'History', 'Law']


def topic(item: dict) -> str:
    """The 9-way category of an item (Culture sub-topic, History or Law)."""
    cat = item['category'].capitalize()
    if cat == 'Culture':
        return SUBTOPIC_EN.get(item.get('subcategory'), '?')
    return cat


# -----------------------------------------------------------------------------
# benchmark data
# -----------------------------------------------------------------------------
def test_items() -> dict[int, dict]:
    """test-247 as ``{id: item}``; item has id, category, subcategory, question, gold_answer."""
    return {int(it['id']): it for it in load_json(paths.TEST_SET)['items']}


def test_items_run_order() -> list[dict]:
    """test-247 in the item order of the original working file (earlier 3-way
    domain law -> culture -> history, then id), with the gold under ``answer``.

    Batched local generation (fine-tuning evaluation, Qwen3-8B perplexity)
    groups items into fixed-size batches, so this order reproduces the
    original batch composition.
    """
    dom, order = domain_v1(), ['law', 'culture', 'history']
    items = sorted(test_items().values(), key=lambda it: (order.index(dom[int(it['id'])].lower()), int(it['id'])))
    return [{'id': int(it['id']), 'category': dom[int(it['id'])].lower(), 'question': it['question'],
             'answer': it['gold_answer']} for it in items]


def train_items() -> list[dict]:
    """Training corpus (5,081 items) incl. the three filter models' answers and self-scores."""
    return load_json(paths.TRAIN_SET)


def domain_v1() -> dict[int, str]:
    """Earlier 3-way domain label (Culture 180 / Law 36 / History 31) of test items.

    The released test set carries the re-categorised labels (Table 7). The
    analysis code behind §7.1 and App. I used this earlier label, so it is
    kept in ``outputs/features/question_features.csv`` to reproduce those
    numbers (docs/DISCREPANCIES.md).
    """
    with open(paths.FEATURES / 'question_features.csv', encoding='utf-8') as f:
        return {int(r['qid']): r['domain'] for r in csv.DictReader(f)}


# -----------------------------------------------------------------------------
# model registry helpers
# -----------------------------------------------------------------------------
def leaderboard_models() -> list[str]:
    return llm.list_models('leaderboard')


def display_name(key: str) -> str:
    return llm.load_model('leaderboard', key)['display']


def model_group(key: str) -> str:
    return llm.load_model('leaderboard', key)['group']


# -----------------------------------------------------------------------------
# outputs
# -----------------------------------------------------------------------------
def responses(model: str, path: Path | None = None) -> dict[int, str]:
    """``{id: answer}`` of one model on test-247."""
    path = path or paths.RESPONSES / f'{model}.json'
    return {int(r['id']): r.get('model_answer') or '' for r in load_json(path)['details']}


def scores(path: Path) -> dict[int, int]:
    """``{id: score}`` from a judged file, skipping unscored / errored records."""
    out = {}
    for r in load_json(path)['details']:
        if r.get('score') is None or r.get('error'):
            continue
        out[int(r['id'])] = int(r['score'])
    return out


def leaderboard_scores(model: str) -> dict[int, int]:
    return scores(paths.JUDGE_SCORES / f'{model}.json')


def leaderboard_frame(models: list[str] | None = None, with_domain_v1: bool = False) -> pd.DataFrame:
    """Long table: one row per (item, model) with question, gold, answer and score.

    Columns: qid, category, topic, question, reference, model (display name),
    model_key, model_answer, score, score_norm (= score / 5).
    """
    items = test_items()
    dv1 = domain_v1() if with_domain_v1 else {}
    rows = []
    for key in models or leaderboard_models():
        ans, sc = responses(key), leaderboard_scores(key)
        for qid, it in items.items():
            if qid not in sc:
                continue
            rows.append({
                'qid': qid, 'category': it['category'].capitalize(), 'topic': topic(it),
                'domain_v1': dv1.get(qid), 'question': it['question'], 'reference': it['gold_answer'],
                'model': display_name(key), 'model_key': key, 'model_answer': ans.get(qid, ''),
                'score': sc[qid], 'score_norm': sc[qid] / 5.0,
            })
    return pd.DataFrame(rows)
