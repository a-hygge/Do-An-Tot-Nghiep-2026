"""§3.3 near-duplicate audit of the 5,328 released items.

    python -m vietcue.construction.dedup_audit groups          # batches of <=100 questions per topic group
    python -m vietcue.construction.dedup_audit check --limit 3 # GPT-5 proposes duplicate pairs per batch
    python -m vietcue.construction.dedup_audit review          # results.json + REVIEW_ME.md for manual check

Outputs go to outputs/construction/dedup_audit/. The proposed pairs (172) were
then verified by hand (139 confirmed); the confirmed groups are released as
data/duplicate_groups.json, which was assembled manually from REVIEW_ME.md
(no script exists for that step).
"""
from __future__ import annotations

import argparse
import re
import json
import time
from collections import defaultdict

from vietcue import data, llm, paths
from vietcue.utils import load_json, save_json

OUT = paths.CONSTRUCTION_OUT / 'dedup_audit'
BATCH_SIZE = 100

SYSTEM_PROMPT = (
    "Bạn là trợ lý kiểm tra chất lượng dữ liệu cho bộ benchmark văn hoá/lịch sử/"
    "pháp luật Việt Nam. Nhiệm vụ: tìm các cặp câu hỏi bị TRÙNG LẶP trong danh "
    "sách được cung cấp."
)


def build_prompt(items):
    listing = '\n'.join(f'[{it["id"]}] {it["question"]}' for it in items)
    return f"""Dưới đây là danh sách câu hỏi (định dạng [id] câu hỏi), cùng một nhóm chủ đề.

Hãy tìm các CẶP câu hỏi bị trùng lặp:
- Trùng NGỮ NGHĨA: diễn đạt khác nhau nhưng hỏi cùng một thứ, đáp án sẽ giống hệt nhau.
- Trùng CÂU TỪ: gần như giống hệt nhau về cách viết.

KHÔNG tính là trùng nếu chỉ cùng chủ đề chung chung nhưng hỏi khía cạnh khác nhau
(ví dụ 2 câu cùng hỏi về "Tết" nhưng một câu hỏi về ý nghĩa, một câu hỏi về phong tục
cụ thể — đây KHÔNG phải trùng).

Danh sách:
{listing}

Trả về ĐÚNG định dạng JSON, không kèm giải thích ngoài JSON:
{{"duplicate_pairs": [{{"id1": <id>, "id2": <id>, "reason": "<lý do ngắn gọn>"}}]}}

Nếu không có cặp nào trùng, trả về: {{"duplicate_pairs": []}}
"""


def build_groups():
    """Group by training sub-topic (Culture) or category; Law/History merge train+test."""
    groups = {}
    for it in data.train_items():
        sub = it.get('subcategory')
        g = f'train_culture__{sub}' if it['category'] == 'Culture' and sub else f'train_{it["category"].lower()}'
        groups.setdefault(g, []).append({'id': it['id'], 'question': it['question'], 'source': 'train'})
    dom = data.domain_v1()   # the audit ran on the earlier 3-way test labels
    for qid, it in data.test_items().items():
        cat = dom[qid].lower()
        g = 'test_culture_uncategorized' if cat == 'culture' else f'test_{cat}'
        groups.setdefault(g, []).append({'id': qid, 'question': it['question'], 'source': 'test'})
    merged = {}
    for g, items in groups.items():
        base = g.replace('train_', '').replace('test_', '')
        (merged.setdefault(base, []) if base in ('law', 'history') else merged.setdefault(g, [])).extend(items)
    batches = []
    for g, items in sorted(merged.items(), key=lambda kv: -len(kv[1])):
        n_b = (len(items) + BATCH_SIZE - 1) // BATCH_SIZE
        for i in range(0, len(items), BATCH_SIZE):
            batches.append({'group': g, 'batch_idx': i // BATCH_SIZE, 'n_batches_in_group': n_b,
                            'items': items[i:i + BATCH_SIZE]})
    save_json(batches, OUT / 'groups.json')
    print(f'{len(merged)} groups, {len(batches)} batches -> {OUT / "groups.json"}')


