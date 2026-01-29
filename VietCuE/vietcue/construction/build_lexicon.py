# Ported from tonghop/model1/analysis/build_gold_terms.py (App. O lexicon).
# Only the input loader and output path changed. Its input, the earlier
# 358-item pool (VIETCUE_WORKDIR), is not released; the resulting lexicon is
# data/cultural_lexicon_166.json (byte-identical to the original output).
"""Build gold_cultural_terms.json from manual seed + NER-augmented terms.

Strategy:
1. Hand-curated seed list per domain (~150 terms, from paper_thickening_plan.md).
2. Augment by extracting named entities from 358 reference answers via underthesea.
   Keep entities that appear >=2 times across references.
3. Normalize lowercase, dedupe, write JSON.
"""

from __future__ import annotations
import json
import collections
from pathlib import Path

import os

import pandas as pd

# Earlier 358-item question pool the lexicon was built from (not released):
# History / Law / Culture files with an "answer" field per item.
DOMAIN_FILES = {"History": "lich_su.json", "Law": "phap_luat.json", "Culture": "van_hoa.json"}
POOL_DIR = Path(os.environ.get("VIETCUE_WORKDIR", "."))


def load_questions_df() -> pd.DataFrame:
    """domain + reference (gold answer) for every item of the earlier pool."""
    rows = []
    for domain, fname in DOMAIN_FILES.items():
        for item in json.loads((POOL_DIR / fname).read_text(encoding="utf-8-sig")):
            rows.append({"domain": domain, "reference": item["answer"]})
    return pd.DataFrame(rows)

OUT_PATH = Path(__file__).resolve().parents[2] / "outputs" / "construction" / "gold_cultural_terms.json"

SEED = {
    "History": [
        "lý thái tổ", "trần hưng đạo", "hồ chí minh", "võ nguyên giáp",
        "nhà lý", "nhà trần", "nhà lê", "nhà nguyễn", "nhà hồ", "nhà mạc",
        "triều lý", "triều trần", "triều lê", "triều nguyễn",
        "hồng đức", "bộ luật hồng đức", "đại việt sử ký", "bình ngô đại cáo",
        "cách mạng tháng tám", "điện biên phủ", "hai bà trưng", "bà triệu",
        "trận bạch đằng", "ngô quyền", "lê lợi", "nguyễn huệ", "quang trung",
        "đinh tiên hoàng", "lý công uẩn", "lý thường kiệt", "trần quốc tuấn",
        "thăng long", "đại la", "phong kiến", "đảng cộng sản",
        "chiến tranh việt nam", "chiến tranh đông dương", "kháng chiến",
        "tây sơn", "trịnh nguyễn phân tranh", "văn lang", "âu lạc",
        "an dương vương", "hùng vương",
    ],
    "Law": [
        "hiến pháp 1946", "hiến pháp 1959", "hiến pháp 1980",
        "hiến pháp 1992", "hiến pháp 2013",
        "bộ luật dân sự", "bộ luật hình sự", "bộ luật lao động",
        "luật hôn nhân và gia đình", "luật đất đai", "luật lao động",
        "luật doanh nghiệp", "luật giáo dục", "luật bảo hiểm",
        "điều 14", "điều 20", "điều 25", "điều 60",
        "quốc hội", "chính phủ", "tòa án nhân dân", "viện kiểm sát nhân dân",
        "ủy ban nhân dân", "hội đồng nhân dân",
    ],
    "Culture": [
        "áo dài", "áo bà ba", "nón lá", "khăn đóng",
        "đàn bầu", "đàn tranh", "đàn tỳ bà", "đàn nhị", "đàn nguyệt",
        "ca trù", "quan họ", "chèo", "tuồng", "cải lương", "chầu văn",
        "nhã nhạc cung đình", "hát xoan", "đờn ca tài tử", "ví giặm", "bài chòi",
        "văn miếu", "quốc tử giám", "hoàng thành thăng long", "chùa một cột",
        "lăng bác", "tết nguyên đán", "tết trung thu", "lễ hội gióng",
        "giỗ tổ hùng vương", "đền hùng",
        "54 dân tộc", "người kinh", "người thái", "người mường", "người tày",
        "người hmông", "người nùng", "người dao",
        "phở", "bánh chưng", "bánh tét", "bánh giầy", "nem rán", "bún chả",
        "chả cá lã vọng", "bún bò huế", "cao lầu", "mì quảng",
        "nho giáo", "phật giáo", "đạo mẫu", "tín ngưỡng thờ cúng tổ tiên",
        "văn hoá tinh thần", "văn hoá tổ chức", "văn hoá vật chất",
        "trần ngọc thêm", "phan ngọc",
    ],
}


def augment_via_ner(qdf, min_count: int = 2):
    """Extract entities from reference answers; return Counter."""
    try:
        from underthesea import ner
    except ImportError:
        print("WARN: underthesea not available; skipping NER augmentation")
        return collections.Counter()

    counter = collections.Counter()
    for ref in qdf.reference:
        try:
            ents = ner(ref)
        except Exception:
            continue
        # underthesea ner returns list of (word, pos, chunk, ner_tag)
        current = []
        for tok in ents:
            if len(tok) >= 4:
                word, _pos, _chunk, tag = tok[0], tok[1], tok[2], tok[3]
            else:
                continue
            if tag == "O":
                if current:
                    counter[" ".join(current).lower()] += 1
                    current = []
            elif tag.startswith("B-"):
                if current:
                    counter[" ".join(current).lower()] += 1
                current = [word]
            elif tag.startswith("I-"):
                current.append(word)
        if current:
            counter[" ".join(current).lower()] += 1
    return counter


def main():
    qdf = load_questions_df()
    print(f"Loaded {len(qdf)} questions for NER augmentation")

    augmented = augment_via_ner(qdf, min_count=2)
    print(f"NER candidates total: {len(augmented)}")
    print(f"  with count>=2: {sum(1 for c in augmented.values() if c >= 2)}")

    # Build per-domain final list: seed (lowercased) + NER terms >=2 occurrences
    # NER augmentation rules to avoid noise:
    #   - keep only multi-word entities (must contain space) — single-syllable
    #     Vietnamese tokens like "việt", "pháp" cause false positives via substring
    #   - skip purely-numeric tokens
    final = {}
    for domain, seeds in SEED.items():
        terms = {t.lower() for t in seeds}
        domain_refs = " ".join(qdf[qdf.domain == domain].reference).lower()
        for term, count in augmented.items():
            if count < 2:
                continue
            if " " not in term:
                continue   # only multi-word entities
            if term.replace(" ", "").isdigit():
                continue
            if term not in domain_refs:
                continue
            terms.add(term)
        final[domain] = sorted(terms)

    OUT_PATH.write_text(json.dumps(final, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    print(f"\nWrote {OUT_PATH}")
    for d, ts in final.items():
        print(f"  {d}: {len(ts)} terms; sample: {ts[:5]}")


if __name__ == "__main__":
    main()
