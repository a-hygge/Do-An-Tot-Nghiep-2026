# Ported from the original llm_match_scripts/recategorize_v2.py (step 1 of the 9-category labelling, §3.3) for the VietCuE release.
# Only file locations were changed: inputs are read relative to the
# directory given by the VIETCUE_WORKDIR environment variable (default: the current
# directory). Inputs are pre-release working files (not released); the report is written to outputs/construction/category_relabel/.
"""Re-categorize train + test: split Culture into 8 sub-topics, drop Geography category.

Schema (10 categories):
  History, Law,
  Culture/{Văn hóa, Tôn giáo, Xã hội, Phong tục tập quán,
           Giáo dục, Nghệ thuật, Chính trị, Kinh tế-Khác}

Inputs:
  data_train.json
  version 02/LLM-as-judge/humancheck/kept_items_full.json
  all_data_full.json   (source for predicted_topic)

Outputs:
  data_train_v2.json
  version 02/LLM-as-judge/humancheck/kept_items_full_v2.json
  outputs/construction/category_relabel/recategorize_report_2026-05-24.json
"""
from __future__ import annotations
import io
import json
import os
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(os.environ.get('VIETCUE_WORKDIR', '.'))
TRAIN_IN  = ROOT / 'data_train.json'
TEST_IN   = ROOT / 'version 02' / 'LLM-as-judge' / 'humancheck' / 'kept_items_full.json'
FULL_IN   = ROOT / 'all_data_full.json'

TRAIN_OUT = ROOT / 'data_train_v2.json'
TEST_OUT  = ROOT / 'version 02' / 'LLM-as-judge' / 'humancheck' / 'kept_items_full_v2.json'
REPORT    = Path(__file__).resolve().parents[2] / 'outputs' / 'construction' / 'category_relabel' / 'recategorize_report_2026-05-24.json'

SUB_VALID = {'Văn hóa', 'Tôn giáo', 'Xã hội', 'Phong tục tập quán',
             'Giáo dục', 'Nghệ thuật', 'Chính trị', 'Kinh tế-Khác'}

# Map raw predicted_topic → final (category, subcategory)
def route(predicted_topic: str | None) -> tuple[str, str | None]:
    pt = (predicted_topic or '').strip()
    if pt == 'Lịch sử':                return ('History', None)
    if pt == 'Pháp luật':              return ('Law', None)
    if pt == 'Địa lý':                 return ('Culture', 'Xã hội')          # cultural geography → Society
    if pt in ('Kinh tế', 'Khác'):      return ('Culture', 'Kinh tế-Khác')
    if pt in SUB_VALID:                return ('Culture', pt)
    return ('Culture', None)  # unknown → flag for manual/GPT-5


