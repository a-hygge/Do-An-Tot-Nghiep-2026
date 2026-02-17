# Ported from the original llm_match_scripts/redistribute_vanhoa.py (step 2 of the 9-category labelling, §3.3) for the VietCuE release.
# Only file locations were changed: inputs are read relative to the
# directory given by the VIETCUE_WORKDIR environment variable (default: the current
# directory). Inputs are pre-release working files (not released); the report is written to outputs/construction/category_relabel/.
"""Redistribute Culture/Văn hóa items into 7 specific sub-topics + rename Kinh tế-Khác → Kinh tế.

Schema final (9 categories):
  History, Law, Culture/{Tôn giáo, Phong tục tập quán, Xã hội,
                         Giáo dục, Nghệ thuật, Chính trị, Kinh tế}

Inputs:  data_train_v2.json, kept_items_full_v2.json
Outputs: data_train_v3.json, kept_items_full_v3.json,
         outputs/construction/category_relabel/redistribute_vanhoa_report_2026-05-24.json
"""
from __future__ import annotations
import io
import json
import os
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[2] / '.env')
except Exception:
    pass

ROOT = Path(os.environ.get('VIETCUE_WORKDIR', '.'))
TRAIN_IN  = ROOT / 'data_train_v2.json'
TEST_IN   = ROOT / 'version 02' / 'LLM-as-judge' / 'humancheck' / 'kept_items_full_v2.json'
TRAIN_OUT = ROOT / 'data_train_v3.json'
TEST_OUT  = ROOT / 'version 02' / 'LLM-as-judge' / 'humancheck' / 'kept_items_full_v3.json'
REPORT    = Path(__file__).resolve().parents[2] / 'outputs' / 'construction' / 'category_relabel' / 'redistribute_vanhoa_report_2026-05-24.json'

LABELS = ['Tôn giáo', 'Phong tục tập quán', 'Xã hội',
          'Giáo dục', 'Nghệ thuật', 'Chính trị', 'Kinh tế']
LABEL_SET = set(LABELS)

WORKERS = 5
PROMPT_TMPL = (
    "Phân loại câu hỏi văn hóa Việt Nam sau vào ĐÚNG 1 trong 7 nhãn:\n"
    "[{labels}]\n\n"
    "Câu hỏi: {q}\n"
    "Đáp án: {a}\n\n"
    "Quy tắc:\n"
    "- Tôn giáo: Phật giáo, Đạo giáo, Nho giáo, thờ cúng, tín ngưỡng\n"
    "- Phong tục tập quán: lễ hội, cưới hỏi, ma chay, ăn uống, trang phục, kiến trúc nhà\n"
    "- Xã hội: cộng đồng, gia đình, quan hệ con người, giá trị, môi trường\n"
    "- Giáo dục: trường, sách vở, thi cử, học tập\n"
    "- Nghệ thuật: âm nhạc, hội họa, văn học, kiến trúc nghệ thuật\n"
    "- Chính trị: lãnh đạo, đảng phái, nhà nước, cách mạng\n"
    "- Kinh tế: sản xuất, thương mại, nghề nghiệp, tài chính, nông nghiệp\n\n"
    "CHỈ trả lời 1 nhãn duy nhất, không giải thích."
)
SYS_PROMPT = 'Bạn là chuyên gia phân loại văn hóa Việt Nam.'


def call_gpt5(q: str, a: str, max_retry=3) -> str:
    from litellm import completion
    prompt = PROMPT_TMPL.format(labels=', '.join(LABELS), q=q[:600], a=a[:600] if a else '')
    for retry in range(max_retry):
        try:
            r = completion(
                model='azure/gpt-5',
                messages=[
                    {'role': 'system', 'content': SYS_PROMPT},
                    {'role': 'user',   'content': prompt},
                ],
                temperature=1, max_tokens=30,
                api_key=os.getenv('AZURE_OPENAI_API_KEY'),
                api_base=os.getenv('AZURE_OPENAI_ENDPOINT'),
                api_version=os.getenv('AZURE_OPENAI_API_VERSION'),
            )
            out = (r.choices[0].message.content or '').strip()
            for lab in LABELS:
                if lab in out:
                    return lab
            # if no exact match, fallback to first non-empty token-style match
            return 'Xã hội'  # fallback (broad default)
        except Exception as e:
            msg = str(e)
            if '429' in msg or 'rate' in msg.lower():
                time.sleep((retry + 1) * 5)
            else:
                time.sleep(2)
            if retry == max_retry - 1:
                return 'Xã hội'  # fallback
    return 'Xã hội'


