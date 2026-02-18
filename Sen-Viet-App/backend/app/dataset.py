import json
from dataclasses import asdict, dataclass
from pathlib import Path

TRAIN_FILE = "VietCuE_train_5081.json"
TEST_FILE = "VietCuE_test_247.json"
DUPLICATES_FILE = "duplicate_groups.json"


@dataclass(frozen=True)
class QA:
    id: int
    question: str
    answer: str
    category: str
    subcategory: str | None
    split: str  # "train" | "test"


def _subcategory(value: object) -> str | None:
    return None if value in (None, "", "None") else str(value)


def load_qa(data_dir: Path) -> list[QA]:
    """Đọc train + test VietCuE rồi loại trùng theo duplicate_groups.json."""
    train = json.loads((data_dir / TRAIN_FILE).read_text(encoding="utf-8"))
    test = json.loads((data_dir / TEST_FILE).read_text(encoding="utf-8"))["items"]
    items = [
        QA(int(r["id"]), r["question"].strip(), r["answer"].strip(), r["category"], _subcategory(r.get("subcategory")), "train")
        for r in train
    ]
    items += [
        QA(int(r["id"]), r["question"].strip(), r["gold_answer"].strip(), r["category"], _subcategory(r.get("subcategory")), "test")
        for r in test
    ]
    groups = json.loads((data_dir / DUPLICATES_FILE).read_text(encoding="utf-8"))["groups"]
    return dedupe(items, [[int(i) for i in g["item_ids"]] for g in groups])


def dedupe(items: list[QA], groups: list[list[int]]) -> list[QA]:
    """Mỗi nhóm trùng giữ một item: ưu tiên item test, không có thì giữ id đứng đầu nhóm."""
    by_id = {item.id: item for item in items}
    drop: set[int] = set()
    for ids in groups:
        present = [i for i in ids if i in by_id]
        if len(present) < 2:
            continue
        keep = next((i for i in present if by_id[i].split == "test"), present[0])
        drop.update(i for i in present if i != keep)
    return [item for item in items if item.id not in drop]


def qa_to_payload(item: QA) -> dict:
    return asdict(item)


def qa_from_payload(payload: dict) -> QA:
    return QA(**payload)
