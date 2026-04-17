import json
from pathlib import Path

from app.dataset import QA, dedupe, load_qa, qa_from_payload, qa_to_payload

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def qa(id_: int, split: str = "train") -> QA:
    return QA(id=id_, question=f"q{id_}", answer=f"a{id_}", category="Culture", subcategory=None, split=split)


def test_dedupe_keeps_first_id_in_train_group():
    items = [qa(1), qa(2), qa(3)]
    result = dedupe(items, [[2, 1]])
    assert [x.id for x in result] == [2, 3]


def test_dedupe_prefers_test_item():
    items = [qa(10), qa(11, split="test")]
    result = dedupe(items, [[10, 11]])
    assert [x.id for x in result] == [11]


def test_dedupe_ignores_groups_with_unknown_ids():
    items = [qa(1), qa(2)]
    assert dedupe(items, [[1, 999]]) == items


def test_load_qa_normalizes_fields(tmp_path):
    (tmp_path / "VietCuE_train_5081.json").write_text(json.dumps([
        {"id": 1, "question": " Q1 ", "answer": " A1 ", "category": "Culture", "subcategory": "Xã hội"},
        {"id": 2, "question": "Q2", "answer": "A2", "category": "Law", "subcategory": None},
    ]), encoding="utf-8")
    (tmp_path / "VietCuE_test_247.json").write_text(json.dumps({"items": [
        {"id": 3, "question": "Q3", "gold_answer": "A3", "category": "History", "subcategory": "None"},
    ]}), encoding="utf-8")
    (tmp_path / "duplicate_groups.json").write_text(json.dumps({"groups": [{"item_ids": [2, 3]}]}), encoding="utf-8")

    items = load_qa(tmp_path)

    assert items == [
        QA(1, "Q1", "A1", "Culture", "Xã hội", "train"),
        QA(3, "Q3", "A3", "History", None, "test"),
    ]


def test_load_real_dataset():
    items = load_qa(DATA_DIR)
    ids = {x.id for x in items}
    assert len(items) == 5191
    assert len(ids) == 5191
    assert 4238 in ids and 4235 not in ids  # nhóm D132 train–test: giữ item test
    assert sum(1 for x in items if x.split == "test") == 247


def test_payload_roundtrip():
    item = QA(5, "Câu hỏi", "Trả lời", "Culture", None, "train")
    assert qa_from_payload(qa_to_payload(item)) == item