def relabel_items(items_train, items_test):
    """Classify all Văn hóa items in parallel, return id → new_label dict."""
    target = []  # (kind, idx, id, q, a)
    for i, it in enumerate(items_train):
        if it.get('category') == 'Culture' and it.get('subcategory') == 'Văn hóa':
            target.append(('train', i, it['id'], it['question'], it.get('answer', '')))
    for i, it in enumerate(items_test):
        if it.get('category') == 'Culture' and it.get('subcategory') == 'Văn hóa':
            target.append(('test', i, it['id'], it['question'], it.get('answer', '')))
    print(f'Total Văn hóa items to classify: {len(target)}')

    results = {}  # (kind, id) → label
    lock = threading.Lock()
    done = 0
    start = time.time()

    def proc(t):
        kind, idx, qid, q, a = t
        lab = call_gpt5(q, a)
        return (kind, idx, qid, lab)

    batch_size = WORKERS * 10
    for bs in range(0, len(target), batch_size):
        batch = target[bs: bs + batch_size]
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futures = [ex.submit(proc, t) for t in batch]
            for fut in as_completed(futures):
                kind, idx, qid, lab = fut.result()
                with lock:
                    results[(kind, qid)] = lab
                    done += 1
                    if done % 50 == 0:
                        elap = time.time() - start
                        rate = done / elap
                        eta = (len(target) - done) / rate / 60
                        print(f'  [{done}/{len(target)}] rate={rate:.2f}/s eta={eta:.1f}min', flush=True)
    return results


def main():
    print('Loading v2 inputs...')
    train = json.loads(TRAIN_IN.read_text(encoding='utf-8'))
    test  = json.loads(TEST_IN.read_text(encoding='utf-8'))
    print(f'  train={len(train)}  test={len(test)}')

    # ─── Classify Văn hóa items via GPT-5 ───
    print('\n=== Classify Văn hóa items with GPT-5 ===')
    classifications = relabel_items(train, test)

    # ─── Apply changes ───
    print('\n=== Apply changes ===')
    train_v3 = []
    for it in train:
        item = dict(it)
        sub = item.get('subcategory')
        if item.get('category') == 'Culture':
            if sub == 'Văn hóa':
                lab = classifications.get(('train', item['id']), 'Xã hội')
                item['subcategory'] = lab
            elif sub == 'Kinh tế-Khác':
                item['subcategory'] = 'Kinh tế'
        train_v3.append(item)

    test_v3 = []
    for it in test:
        item = dict(it)
        sub = item.get('subcategory')
        if item.get('category') == 'Culture':
            if sub == 'Văn hóa':
                lab = classifications.get(('test', item['id']), 'Xã hội')
                item['subcategory'] = lab
            elif sub == 'Kinh tế-Khác':
                item['subcategory'] = 'Kinh tế'
        test_v3.append(item)

    # ─── Validate + report ───
    from collections import Counter
    print('\n=== TRAIN final counts ===')
    train_cat = Counter((x['category'], x.get('subcategory')) for x in train_v3)
    for (c, s), v in sorted(train_cat.items(), key=lambda kv: -kv[1]):
        print(f'  {c+"/"+s if s else c:<40}  {v:5d}')
    print(f'  TOTAL: {sum(train_cat.values())}')

    print('\n=== TEST final counts ===')
    test_cat = Counter((x['category'], x.get('subcategory')) for x in test_v3)
    for (c, s), v in sorted(test_cat.items(), key=lambda kv: -kv[1]):
        print(f'  {c+"/"+s if s else c:<40}  {v:5d}')
    print(f'  TOTAL: {sum(test_cat.values())}')

    # ─── Write outputs ───
    TRAIN_OUT.write_text(json.dumps(train_v3, ensure_ascii=False, indent=2), encoding='utf-8')
    TEST_OUT.write_text(json.dumps(test_v3, ensure_ascii=False, indent=2), encoding='utf-8')
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        'n_classified': len(classifications),
        'train_new_counts': {f'{c}/{s}' if s else c: v for (c, s), v in train_cat.items()},
        'test_new_counts':  {f'{c}/{s}' if s else c: v for (c, s), v in test_cat.items()},
        'classifications_sample': [
            {'kind': k[0], 'id': k[1], 'label': v}
            for k, v in list(classifications.items())[:50]
        ],
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'\n✓ {TRAIN_OUT}')
    print(f'✓ {TEST_OUT}')
    print(f'✓ {REPORT}')


if __name__ == '__main__':
    main()