def _parse(text: str):
    text = text.strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*\n?', '', text)
        text = re.sub(r'\n?```\s*$', '', text)
    m = re.search(r'\{.*\}', text, re.DOTALL)
    return json.loads(m.group(0) if m else text)


def check(limit: int | None = None):
    cfg = llm.load_model('judges', 'gpt5_dedup')
    batches = load_json(OUT / 'groups.json')
    batches = batches[:limit] if limit else batches
    out = OUT / 'batch_results.json'
    done = {r['key']: r for r in load_json(out)['results'] if not r.get('error')} if out.exists() else {}
    results = list(done.values())
    for b in batches:
        key = f"{b['group']}__batch{b['batch_idx']}"
        if key in done:
            continue
        ids = {it['id'] for it in b['items']}
        rec = {'key': key, 'group': b['group'], 'batch_idx': b['batch_idx'], 'n_items': len(b['items']),
               'duplicate_pairs': [], 'error': None}
        for retry in range(4):   # 4 attempts, 3/6/9 s back-off (original policy)
            try:
                pairs = _parse(llm.chat(cfg, build_prompt(b['items']), system=SYSTEM_PROMPT)).get('duplicate_pairs', [])
                rec['duplicate_pairs'] = [p for p in pairs if p.get('id1') in ids and p.get('id2') in ids]
                rec['error'] = None
                break
            except Exception as e:  # noqa: BLE001
                rec['error'] = str(e)[:300]
                time.sleep(3 * (retry + 1))
        results.append(rec)
        print(f"  {key}: {len(rec['duplicate_pairs'])} pairs")
        save_json({'metadata': {'total_batches': len(batches), 'evaluated': len(results)}, 'results': results}, out)


def review():
    groups = load_json(OUT / 'groups.json')
    results = load_json(OUT / 'batch_results.json')
    item = {it['id']: it for g in groups for it in g['items']}
    pairs, by_group = [], defaultdict(int)
    for r in results['results']:
        for p in r['duplicate_pairs']:
            a, b = item.get(p['id1']), item.get(p['id2'])
            if not a or not b:
                continue
            pairs.append({'group': r['group'], 'id1': p['id1'], 'question1': a['question'], 'source1': a['source'],
                          'id2': p['id2'], 'question2': b['question'], 'source2': b['source'], 'reason': p['reason']})
            by_group[r['group']] += 1
    cross = [p for p in pairs if p['source1'] != p['source2']]
    save_json({'n_total_items': sum(len(g['items']) for g in groups), 'n_flagged_pairs': len(pairs),
               'n_cross_train_test_pairs': len(cross), 'by_group': dict(by_group), 'pairs': pairs},
              OUT / 'results.json')
    lines = [f'# Duplicate check — {len(pairs)} cặp cần rà tay\n',
             'Đánh dấu cột "Xác nhận" (Đúng trùng / Không trùng) sau khi review.\n']
    for p in sorted(pairs, key=lambda x: (x['group'], x['id1'])):
        lines += [f'## [{p["id1"]}] vs [{p["id2"]}] — {p["group"]}',
                  f'- **[{p["id1"]}]** ({p["source1"]}): {p["question1"]}',
                  f'- **[{p["id2"]}]** ({p["source2"]}): {p["question2"]}',
                  f'- Lý do LLM đưa ra: {p["reason"]}', '- Xác nhận: ______________________\n']
    (OUT / 'REVIEW_ME.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'{len(pairs)} flagged pairs ({len(cross)} train-test) -> {OUT}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('groups')
    c = sub.add_parser('check')
    c.add_argument('--limit', type=int)
    sub.add_parser('review')
    args = ap.parse_args()
    {'groups': build_groups, 'review': review}.get(args.cmd, lambda: check(args.limit))()


if __name__ == '__main__':
    main()