def classify_with_gpt5(question: str, gold: str) -> str:
    """Call GPT-5 via Azure (litellm) to pick 1 of 8 culture sub-topics."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
    except Exception:
        pass
    try:
        from litellm import completion
    except ImportError:
        # Fallback heuristic
        return _heuristic_classify(question, gold)

    labels = ', '.join(sorted(SUB_VALID))
    prompt = (
        f"Phân loại câu hỏi sau vào ĐÚNG 1 trong {len(SUB_VALID)} nhãn:\n"
        f"[{labels}]\n\n"
        f"Câu hỏi: {question}\n"
        f"Đáp án: {gold}\n\n"
        f"Chỉ trả lời 1 nhãn duy nhất, không giải thích.")
    try:
        resp = completion(
            model='azure/gpt-5',
            messages=[
                {'role': 'system', 'content': 'Bạn là chuyên gia phân loại văn hóa Việt Nam.'},
                {'role': 'user',   'content': prompt},
            ],
            temperature=1, max_tokens=20,
            api_key=os.getenv('AZURE_OPENAI_API_KEY'),
            api_base=os.getenv('AZURE_OPENAI_ENDPOINT'),
            api_version=os.getenv('AZURE_OPENAI_API_VERSION'),
        )
        out = (resp.choices[0].message.content or '').strip()
        for lab in SUB_VALID:
            if lab in out:
                return lab
        return _heuristic_classify(question, gold)
    except Exception as e:
        print(f'  GPT-5 fail ({e}); using heuristic')
        return _heuristic_classify(question, gold)


def _heuristic_classify(q: str, gold: str) -> str:
    t = (q + ' ' + gold).lower()
    if any(w in t for w in ['lịch sử', 'sử ', 'cách mạng', 'di sản hán nôm', 'biên niên']):
        return 'Văn hóa'  # historical-cultural → Văn hóa (avoid moving to History at this stage)
    if any(w in t for w in ['chính trị', 'đảng', 'nguyên lý cải', 'cải cách']):
        return 'Chính trị'
    if any(w in t for w in ['xã hội', 'giá trị', 'ứng xử', 'quan hệ']):
        return 'Xã hội'
    if any(w in t for w in ['nhà truyền thống', 'phong tục', 'tập quán', 'lễ hội']):
        return 'Phong tục tập quán'
    if any(w in t for w in ['tôn giáo', 'phật', 'đạo']):
        return 'Tôn giáo'
    if any(w in t for w in ['nghệ thuật', 'hội họa', 'âm nhạc']):
        return 'Nghệ thuật'
    if any(w in t for w in ['giáo dục', 'trường', 'học']):
        return 'Giáo dục'
    return 'Văn hóa'


def main():
    print(f'Loading inputs...')
    train = json.loads(TRAIN_IN.read_text(encoding='utf-8'))
    test  = json.loads(TEST_IN.read_text(encoding='utf-8'))
    full  = json.loads(FULL_IN.read_text(encoding='utf-8'))
    print(f'  train={len(train)}  test={len(test)}  full={len(full)}')

    # Build question-text → predicted_topic lookup
    q2pt = {x['question'].strip(): x.get('predicted_topic', '') for x in full}
    print(f'  unique questions in full: {len(q2pt)}')

    report = {
        'train_old_counts': dict(Counter(x.get('category', '?') for x in train)),
        'test_old_counts':  dict(Counter(x.get('category', '?') for x in test)),
        'gpt5_classifications': [],
        'train_unmatched_count': 0,
        'test_unmatched_count': 0,
    }

    # ─── TRAIN ───
    print('\n=== Relabeling train ===')
    train_v2 = []
    train_unmatched = []
    for it in train:
        item = dict(it)  # copy
        old_cat = item.get('category', '?')
        if old_cat == 'geography':
            # 11 THPT geography → Culture/Kinh tế-Khác
            item['category'] = 'Culture'
            item['subcategory'] = 'Kinh tế-Khác'
        elif old_cat == 'culture':
            pt = q2pt.get(item['question'].strip())
            if pt is None:
                train_unmatched.append(item['id'])
                # leave as Culture / Văn hóa as safe default
                item['category'] = 'Culture'
                item['subcategory'] = 'Văn hóa'
            else:
                cat, sub = route(pt)
                item['category'] = cat
                item['subcategory'] = sub
        elif old_cat == 'history':
            item['category'] = 'History'
            item['subcategory'] = None
        elif old_cat == 'law':
            item['category'] = 'Law'
            item['subcategory'] = None
        else:
            item['category'] = old_cat
            item['subcategory'] = None
        train_v2.append(item)

    report['train_unmatched_count'] = len(train_unmatched)
    print(f'  unmatched culture in train: {len(train_unmatched)}')

    # ─── TEST ───
    print('\n=== Relabeling test ===')
    test_v2 = []
    test_unmatched = []
    for it in test:
        item = dict(it)
        old_cat = item.get('category', '?')
        if old_cat == 'culture':
            pt = q2pt.get(item['question'].strip())
            if pt is None:
                test_unmatched.append(item)
                # placeholder; will fill from GPT-5 below
                item['category'] = 'Culture'
                item['subcategory'] = '__PENDING__'
            else:
                cat, sub = route(pt)
                item['category'] = cat
                item['subcategory'] = sub
        elif old_cat == 'history':
            item['category'] = 'History'
            item['subcategory'] = None
        elif old_cat == 'law':
            item['category'] = 'Law'
            item['subcategory'] = None
        else:
            item['category'] = old_cat
            item['subcategory'] = None
        test_v2.append(item)

    print(f'  unmatched culture in test: {len(test_unmatched)}')
    report['test_unmatched_count'] = len(test_unmatched)

    # ─── GPT-5 classify 4 unmatched test items ───
    if test_unmatched:
        print('\n=== GPT-5 classify unmatched test items ===')
        unmatched_lookup = {u['id']: u for u in test_unmatched}
        for u in test_unmatched:
            label = classify_with_gpt5(u['question'], u.get('answer', ''))
            print(f'  id={u["id"]}: → {label}')
            report['gpt5_classifications'].append({
                'id': u['id'],
                'question': u['question'][:200],
                'label': label,
            })
            unmatched_lookup[u['id']]['_assigned_label'] = label

        # Apply back to test_v2
        for item in test_v2:
            if item.get('subcategory') == '__PENDING__':
                label = unmatched_lookup[item['id']]['_assigned_label']
                cat, sub = route(label)
                item['category'] = cat
                item['subcategory'] = sub

    # ─── Validation ───
    print('\n=== Validation ===')
    assert len(train_v2) == len(train), f'train size mismatch'
    assert len(test_v2)  == len(test),  f'test size mismatch'

    train_cat = Counter((x['category'], x.get('subcategory')) for x in train_v2)
    test_cat  = Counter((x['category'], x.get('subcategory')) for x in test_v2)
    report['train_new_counts'] = {f'{c}/{s}' if s else c: v for (c, s), v in train_cat.items()}
    report['test_new_counts']  = {f'{c}/{s}' if s else c: v for (c, s), v in test_cat.items()}

    print('\n=== TRAIN new counts ===')
    for (c, s), v in sorted(train_cat.items(), key=lambda kv: -kv[1]):
        print(f'  {c+"/"+s if s else c:<40}  {v:5d}')
    print(f'  TOTAL: {sum(train_cat.values())}')

    print('\n=== TEST new counts ===')
    for (c, s), v in sorted(test_cat.items(), key=lambda kv: -kv[1]):
        print(f'  {c+"/"+s if s else c:<40}  {v:5d}')
    print(f'  TOTAL: {sum(test_cat.values())}')

    # ─── Write outputs ───
    print(f'\nWriting outputs...')
    TRAIN_OUT.write_text(json.dumps(train_v2, ensure_ascii=False, indent=2), encoding='utf-8')
    TEST_OUT.write_text(json.dumps(test_v2,  ensure_ascii=False, indent=2), encoding='utf-8')
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'  ✓ {TRAIN_OUT}')
    print(f'  ✓ {TEST_OUT}')
    print(f'  ✓ {REPORT}')


if __name__ == '__main__':
    main()
