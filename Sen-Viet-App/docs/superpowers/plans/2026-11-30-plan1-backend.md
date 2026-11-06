# Plan 1: Backend voicebot (RAG + Gemini Live bridge + Docker local)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xây backend FastAPI làm cầu nối giữa app và `gemini-3.8-live`, có RAG trên 5.191 QA VietCuE lưu trong Qdrant, chạy được bằng `docker compose` ở máy local và nói chuyện được qua mic laptop.

**Architecture:**
- App kết nối tới `/ws/voice` bằng WebSocket. Backend mở một phiên Gemini Live cho mỗi kết nối và chạy hai task async: uplink (audio từ app lên Gemini) và downlink (audio, transcript, sự kiện từ Gemini xuống app).
- Khi model gọi tool `search_culture_kb` (BLOCKING), backend embed câu hỏi bằng `gemini-embedding-2`, truy vấn Qdrant rồi trả kết quả về cho model.
- Mọi lời gọi SDK Live gom trong `app/live.py` và được chuyển thành sự kiện nội bộ (`LiveEvent`), nhờ đó bridge test được mà không cần mạng.

**Tech Stack:** Python 3.12, FastAPI, uvicorn, `google-genai` 3.x, `qdrant-client` 1.17 + Qdrant server v1.17.0, pydantic-settings, pytest + pytest-asyncio, Docker compose.

**Spec:** `docs/superpowers/specs/2026-11-30-voicebot-design.md`

**Lộ trình:** đây là Plan 1/3.
- Plan 2 (Android app) và Plan 3 (deploy EC2 + đánh giá) sẽ được viết sau khi Plan 1 chạy được.

**Quy ước:**
- Mọi lệnh chạy trong **Git Bash** từ `E:/Do-an-2026/vn-culture-voicebot` trừ khi ghi khác.
- Python dùng venv tại `backend/.venv`.
- Mỗi commit kết thúc bằng dòng `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

## Cấu trúc file sau Plan 1

```
vn-culture-voicebot/
├── android/                     # template Android chuyển vào (Task 1)
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py            # Settings đọc từ env
│   │   ├── logs.py              # log JSON có cấu trúc
│   │   ├── dataset.py           # QA, load_qa, dedupe, payload
│   │   ├── embedding.py         # Embedder protocol, GeminiEmbedder, doc_text/query_text
│   │   ├── indexer.py           # build_index + entrypoint `python -m app.indexer`
│   │   ├── retriever.py         # KnowledgeRetriever, ToolResult, ToolRunner
│   │   ├── prompts.py           # SYSTEM_PROMPT, TOOL_NAME, TOOL_DECLARATION
│   │   ├── live.py              # LiveEvent, translate(), GeminiLiveSession, build_live_config
│   │   ├── voice_bridge.py      # run_bridge (uplink/downlink)
│   │   └── main.py              # create_app, WebSocketChannel, SessionLimiter, build_production_app
│   ├── data/                    # VietCuE_train (đã rút gọn trường), test, duplicate_groups
│   ├── scripts/
│   │   ├── check_gemini.py      # kiểm tra key, model Live, hành vi embedding
│   │   └── mic_client.py        # client thử bằng mic/loa laptop
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── fakes.py
│   │   └── test_*.py
│   ├── Dockerfile
│   ├── .dockerignore
│   └── pyproject.toml
├── docker-compose.dev.yml
├── .env.example
├── .gitignore
└── README.md
```

---

### Task 1: Chuyển template Android vào `android/` và chép dữ liệu

**Files:**
- Move: `app/`, `gradle/`, `build.gradle.kts`, `settings.gradle.kts`, `gradle.properties`, `gradlew`, `gradlew.bat`, `local.properties`, `.idea/`, `.gradle/` sang `android/`
- Create: `android/.gitignore`
- Modify: `.gitignore`
- Create: `backend/data/VietCuE_train_5081.json` (đã rút gọn), `backend/data/VietCuE_test_247.json`, `backend/data/duplicate_groups.json`

- [ ] **Step 1: Đóng Android Studio** (nếu đang mở project này), sau đó chuyển các file vào `android/`

```bash
cd /e/Do-an-2026/vn-culture-voicebot
mkdir -p android
mv app gradle build.gradle.kts settings.gradle.kts gradle.properties gradlew gradlew.bat local.properties .idea .gradle android/
```

- [ ] **Step 2: Tạo `android/.gitignore`** với nội dung Android cũ

```gitignore
*.iml
.gradle
/local.properties
/.idea/caches
/.idea/libraries
/.idea/modules.xml
/.idea/workspace.xml
/.idea/navEditor.xml
/.idea/assetWizardSettings.xml
.DS_Store
/build
/captures
.externalNativeBuild
.cxx
local.properties
```

- [ ] **Step 3: Ghi đè `.gitignore` ở gốc repo**

```gitignore
# Secrets
.env

# Python
__pycache__/
*.pyc
.venv/
.pytest_cache/
*.egg-info/
build/
```

- [ ] **Step 4: Kiểm tra project Android vẫn build được**

Run: `cd android && ./gradlew assembleDebug && cd ..`
Expected: `BUILD SUCCESSFUL`. Lần đầu có thể mất vài phút. Sau đó mở lại Android Studio bằng thư mục `android/`.

- [ ] **Step 5: Chép dữ liệu.** File train được rút gọn, chỉ giữ các trường cần cho RAG (file gốc 25 MB chứa thêm câu trả lời của các model)

```bash
mkdir -p backend/data
SRC=/e/Do-an-2026/Vietnamese-Culture-Eval-VietCuE/dataset
cp "$SRC/VietCuE_test_247.json" "$SRC/duplicate_groups.json" backend/data/
PYTHONIOENCODING=utf-8 python -I - "$SRC/VietCuE_train_5081.json" backend/data/VietCuE_train_5081.json <<'EOF'
import json, sys
src, dst = sys.argv[1], sys.argv[2]
keep = ("id", "question", "answer", "category", "subcategory")
rows = json.load(open(src, encoding="utf-8"))
slim = [{k: r.get(k) for k in keep} for r in rows]
json.dump(slim, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(slim), "rows")
EOF
ls -la backend/data
```

Expected: in ra `5081 rows`, file train còn khoảng 1–2 MB.

- [ ] **Step 6: Commit**

```bash
git add .gitignore android backend/data
git status --short | grep -E "local.properties|\.env$" && echo "STOP: secret file staged" || true
git commit -m "chore: move Android template to android/, add VietCuE data" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

Expected: lệnh `grep` không in `STOP`.

---

### Task 2: Khung backend, `config.py`, `logs.py`

**Files:**
- Create: `backend/pyproject.toml`, `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/logs.py`, `backend/tests/__init__.py`
- Test: `backend/tests/test_config.py`, `backend/tests/test_logs.py`

- [ ] **Step 1: Tạo `backend/pyproject.toml`**

```toml
[project]
name = "vn-culture-voicebot-backend"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "google-genai>=3.6,<4",
    "qdrant-client>=1.17,<1.18",
    "pydantic-settings>=2.4",
]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-asyncio>=0.24", "httpx>=0.27"]
client = ["sounddevice>=0.5", "websockets>=13"]

[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[tool.setuptools]
packages = ["app"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 2: Tạo venv và cài đặt**

```bash
cd backend
mkdir -p app tests && touch app/__init__.py tests/__init__.py
python -m venv .venv
.venv/Scripts/python -m pip install -q -e ".[dev,client]"
.venv/Scripts/python -c "import google.genai, qdrant_client, fastapi; print(google.genai.__version__)"
```

Expected: in ra một phiên bản `3.x`.

- [ ] **Step 3: Viết test cho config và logs (chưa có code nên sẽ fail)**

`backend/tests/test_config.py`:
```python
import pytest
from pydantic import ValidationError

from app.config import Settings


def test_settings_reads_env_and_defaults(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("APP_TOKEN", "t")
    monkeypatch.setenv("TOP_K", "7")
    s = Settings()
    assert s.gemini_api_key == "k"
    assert s.app_token == "t"
    assert s.top_k == 7
    assert s.gemini_live_model == "gemini-3.8-live"
    assert s.gemini_embed_model == "gemini-embedding-2"
    assert s.embed_dim == 768
    assert s.max_sessions == 3
    assert (s.data_dir / "duplicate_groups.json").exists()


def test_settings_requires_secrets(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("APP_TOKEN", raising=False)
    with pytest.raises(ValidationError):
        Settings()
```

`backend/tests/test_logs.py`:
```python
import json
import logging

from app.logs import log_event


def test_log_event_writes_json_line(caplog):
    caplog.set_level(logging.INFO, logger="voicebot")
    log_event("tool_call", session_id="abc", query="Thủ đô là gì?", hits=[(1, 0.9)])
    record = json.loads(caplog.records[-1].getMessage())
    assert record["event"] == "tool_call"
    assert record["session_id"] == "abc"
    assert record["query"] == "Thủ đô là gì?"
    assert record["hits"] == [[1, 0.9]]
    assert isinstance(record["ts"], float)
```

- [ ] **Step 4: Chạy test để thấy fail**

Run: `.venv/Scripts/python -m pytest tests/test_config.py tests/test_logs.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.config'`.

- [ ] **Step 5: Viết `backend/app/config.py`**

```python
from pathlib import Path

from pydantic_settings import BaseSettings

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class Settings(BaseSettings):
    """Cấu hình đọc từ biến môi trường (tên biến = tên trường viết hoa)."""

    gemini_api_key: str
    app_token: str
    gemini_live_model: str = "gemini-3.8-live"
    gemini_voice: str = "Kore"
    gemini_embed_model: str = "gemini-embedding-2"
    embed_dim: int = 768
    qdrant_url: str = "http://localhost:6333"
    collection: str = "vietcue_qa_v1"
    data_dir: Path = DEFAULT_DATA_DIR
    top_k: int = 5
    score_threshold: float = 0.6
    search_timeout_s: float = 3.0
    max_sessions: int = 3
```

- [ ] **Step 6: Viết `backend/app/logs.py`**

```python
import json
import logging
import time

_logger = logging.getLogger("voicebot")


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")


def log_event(event: str, **fields: object) -> None:
    """Ghi một dòng log JSON: {"ts", "event", ...fields}."""
    record = {"ts": round(time.time(), 3), "event": event, **fields}
    _logger.info(json.dumps(record, ensure_ascii=False, default=str))
```

- [ ] **Step 7: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_config.py tests/test_logs.py -v`
Expected: 3 passed.

- [ ] **Step 8: Commit**

```bash
cd ..
git add backend/pyproject.toml backend/app backend/tests
git commit -m "feat(backend): project skeleton, settings, JSON logging" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `dataset.py`: nạp QA và loại trùng

**Files:**
- Create: `backend/app/dataset.py`
- Test: `backend/tests/test_dataset.py`

- [ ] **Step 1: Viết test**

`backend/tests/test_dataset.py`:
```python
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
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_dataset.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.dataset'`.

- [ ] **Step 3: Viết `backend/app/dataset.py`**

```python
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
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_dataset.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
cd ..
git add backend/app/dataset.py backend/tests/test_dataset.py
git commit -m "feat(backend): load VietCuE QA with duplicate removal" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: `embedding.py`: định dạng văn bản và `GeminiEmbedder`

`gemini-embedding-2` **không nhận `task_type`**, nên dùng tiền tố trong văn bản. Nếu truyền một list chuỗi, model sẽ **gộp thành một vector**, vì vậy mỗi chuỗi phải bọc trong một `types.Content` riêng. Code kiểm tra số vector trả về để phát hiện trường hợp bị gộp.

**Files:**
- Create: `backend/app/embedding.py`, `backend/tests/fakes.py`
- Test: `backend/tests/test_embedding.py`

- [ ] **Step 1: Tạo `backend/tests/fakes.py`** (embedder giả dùng chung cho các test sau)

```python
import re

from app.dataset import QA

VOCAB = ["hà", "nội", "thủ", "đô", "tết", "bánh", "chưng", "trần", "hưng", "đạo", "tòa", "án", "luật"]
DIM = len(VOCAB) + 1

SAMPLE = [
    QA(1, "Thủ đô của Việt Nam là gì?", "Hà Nội là thủ đô.", "Culture", "Xã hội", "train"),
    QA(2, "Bánh chưng gắn với dịp nào?", "Bánh chưng gắn với Tết.", "Culture", "Phong tục tập quán", "train"),
    QA(3, "Ai chỉ huy quân dân nhà Trần chống Nguyên?", "Trần Hưng Đạo.", "History", None, "test"),
]


def bow_vector(text: str) -> list[float]:
    """Vector bag-of-words theo VOCAB; thành phần cuối 0.01 để không bao giờ là vector 0."""
    words = re.findall(r"\w+", text.lower())
    return [float(words.count(w)) for w in VOCAB] + [0.01]


class FakeEmbedder:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [bow_vector(t) for t in texts]
```

- [ ] **Step 2: Viết test**

`backend/tests/test_embedding.py`:
```python
from types import SimpleNamespace

import pytest
from google.genai import types

from app.dataset import QA
from app.embedding import GeminiEmbedder, doc_text, query_text


class FakeModels:
    def __init__(self, n_vectors: int | None = None) -> None:
        self.kwargs: dict = {}
        self.n_vectors = n_vectors

    async def embed_content(self, **kwargs):
        self.kwargs = kwargs
        n = len(kwargs["contents"]) if self.n_vectors is None else self.n_vectors
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1 * i, 0.2]) for i in range(n)])


def fake_client(models: FakeModels):
    return SimpleNamespace(aio=SimpleNamespace(models=models))


def test_text_formats():
    item = QA(1, "Thủ đô là gì?", "Hà Nội.", "Culture", None, "train")
    assert doc_text(item) == "title: Thủ đô là gì? | text: Hà Nội."
    assert query_text("Thủ đô?") == "task: question answering | query: Thủ đô?"


async def test_gemini_embedder_wraps_each_text_in_its_own_content():
    models = FakeModels()
    embedder = GeminiEmbedder(fake_client(models), model="gemini-embedding-2", dim=768)

    vectors = await embedder.embed(["a", "b"])

    assert vectors == [[0.0, 0.2], [0.1, 0.2]]
    assert models.kwargs["model"] == "gemini-embedding-2"
    contents = models.kwargs["contents"]
    assert len(contents) == 2 and all(isinstance(c, types.Content) for c in contents)
    assert contents[1].parts[0].text == "b"
    assert models.kwargs["config"].output_dimensionality == 768
    assert models.kwargs["config"].task_type is None


async def test_gemini_embedder_rejects_aggregated_response():
    embedder = GeminiEmbedder(fake_client(FakeModels(n_vectors=1)), model="m", dim=768)
    with pytest.raises(ValueError, match="Expected 2 embeddings, got 1"):
        await embedder.embed(["a", "b"])
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_embedding.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.embedding'`.

- [ ] **Step 4: Viết `backend/app/embedding.py`**

```python
from typing import Protocol

from google.genai import types

from app.dataset import QA


def doc_text(item: QA) -> str:
    """Định dạng tài liệu cho gemini-embedding-2 (truy hồi bất đối xứng)."""
    return f"title: {item.question} | text: {item.answer}"


def query_text(query: str) -> str:
    """Định dạng câu hỏi cho gemini-embedding-2."""
    return f"task: question answering | query: {query}"


class Embedder(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class GeminiEmbedder:
    def __init__(self, client, model: str, dim: int) -> None:
        self._client = client
        self._model = model
        self._dim = dim

    async def embed(self, texts: list[str]) -> list[list[float]]:
        response = await self._client.aio.models.embed_content(
            model=self._model,
            # Mỗi text một Content riêng, nếu không model gộp thành 1 vector.
            contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
            config=types.EmbedContentConfig(output_dimensionality=self._dim),
        )
        vectors = [list(e.values) for e in response.embeddings or []]
        if len(vectors) != len(texts):
            raise ValueError(f"Expected {len(texts)} embeddings, got {len(vectors)}")
        return vectors
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_embedding.py -v`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
cd ..
git add backend/app/embedding.py backend/tests/fakes.py backend/tests/test_embedding.py
git commit -m "feat(backend): gemini-embedding-2 embedder with per-text contents" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: `indexer.py`: nạp QA vào Qdrant, chạy lại an toàn

**Files:**
- Create: `backend/app/indexer.py`
- Test: `backend/tests/test_indexer.py`

- [ ] **Step 1: Viết test**

`backend/tests/test_indexer.py`:
```python
import pytest
from qdrant_client import AsyncQdrantClient

from app.dataset import QA
from app.indexer import build_index
from tests.fakes import DIM, SAMPLE, FakeEmbedder


@pytest.fixture
async def qdrant():
    client = AsyncQdrantClient(location=":memory:")
    yield client
    await client.close()


async def test_build_index_embeds_in_batches_and_stores_payload(qdrant):
    embedder = FakeEmbedder()

    embedded = await build_index(qdrant, embedder, SAMPLE, "qa", DIM, batch_size=2)

    assert embedded == 3
    assert [len(c) for c in embedder.calls] == [2, 1]
    assert embedder.calls[0][0].startswith("title: Thủ đô của Việt Nam là gì?")
    assert (await qdrant.count("qa", exact=True)).count == 3
    [point] = await qdrant.retrieve("qa", ids=[3])
    assert point.payload["answer"] == "Trần Hưng Đạo."
    assert point.payload["split"] == "test"


async def test_build_index_skips_when_complete(qdrant):
    await build_index(qdrant, FakeEmbedder(), SAMPLE, "qa", DIM)
    embedder = FakeEmbedder()

    embedded = await build_index(qdrant, embedder, SAMPLE, "qa", DIM)

    assert embedded == 0
    assert embedder.calls == []


async def test_build_index_rebuilds_when_count_differs(qdrant):
    await build_index(qdrant, FakeEmbedder(), SAMPLE[:2], "qa", DIM)

    embedded = await build_index(qdrant, FakeEmbedder(), SAMPLE, "qa", DIM)

    assert embedded == 3
    assert (await qdrant.count("qa", exact=True)).count == 3


class FlakyEmbedder(FakeEmbedder):
    def __init__(self, failures: int) -> None:
        super().__init__()
        self.failures = failures

    async def embed(self, texts):
        if self.failures:
            self.failures -= 1
            raise RuntimeError("429 rate limited")
        return await super().embed(texts)


async def test_build_index_retries_transient_errors(qdrant):
    embedded = await build_index(qdrant, FlakyEmbedder(failures=2), SAMPLE, "qa", DIM, retry_delay_s=0)
    assert embedded == 3


async def test_build_index_gives_up_after_attempts(qdrant):
    with pytest.raises(RuntimeError, match="429"):
        await build_index(qdrant, FlakyEmbedder(failures=10), SAMPLE, "qa", DIM, retry_delay_s=0, attempts=3)


class AggregatingEmbedder(FakeEmbedder):
    async def embed(self, texts):
        self.calls.append(list(texts))
        raise ValueError("Expected 3 embeddings, got 1")


async def test_build_index_does_not_retry_value_errors(qdrant):
    embedder = AggregatingEmbedder()
    with pytest.raises(ValueError):
        await build_index(qdrant, embedder, SAMPLE, "qa", DIM, retry_delay_s=0)
    assert len(embedder.calls) == 1
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_indexer.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.indexer'`.

- [ ] **Step 3: Viết `backend/app/indexer.py`**

```python
import asyncio

from google import genai
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.config import Settings
from app.dataset import QA, load_qa, qa_to_payload
from app.embedding import Embedder, GeminiEmbedder, doc_text
from app.logs import log_event, setup_logging


async def build_index(
    qdrant: AsyncQdrantClient,
    embedder: Embedder,
    items: list[QA],
    collection: str,
    dim: int,
    batch_size: int = 20,
    retry_delay_s: float = 5.0,
    attempts: int = 6,
) -> int:
    """Nạp items vào collection. Trả về số item đã embed (0 nếu collection đã đủ)."""
    if await qdrant.collection_exists(collection):
        existing = (await qdrant.count(collection_name=collection, exact=True)).count
        if existing == len(items):
            return 0
        await qdrant.delete_collection(collection)
    await qdrant.create_collection(
        collection_name=collection,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    for start in range(0, len(items), batch_size):
        batch = items[start : start + batch_size]
        vectors = await _embed_with_retry(embedder, [doc_text(q) for q in batch], attempts, retry_delay_s)
        await qdrant.upsert(
            collection_name=collection,
            points=[
                PointStruct(id=q.id, vector=v, payload=qa_to_payload(q))
                for q, v in zip(batch, vectors, strict=True)
            ],
        )
        log_event("index_progress", done=start + len(batch), total=len(items))
    return len(items)


async def _embed_with_retry(embedder: Embedder, texts: list[str], attempts: int, retry_delay_s: float) -> list[list[float]]:
    for attempt in range(1, attempts + 1):
        try:
            return await embedder.embed(texts)
        except ValueError:
            raise  # lỗi dữ liệu/định dạng: thử lại cũng vô ích
        except Exception as exc:
            if attempt == attempts:
                raise
            delay = retry_delay_s * 2 ** (attempt - 1)
            log_event("embed_retry", attempt=attempt, delay_s=delay, error=f"{type(exc).__name__}: {exc}")
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")


async def _main() -> None:
    setup_logging()
    settings = Settings()
    items = load_qa(settings.data_dir)
    client = genai.Client(api_key=settings.gemini_api_key)
    qdrant = AsyncQdrantClient(url=settings.qdrant_url)
    try:
        embedder = GeminiEmbedder(client, settings.gemini_embed_model, settings.embed_dim)
        embedded = await build_index(qdrant, embedder, items, settings.collection, settings.embed_dim)
    finally:
        await qdrant.close()
    log_event("index_done", collection=settings.collection, total=len(items), embedded=embedded)


if __name__ == "__main__":
    asyncio.run(_main())
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_indexer.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
cd ..
git add backend/app/indexer.py backend/tests/test_indexer.py
git commit -m "feat(backend): idempotent Qdrant indexer with retry" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: `retriever.py`: tìm kiếm và tạo tool response

**Files:**
- Create: `backend/app/retriever.py`
- Test: `backend/tests/test_retriever.py`

- [ ] **Step 1: Viết test**

`backend/tests/test_retriever.py`:
```python
import asyncio

import pytest
from qdrant_client import AsyncQdrantClient

from app.indexer import build_index
from app.retriever import ERROR_NOTE, NOT_FOUND_NOTE, KnowledgeRetriever
from tests.fakes import DIM, SAMPLE, FakeEmbedder


@pytest.fixture
async def qdrant():
    client = AsyncQdrantClient(location=":memory:")
    await build_index(client, FakeEmbedder(), SAMPLE, "qa", DIM)
    yield client
    await client.close()


def make(qdrant, embedder=None, **kwargs) -> KnowledgeRetriever:
    params = {"top_k": 2, "score_threshold": 0.5, "timeout_s": 1.0} | kwargs
    return KnowledgeRetriever(qdrant, embedder or FakeEmbedder(), "qa", **params)


async def test_search_ranks_relevant_item_first(qdrant):
    embedder = FakeEmbedder()
    hits = await make(qdrant, embedder).search("thủ đô Hà Nội")
    assert hits[0].qa.id == 1
    assert len(hits) <= 2
    assert embedder.calls == [["task: question answering | query: thủ đô Hà Nội"]]


async def test_run_tool_returns_results_payload(qdrant):
    result = await make(qdrant).run_tool("bánh chưng ngày tết")
    assert result.error is None
    assert result.payload["results"][0] == {
        "question": "Bánh chưng gắn với dịp nào?",
        "answer": "Bánh chưng gắn với Tết.",
        "category": "Culture",
    }
    assert result.hits[0][0] == 2
    assert result.latency_ms >= 0


async def test_run_tool_reports_not_found(qdrant):
    result = await make(qdrant).run_tool("thời tiết hôm nay thế nào")
    assert result.payload == {"results": [], "note": NOT_FOUND_NOTE}
    assert result.hits == []
    assert result.error is None


class SlowEmbedder(FakeEmbedder):
    async def embed(self, texts):
        await asyncio.sleep(1)
        return await super().embed(texts)


class BrokenEmbedder(FakeEmbedder):
    async def embed(self, texts):
        raise RuntimeError("network down")


async def test_run_tool_times_out(qdrant):
    result = await make(qdrant, SlowEmbedder(), timeout_s=0.05).run_tool("thủ đô")
    assert result.payload == {"results": [], "note": ERROR_NOTE}
    assert result.error.startswith("TimeoutError")


async def test_run_tool_survives_errors(qdrant):
    result = await make(qdrant, BrokenEmbedder()).run_tool("thủ đô")
    assert result.payload == {"results": [], "note": ERROR_NOTE}
    assert "network down" in result.error
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_retriever.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.retriever'`.

- [ ] **Step 3: Viết `backend/app/retriever.py`**

```python
import asyncio
import time
from dataclasses import dataclass
from typing import Protocol

from qdrant_client import AsyncQdrantClient

from app.dataset import QA, qa_from_payload
from app.embedding import Embedder, query_text

NOT_FOUND_NOTE = "không có trong kho"
ERROR_NOTE = "tra cứu tạm lỗi"


@dataclass(frozen=True)
class Hit:
    qa: QA
    score: float


@dataclass(frozen=True)
class ToolResult:
    payload: dict
    hits: list[tuple[int, float]]
    latency_ms: float
    error: str | None = None


class ToolRunner(Protocol):
    async def run_tool(self, query: str) -> ToolResult: ...


class KnowledgeRetriever:
    def __init__(
        self,
        qdrant: AsyncQdrantClient,
        embedder: Embedder,
        collection: str,
        top_k: int = 5,
        score_threshold: float = 0.6,
        timeout_s: float = 3.0,
    ) -> None:
        self._qdrant = qdrant
        self._embedder = embedder
        self._collection = collection
        self._top_k = top_k
        self._score_threshold = score_threshold
        self._timeout_s = timeout_s

    async def search(self, query: str) -> list[Hit]:
        [vector] = await self._embedder.embed([query_text(query)])
        response = await self._qdrant.query_points(
            collection_name=self._collection,
            query=vector,
            limit=self._top_k,
            score_threshold=self._score_threshold,
            with_payload=True,
        )
        return [Hit(qa_from_payload(p.payload), float(p.score)) for p in response.points]

    async def run_tool(self, query: str) -> ToolResult:
        """Không bao giờ ném lỗi: lỗi hoặc timeout đều trả payload rỗng kèm note."""
        started = time.perf_counter()
        try:
            hits = await asyncio.wait_for(self.search(query), timeout=self._timeout_s)
        except Exception as exc:
            return ToolResult({"results": [], "note": ERROR_NOTE}, [], _elapsed_ms(started), f"{type(exc).__name__}: {exc}")
        if hits:
            payload = {
                "results": [
                    {"question": h.qa.question, "answer": h.qa.answer, "category": h.qa.category} for h in hits
                ]
            }
        else:
            payload = {"results": [], "note": NOT_FOUND_NOTE}
        return ToolResult(payload, [(h.qa.id, round(h.score, 4)) for h in hits], _elapsed_ms(started))


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_retriever.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
cd ..
git add backend/app/retriever.py backend/tests/test_retriever.py
git commit -m "feat(backend): knowledge retriever with timeout-safe tool results" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: `prompts.py` + `live.py`: cấu hình phiên và adapter SDK Live

Ghi chú theo docs `gemini-3.8-live`:
- Function calling mặc định là `NON_BLOCKING`, nên tool phải đặt `behavior="BLOCKING"`.
- Không gửi `thinking_config`, `enable_affective_dialog`, `proactivity`.
- `session.receive()` dừng sau mỗi lượt (turn), nên phải gọi lại trong vòng lặp. Khi kết nối đóng, SDK ném `APIError`.

**Files:**
- Create: `backend/app/prompts.py`, `backend/app/live.py`
- Test: `backend/tests/test_live.py`

- [ ] **Step 1: Viết `backend/app/prompts.py`** (chỉ là hằng số; được test qua `test_live.py`)

```python
TOOL_NAME = "search_culture_kb"

SYSTEM_PROMPT = """Bạn là "Hướng dẫn viên Văn hoá Việt", trợ lý giọng nói am hiểu văn hoá, lịch sử và pháp luật Việt Nam.

Quy tắc:
1. Luôn nói tiếng Việt, thân thiện, tự nhiên như đang trò chuyện.
2. Với MỌI câu hỏi liên quan tới Việt Nam (văn hoá, phong tục, lịch sử, pháp luật, xã hội, con người), LUÔN gọi công cụ search_culture_kb trước khi trả lời. Truyền vào một câu hỏi đầy đủ, tự đứng được: thay đại từ như "ông ấy", "nơi đó" bằng tên cụ thể dựa vào ngữ cảnh hội thoại.
3. Nếu công cụ trả về kết quả liên quan, ưu tiên dùng thông tin đó và diễn đạt lại tự nhiên, không đọc nguyên văn danh sách.
4. Nếu công cụ không có kết quả phù hợp, trả lời bằng hiểu biết của bạn nhưng chỉ trong chủ đề Việt Nam; nếu không chắc chắn thì nói rõ là bạn không chắc.
5. Nếu câu hỏi không liên quan tới Việt Nam (ví dụ lập trình, thời tiết, toán học), lịch sự từ chối và gợi ý người dùng hỏi về văn hoá, lịch sử hoặc pháp luật Việt Nam.
6. Trả lời ngắn gọn, từ 2 đến 4 câu, vì người dùng đang nghe. Không dùng markdown, ký hiệu, gạch đầu dòng hay đường dẫn."""

TOOL_DECLARATION = {
    "name": TOOL_NAME,
    "description": "Tìm kiến thức về văn hoá, lịch sử, pháp luật Việt Nam trong kho hỏi đáp VietCuE.",
    "behavior": "BLOCKING",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "query": {
                "type": "STRING",
                "description": "Câu hỏi đầy đủ, tự đứng được, bằng tiếng Việt (thay đại từ bằng tên cụ thể).",
            }
        },
        "required": ["query"],
    },
}
```

- [ ] **Step 2: Viết test**

`backend/tests/test_live.py`:
```python
import pytest
from google.genai import types

from app.live import (
    AudioOut,
    GeminiLiveSession,
    GoAway,
    InputTranscript,
    Interrupted,
    OutputTranscript,
    ToolCall,
    TurnComplete,
    build_live_config,
    translate,
)
from app.prompts import SYSTEM_PROMPT, TOOL_NAME


def content(**kwargs) -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(**kwargs))


def test_translate_audio_parts():
    msg = content(model_turn=types.Content(parts=[
        types.Part(inline_data=types.Blob(data=b"pcm1", mime_type="audio/pcm;rate=24000")),
        types.Part(inline_data=types.Blob(data=b"pcm2", mime_type="audio/pcm;rate=24000")),
    ]))
    assert translate(msg) == [AudioOut(b"pcm1"), AudioOut(b"pcm2")]


def test_translate_transcriptions():
    msg = content(
        input_transcription=types.Transcription(text="xin chào", finished=True),
        output_transcription=types.Transcription(text="chào bạn"),
    )
    assert translate(msg) == [InputTranscript("xin chào", True), OutputTranscript("chào bạn", False)]


def test_translate_interrupted_and_turn_complete():
    assert translate(content(interrupted=True, turn_complete=True)) == [Interrupted(), TurnComplete()]


def test_translate_tool_call_and_go_away():
    msg = types.LiveServerMessage(
        tool_call=types.LiveServerToolCall(function_calls=[
            types.FunctionCall(id="c1", name=TOOL_NAME, args={"query": "Thủ đô?"}),
        ]),
        go_away=types.LiveServerGoAway(),
    )
    assert translate(msg) == [ToolCall("c1", TOOL_NAME, {"query": "Thủ đô?"}), GoAway()]


def test_translate_empty_message():
    assert translate(types.LiveServerMessage()) == []


def test_build_live_config():
    cfg = build_live_config(voice="Kore")
    assert cfg.response_modalities == [types.Modality.AUDIO]
    assert cfg.speech_config.voice_config.prebuilt_voice_config.voice_name == "Kore"
    assert SYSTEM_PROMPT in str(cfg.system_instruction)
    [decl] = cfg.tools[0].function_declarations
    assert decl.name == TOOL_NAME
    assert decl.behavior == types.Behavior.BLOCKING
    assert cfg.input_audio_transcription is not None
    assert cfg.output_audio_transcription is not None
    aad = cfg.realtime_input_config.automatic_activity_detection
    assert aad.start_of_speech_sensitivity == types.StartSensitivity.START_SENSITIVITY_LOW
    assert cfg.context_window_compression.sliding_window is not None
    # Không hỗ trợ trên gemini-3.8-live:
    assert cfg.thinking_config is None
    assert cfg.enable_affective_dialog is None
    assert cfg.proactivity is None


class FakeSdkSession:
    def __init__(self, turns: list[list[types.LiveServerMessage]], error: Exception | None = None) -> None:
        self.turns = list(turns)
        self.error = error
        self.realtime: list[dict] = []
        self.tool_responses: list = []

    async def send_realtime_input(self, **kwargs):
        self.realtime.append(kwargs)

    async def send_tool_response(self, *, function_responses):
        self.tool_responses.append(function_responses)

    async def receive(self):
        if self.turns:
            for msg in self.turns.pop(0):
                yield msg
            return
        if self.error:
            raise self.error


async def test_session_events_span_turns_and_propagate_close_error():
    sdk = FakeSdkSession(
        turns=[[content(turn_complete=True)], [content(interrupted=True)]],
        error=RuntimeError("1006 closed"),
    )
    seen = []
    with pytest.raises(RuntimeError, match="1006"):
        async for event in GeminiLiveSession(sdk).events():
            seen.append(event)
    assert seen == [TurnComplete(), Interrupted()]


async def test_session_events_stop_when_receive_yields_nothing():
    sdk = FakeSdkSession(turns=[[content(turn_complete=True)]])
    seen = [e async for e in GeminiLiveSession(sdk).events()]
    assert seen == [TurnComplete()]


async def test_session_send_audio_and_tool_response():
    sdk = FakeSdkSession(turns=[])
    session = GeminiLiveSession(sdk)

    await session.send_audio(b"\x01\x02")
    await session.send_tool_response("c1", TOOL_NAME, {"results": []})

    blob = sdk.realtime[0]["audio"]
    assert blob.data == b"\x01\x02" and blob.mime_type == "audio/pcm;rate=16000"
    [response] = sdk.tool_responses[0]
    assert (response.id, response.name, response.response) == ("c1", TOOL_NAME, {"results": []})
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_live.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.live'`.

- [ ] **Step 4: Viết `backend/app/live.py`**

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Protocol

from google import genai
from google.genai import types

from app.prompts import SYSTEM_PROMPT, TOOL_DECLARATION

INPUT_MIME = "audio/pcm;rate=16000"


@dataclass(frozen=True)
class AudioOut:
    data: bytes


@dataclass(frozen=True)
class InputTranscript:
    text: str
    finished: bool


@dataclass(frozen=True)
class OutputTranscript:
    text: str
    finished: bool


@dataclass(frozen=True)
class Interrupted:
    pass


@dataclass(frozen=True)
class TurnComplete:
    pass


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    name: str
    args: dict = field(default_factory=dict)


@dataclass(frozen=True)
class GoAway:
    pass


LiveEvent = AudioOut | InputTranscript | OutputTranscript | Interrupted | TurnComplete | ToolCall | GoAway


class LiveSession(Protocol):
    async def send_audio(self, pcm16k: bytes) -> None: ...
    async def send_tool_response(self, call_id: str, name: str, payload: dict) -> None: ...
    def events(self) -> AsyncIterator[LiveEvent]: ...


def translate(msg: types.LiveServerMessage) -> list[LiveEvent]:
    """Chuyển một LiveServerMessage của SDK thành các LiveEvent nội bộ."""
    events: list[LiveEvent] = []
    sc = msg.server_content
    if sc is not None:
        if sc.interrupted:
            events.append(Interrupted())
        if sc.model_turn and sc.model_turn.parts:
            for part in sc.model_turn.parts:
                if part.inline_data and part.inline_data.data:
                    events.append(AudioOut(part.inline_data.data))
        if sc.input_transcription and (sc.input_transcription.text or sc.input_transcription.finished):
            events.append(InputTranscript(sc.input_transcription.text or "", bool(sc.input_transcription.finished)))
        if sc.output_transcription and (sc.output_transcription.text or sc.output_transcription.finished):
            events.append(OutputTranscript(sc.output_transcription.text or "", bool(sc.output_transcription.finished)))
        if sc.turn_complete:
            events.append(TurnComplete())
    if msg.tool_call and msg.tool_call.function_calls:
        for fc in msg.tool_call.function_calls:
            events.append(ToolCall(fc.id or "", fc.name or "", dict(fc.args or {})))
    if msg.go_away is not None:
        events.append(GoAway())
    return events


class GeminiLiveSession:
    """Adapter quanh google.genai AsyncSession."""

    def __init__(self, session) -> None:
        self._session = session

    async def send_audio(self, pcm16k: bytes) -> None:
        await self._session.send_realtime_input(audio=types.Blob(data=pcm16k, mime_type=INPUT_MIME))

    async def send_tool_response(self, call_id: str, name: str, payload: dict) -> None:
        await self._session.send_tool_response(
            function_responses=[types.FunctionResponse(id=call_id, name=name, response=payload)]
        )

    async def events(self) -> AsyncIterator[LiveEvent]:
        # receive() kết thúc sau mỗi lượt, nên gọi lại liên tục.
        # Kết nối đóng thì SDK ném APIError; lỗi đó được để lan ra ngoài.
        while True:
            got_any = False
            async for msg in self._session.receive():
                got_any = True
                for event in translate(msg):
                    yield event
            if not got_any:
                return


def build_live_config(voice: str) -> types.LiveConnectConfig:
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))
        ),
        system_instruction=SYSTEM_PROMPT,
        tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**TOOL_DECLARATION)])],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
            )
        ),
        context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()),
    )


@asynccontextmanager
async def gemini_live_session(
    client: genai.Client, model: str, config: types.LiveConnectConfig
) -> AsyncIterator[LiveSession]:
    async with client.aio.live.connect(model=model, config=config) as session:
        yield GeminiLiveSession(session)
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_live.py -v`
Expected: 9 passed.

- [ ] **Step 6: Commit**

```bash
cd ..
git add backend/app/prompts.py backend/app/live.py backend/tests/test_live.py
git commit -m "feat(backend): gemini-3.8-live config and SDK adapter" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: `voice_bridge.py`: cầu nối hai chiều

**Files:**
- Create: `backend/app/voice_bridge.py`
- Modify: `backend/tests/fakes.py` (thêm FakeLive, FakeApp, FakeTools)
- Test: `backend/tests/test_voice_bridge.py`

- [ ] **Step 1: Thêm fake vào cuối `backend/tests/fakes.py`**

```python
import asyncio  # noqa: E402

from app.retriever import ToolResult  # noqa: E402


class FakeLive:
    """Phát lần lượt các LiveEvent trong script, rồi (tuỳ chọn) treo như kết nối mở hoặc ném lỗi."""

    def __init__(self, script=(), hold_open: bool = False, error: Exception | None = None) -> None:
        self.script = list(script)
        self.hold_open = hold_open
        self.error = error
        self.sent_audio: list[bytes] = []
        self.tool_responses: list[tuple[str, str, dict]] = []

    async def send_audio(self, pcm16k: bytes) -> None:
        self.sent_audio.append(pcm16k)

    async def send_tool_response(self, call_id: str, name: str, payload: dict) -> None:
        self.tool_responses.append((call_id, name, payload))

    async def events(self):
        for event in self.script:
            yield event
        if self.error:
            raise self.error
        if self.hold_open:
            await asyncio.Event().wait()


class FakeApp:
    """Phía app: `incoming` là những gì app gửi lên (bytes, dict, hoặc None = ngắt kết nối)."""

    def __init__(self, incoming=()) -> None:
        self.incoming: asyncio.Queue = asyncio.Queue()
        for item in incoming:
            self.incoming.put_nowait(item)
        self.audio: list[bytes] = []
        self.events: list[dict] = []

    async def receive(self):
        return await self.incoming.get()

    async def send_audio(self, data: bytes) -> None:
        self.audio.append(data)

    async def send_event(self, event: dict) -> None:
        self.events.append(event)


class FakeTools:
    def __init__(self, result: ToolResult | None = None) -> None:
        self.result = result or ToolResult({"results": [{"question": "q", "answer": "a", "category": "Culture"}]}, [(1, 0.9)], 12.0)
        self.queries: list[str] = []

    async def run_tool(self, query: str) -> ToolResult:
        self.queries.append(query)
        return self.result
```

- [ ] **Step 2: Viết test**

`backend/tests/test_voice_bridge.py`:
```python
from app.live import AudioOut, GoAway, InputTranscript, Interrupted, OutputTranscript, ToolCall, TurnComplete
from app.prompts import TOOL_NAME
from app.voice_bridge import MSG_SESSION_EXPIRED, MSG_UPSTREAM_CLOSED, EndReason, run_bridge
from tests.fakes import FakeApp, FakeLive, FakeTools

LISTENING = {"type": "state", "value": "listening"}
SPEAKING = {"type": "state", "value": "speaking"}
SEARCHING = {"type": "state", "value": "searching"}
UPSTREAM_ERROR = {"type": "error", "code": "upstream_closed", "message": MSG_UPSTREAM_CLOSED}


async def test_routes_audio_transcripts_and_states():
    live = FakeLive([
        InputTranscript("Thủ đô là gì", True),
        AudioOut(b"a1"),
        OutputTranscript("Hà Nội", False),
        AudioOut(b"a2"),
        TurnComplete(),
    ])
    app = FakeApp()

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.UPSTREAM_CLOSED
    assert app.audio == [b"a1", b"a2"]
    assert app.events == [
        LISTENING,
        {"type": "transcript", "role": "user", "text": "Thủ đô là gì", "final": True},
        SPEAKING,
        {"type": "transcript", "role": "bot", "text": "Hà Nội", "final": False},
        LISTENING,
        UPSTREAM_ERROR,
    ]


async def test_interrupted_is_forwarded_and_resets_speaking():
    app = FakeApp()
    await run_bridge(app, FakeLive([AudioOut(b"a1"), Interrupted(), AudioOut(b"a2")]), FakeTools(), "s1")
    assert app.events == [LISTENING, SPEAKING, {"type": "interrupted"}, SPEAKING, UPSTREAM_ERROR]


async def test_tool_call_runs_retriever_and_responds():
    live = FakeLive([ToolCall("c1", TOOL_NAME, {"query": "Thủ đô Việt Nam?"})])
    tools = FakeTools()
    app = FakeApp()

    await run_bridge(app, live, tools, "s1")

    assert app.events[:2] == [LISTENING, SEARCHING]
    assert tools.queries == ["Thủ đô Việt Nam?"]
    assert live.tool_responses == [("c1", TOOL_NAME, tools.result.payload)]


async def test_unknown_tool_gets_error_response():
    live = FakeLive([ToolCall("c2", "other_tool", {})])
    tools = FakeTools()

    await run_bridge(FakeApp(), live, tools, "s1")

    assert tools.queries == []
    assert live.tool_responses == [("c2", "other_tool", {"error": "unknown tool: other_tool"})]


async def test_go_away_ends_session():
    app = FakeApp()
    reason = await run_bridge(app, FakeLive([GoAway()], hold_open=True), FakeTools(), "s1")
    assert reason is EndReason.SESSION_EXPIRED
    assert app.events == [LISTENING, {"type": "error", "code": "session_expired", "message": MSG_SESSION_EXPIRED}]


async def test_uplink_forwards_audio_until_stop():
    live = FakeLive(hold_open=True)
    app = FakeApp([b"pcm1", {"type": "ping"}, b"", b"pcm2", {"type": "stop"}])

    reason = await run_bridge(app, live, FakeTools(), "s1")

    assert reason is EndReason.APP_STOP
    assert live.sent_audio == [b"pcm1", b"pcm2"]


async def test_app_disconnect_ends_session():
    reason = await run_bridge(FakeApp([None]), FakeLive(hold_open=True), FakeTools(), "s1")
    assert reason is EndReason.APP_DISCONNECT


async def test_upstream_error_is_reported():
    app = FakeApp()
    reason = await run_bridge(app, FakeLive([TurnComplete()], error=RuntimeError("1006")), FakeTools(), "s1")
    assert reason is EndReason.UPSTREAM_CLOSED
    assert app.events[-1] == UPSTREAM_ERROR
```

- [ ] **Step 3: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_voice_bridge.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.voice_bridge'`.

- [ ] **Step 4: Viết `backend/app/voice_bridge.py`**

```python
import asyncio
import time
from enum import Enum
from typing import Protocol

from app.live import (
    AudioOut,
    GoAway,
    InputTranscript,
    Interrupted,
    LiveSession,
    OutputTranscript,
    ToolCall,
    TurnComplete,
)
from app.logs import log_event
from app.prompts import TOOL_NAME
from app.retriever import ToolRunner

MSG_UPSTREAM_CLOSED = "Mất kết nối tới máy chủ AI. Hãy bấm Thử lại."
MSG_SESSION_EXPIRED = "Phiên trò chuyện đã hết hạn. Hãy bấm Thử lại."


class AppChannel(Protocol):
    async def receive(self) -> bytes | dict | None: ...  # None = app đã ngắt kết nối
    async def send_audio(self, data: bytes) -> None: ...
    async def send_event(self, event: dict) -> None: ...


class EndReason(str, Enum):
    APP_STOP = "app_stop"
    APP_DISCONNECT = "app_disconnect"
    UPSTREAM_CLOSED = "upstream_closed"
    SESSION_EXPIRED = "session_expired"


def error_event(code: str, message: str) -> dict:
    return {"type": "error", "code": code, "message": message}


def _state(value: str) -> dict:
    return {"type": "state", "value": value}


async def run_bridge(app: AppChannel, live: LiveSession, tools: ToolRunner, session_id: str) -> EndReason:
    """Chạy uplink và downlink song song; phía nào kết thúc trước thì kết thúc phiên."""
    await app.send_event(_state("listening"))
    uplink = asyncio.create_task(_uplink(app, live), name="uplink")
    downlink = asyncio.create_task(_Downlink(app, live, tools, session_id).run(), name="downlink")
    done, pending = await asyncio.wait({uplink, downlink}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    finished = done.pop()
    try:
        return finished.result()
    except Exception as exc:
        log_event("bridge_error", session_id=session_id, task=finished.get_name(), error=f"{type(exc).__name__}: {exc}")
        await app.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        return EndReason.UPSTREAM_CLOSED


async def _uplink(app: AppChannel, live: LiveSession) -> EndReason:
    while True:
        message = await app.receive()
        if message is None:
            return EndReason.APP_DISCONNECT
        if isinstance(message, bytes):
            if message:
                await live.send_audio(message)
        elif message.get("type") == "stop":
            return EndReason.APP_STOP


class _Downlink:
    def __init__(self, app: AppChannel, live: LiveSession, tools: ToolRunner, session_id: str) -> None:
        self._app = app
        self._live = live
        self._tools = tools
        self._session_id = session_id
        self._speaking = False
        self._last_user_speech_at: float | None = None

    async def run(self) -> EndReason:
        async for event in self._live.events():
            match event:
                case AudioOut(data=data):
                    await self._on_audio(data)
                case InputTranscript(text=text, finished=finished):
                    self._last_user_speech_at = time.perf_counter()
                    await self._app.send_event({"type": "transcript", "role": "user", "text": text, "final": finished})
                case OutputTranscript(text=text, finished=finished):
                    await self._app.send_event({"type": "transcript", "role": "bot", "text": text, "final": finished})
                case Interrupted():
                    self._speaking = False
                    await self._app.send_event({"type": "interrupted"})
                case TurnComplete():
                    self._speaking = False
                    await self._app.send_event(_state("listening"))
                case ToolCall():
                    await self._on_tool_call(event)
                case GoAway():
                    await self._app.send_event(error_event("session_expired", MSG_SESSION_EXPIRED))
                    return EndReason.SESSION_EXPIRED
        await self._app.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        return EndReason.UPSTREAM_CLOSED

    async def _on_audio(self, data: bytes) -> None:
        if not self._speaking:
            self._speaking = True
            await self._app.send_event(_state("speaking"))
            if self._last_user_speech_at is not None:
                latency_ms = round((time.perf_counter() - self._last_user_speech_at) * 1000, 1)
                log_event("first_audio", session_id=self._session_id, latency_ms=latency_ms)
                self._last_user_speech_at = None
        await self._app.send_audio(data)

    async def _on_tool_call(self, call: ToolCall) -> None:
        await self._app.send_event(_state("searching"))
        if call.name != TOOL_NAME:
            payload: dict = {"error": f"unknown tool: {call.name}"}
        else:
            query = str(call.args.get("query", "")).strip()
            result = await self._tools.run_tool(query)
            payload = result.payload
            log_event(
                "tool_call",
                session_id=self._session_id,
                query=query,
                hits=result.hits,
                latency_ms=result.latency_ms,
                error=result.error,
            )
        await self._live.send_tool_response(call.call_id, call.name, payload)
```

- [ ] **Step 5: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_voice_bridge.py -v`
Expected: 8 passed.

- [ ] **Step 6: Chạy toàn bộ test**

Run: `.venv/Scripts/python -m pytest -q`
Expected: `40 passed`.

- [ ] **Step 7: Commit**

```bash
cd ..
git add backend/app/voice_bridge.py backend/tests/fakes.py backend/tests/test_voice_bridge.py
git commit -m "feat(backend): bidirectional voice bridge with tool handling" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: `main.py`: FastAPI, xác thực, giới hạn phiên

**Files:**
- Create: `backend/app/main.py`
- Test: `backend/tests/test_main.py`

- [ ] **Step 1: Viết test**

`backend/tests/test_main.py`:
```python
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import Settings
from app.live import OutputTranscript, TurnComplete
from app.main import CLOSE_BUSY, CLOSE_UNAUTHORIZED, create_app
from tests.fakes import FakeLive, FakeTools

AUTH = {"Authorization": "Bearer secret"}


def settings(**kwargs) -> Settings:
    return Settings(gemini_api_key="k", app_token="secret", **kwargs)


def make_client(live_script=(), max_sessions=3, fail=False):
    sessions: list[FakeLive] = []

    @asynccontextmanager
    async def factory():
        if fail:
            raise RuntimeError("cannot connect")
        live = FakeLive(live_script, hold_open=True)
        sessions.append(live)
        yield live

    app = create_app(settings(max_sessions=max_sessions), FakeTools(), factory)
    return TestClient(app), sessions


def test_health():
    client, _ = make_client()
    assert client.get("/health").json() == {"status": "ok"}


def test_rejects_missing_token():
    client, sessions = make_client()
    with client.websocket_connect("/ws/voice") as ws:
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
    assert exc.value.code == CLOSE_UNAUTHORIZED
    assert sessions == []


def test_full_session_flow():
    client, sessions = make_client([OutputTranscript("Xin chào", True), TurnComplete()])
    with client.websocket_connect("/ws/voice", headers=AUTH) as ws:
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json() == {"type": "transcript", "role": "bot", "text": "Xin chào", "final": True}
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        ws.send_bytes(b"\x01\x02")
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
    assert exc.value.code == 1000
    assert sessions[0].sent_audio == [b"\x01\x02"]


def test_rejects_when_busy():
    client, _ = make_client(max_sessions=1)
    with client.websocket_connect("/ws/voice", headers=AUTH) as first:
        assert first.receive_json()["value"] == "listening"
        with client.websocket_connect("/ws/voice", headers=AUTH) as second:
            assert second.receive_json()["code"] == "busy"
            with pytest.raises(WebSocketDisconnect) as exc:
                second.receive_text()
        assert exc.value.code == CLOSE_BUSY
        first.send_json({"type": "stop"})


def test_slot_is_released_after_session():
    client, _ = make_client(max_sessions=1)
    for _ in range(2):
        with client.websocket_connect("/ws/voice", headers=AUTH) as ws:
            assert ws.receive_json()["value"] == "listening"
            ws.send_json({"type": "stop"})


def test_reports_gemini_connect_failure():
    client, _ = make_client(fail=True)
    with client.websocket_connect("/ws/voice", headers=AUTH) as ws:
        assert ws.receive_json()["code"] == "upstream_closed"
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()
```

- [ ] **Step 2: Chạy test để thấy fail**

Run: `cd backend && .venv/Scripts/python -m pytest tests/test_main.py -v`
Expected: FAIL với `ModuleNotFoundError: No module named 'app.main'`.

- [ ] **Step 3: Viết `backend/app/main.py`**

```python
import json
import time
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, suppress

from fastapi import FastAPI, WebSocket
from google import genai
from qdrant_client import AsyncQdrantClient

from app.config import Settings
from app.embedding import GeminiEmbedder
from app.live import LiveSession, build_live_config, gemini_live_session
from app.logs import log_event, setup_logging
from app.retriever import KnowledgeRetriever, ToolRunner
from app.voice_bridge import MSG_UPSTREAM_CLOSED, error_event, run_bridge

LiveFactory = Callable[[], AbstractAsyncContextManager[LiveSession]]

CLOSE_NORMAL = 1000
CLOSE_UNAUTHORIZED = 4401
CLOSE_BUSY = 4429
MSG_BUSY = "Máy chủ đang bận, vui lòng thử lại sau ít phút."


class SessionLimiter:
    def __init__(self, max_sessions: int) -> None:
        self._max = max_sessions
        self._active = 0

    def try_acquire(self) -> bool:
        if self._active >= self._max:
            return False
        self._active += 1
        return True

    def release(self) -> None:
        self._active = max(0, self._active - 1)


class WebSocketChannel:
    """AppChannel trên FastAPI WebSocket. Sau khi app ngắt kết nối, mọi lệnh gửi đều bị bỏ qua."""

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws
        self.closed = False

    async def receive(self) -> bytes | dict | None:
        if self.closed:
            return None
        message = await self._ws.receive()
        if message["type"] == "websocket.disconnect":
            self.closed = True
            return None
        if message.get("bytes") is not None:
            return message["bytes"]
        try:
            data = json.loads(message.get("text") or "")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    async def send_audio(self, data: bytes) -> None:
        if self.closed:
            return
        try:
            await self._ws.send_bytes(data)
        except Exception:
            self.closed = True

    async def send_event(self, event: dict) -> None:
        if self.closed:
            return
        try:
            await self._ws.send_text(json.dumps(event, ensure_ascii=False))
        except Exception:
            self.closed = True


def create_app(settings: Settings, tools: ToolRunner, live_factory: LiveFactory) -> FastAPI:
    app = FastAPI(title="VietCuE Voicebot")
    limiter = SessionLimiter(settings.max_sessions)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.websocket("/ws/voice")
    async def voice(ws: WebSocket) -> None:
        await ws.accept()
        if ws.headers.get("authorization") != f"Bearer {settings.app_token}":
            await ws.close(code=CLOSE_UNAUTHORIZED)
            return
        if not limiter.try_acquire():
            await ws.send_text(json.dumps(error_event("busy", MSG_BUSY), ensure_ascii=False))
            await ws.close(code=CLOSE_BUSY)
            return

        session_id = uuid.uuid4().hex[:12]
        channel = WebSocketChannel(ws)
        started = time.perf_counter()
        reason = "internal"
        log_event("session_start", session_id=session_id)
        try:
            async with live_factory() as live:
                reason = (await run_bridge(channel, live, tools, session_id)).value
        except Exception as exc:
            reason = "upstream_closed"
            log_event("session_error", session_id=session_id, error=f"{type(exc).__name__}: {exc}")
            await channel.send_event(error_event("upstream_closed", MSG_UPSTREAM_CLOSED))
        finally:
            limiter.release()
            log_event(
                "session_end",
                session_id=session_id,
                reason=reason,
                duration_s=round(time.perf_counter() - started, 1),
            )
            if not channel.closed:
                with suppress(Exception):
                    await ws.close(code=CLOSE_NORMAL)

    return app


def build_production_app() -> FastAPI:
    """Entrypoint cho uvicorn: `uvicorn app.main:build_production_app --factory`."""
    setup_logging()
    settings = Settings()
    client = genai.Client(api_key=settings.gemini_api_key)
    retriever = KnowledgeRetriever(
        AsyncQdrantClient(url=settings.qdrant_url),
        GeminiEmbedder(client, settings.gemini_embed_model, settings.embed_dim),
        settings.collection,
        top_k=settings.top_k,
        score_threshold=settings.score_threshold,
        timeout_s=settings.search_timeout_s,
    )
    config = build_live_config(settings.gemini_voice)
    return create_app(settings, retriever, lambda: gemini_live_session(client, settings.gemini_live_model, config))
```

- [ ] **Step 4: Chạy test để thấy pass**

Run: `.venv/Scripts/python -m pytest tests/test_main.py -v`
Expected: 6 passed.

- [ ] **Step 5: Chạy toàn bộ test**

Run: `.venv/Scripts/python -m pytest -q`
Expected: `46 passed`.

- [ ] **Step 6: Commit**

```bash
cd ..
git add backend/app/main.py backend/tests/test_main.py
git commit -m "feat(backend): FastAPI websocket endpoint with auth and session limit" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Kiểm tra Gemini thật, Docker và chạy local

**Files:**
- Create: `backend/scripts/check_gemini.py`, `backend/Dockerfile`, `backend/.dockerignore`, `docker-compose.dev.yml`, `.env.example`, `README.md`

- [ ] **Step 1: Tạo `.env.example`** ở gốc repo

```dotenv
# Sao chép thành .env và điền giá trị. KHÔNG commit .env.
GEMINI_API_KEY=
APP_TOKEN=
GEMINI_LIVE_MODEL=gemini-3.8-live
GEMINI_VOICE=Kore
# Chỉ dùng ở production (Plan 3):
TUNNEL_TOKEN=
```

- [ ] **Step 2: Tạo `.env` thật** (người dùng tự điền `GEMINI_API_KEY`)

```bash
cp .env.example .env
python -c "import secrets; print('APP_TOKEN=' + secrets.token_urlsafe(32))"
```

Mở `.env`, điền `GEMINI_API_KEY`, dán dòng `APP_TOKEN=...` vừa sinh vào. Chạy `git status --short` để chắc chắn `.env` không xuất hiện.

- [ ] **Step 3: Tạo `backend/scripts/check_gemini.py`**

```python
"""Kiểm tra API key, model Live và hành vi embedding với Gemini thật.

Chạy (từ thư mục backend, đã nạp .env):
    set -a; source ../.env; set +a
    .venv/Scripts/python scripts/check_gemini.py
"""

import os

from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
live_model = os.environ.get("GEMINI_LIVE_MODEL", "gemini-3.8-live")

live_models = [m.name for m in client.models.list() if "bidiGenerateContent" in (m.supported_actions or [])]
print("Model hỗ trợ Live API:")
for name in live_models:
    print("  ", name)
print(f"=> {live_model} có trong danh sách:", any(n.endswith(live_model) for n in live_models))

texts = ["title: Thủ đô Việt Nam? | text: Hà Nội.", "task: question answering | query: Thủ đô là gì?"]
result = client.models.embed_content(
    model="gemini-embedding-2",
    contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
    config=types.EmbedContentConfig(output_dimensionality=768),
)
print("Số vector:", len(result.embeddings), "| số chiều:", len(result.embeddings[0].values))
```

- [ ] **Step 4: Chạy script kiểm tra**

```bash
cd backend
set -a; source ../.env; set +a
PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/check_gemini.py
cd ..
```

Expected:
- Danh sách model có `models/gemini-3.8-live`, và dòng `=> gemini-3.8-live có trong danh sách: True`.
- Dòng `Số vector: 2 | số chiều: 768`.

Nếu kết quả khác thì **dừng lại và báo người dùng** trước khi đi tiếp:
- Nếu `Số vector: 1`, model đang gộp vector. Khi đó phải đổi `GeminiEmbedder` sang gọi một request cho mỗi text.
- Nếu không có `gemini-3.8-live`, chọn model Live mới nhất trong danh sách và đặt vào `GEMINI_LIVE_MODEL`.

- [ ] **Step 5: Tạo `backend/Dockerfile`**

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/srv/data

WORKDIR /srv
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .
COPY data ./data

EXPOSE 8000
CMD ["uvicorn", "app.main:build_production_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 6: Tạo `backend/.dockerignore`**

```
.venv
tests
scripts
.pytest_cache
**/__pycache__
*.egg-info
```

- [ ] **Step 7: Tạo `docker-compose.dev.yml`** ở gốc repo

```yaml
name: voicebot-dev

services:
  qdrant:
    image: qdrant/qdrant:v1.17.0
    ports:
      - "6333:6333"
    volumes:
      - qdrant_dev:/qdrant/storage
    healthcheck:
      test: ["CMD-SHELL", "bash -c 'exec 3<>/dev/tcp/127.0.0.1/6333 && printf \"GET /readyz HTTP/1.1\\r\\nHost: localhost\\r\\nConnection: close\\r\\n\\r\\n\" >&3 && grep -q \"200 OK\" <&3'"]
      interval: 5s
      timeout: 3s
      retries: 20

  indexer:
    build: ./backend
    command: ["python", "-m", "app.indexer"]
    env_file: .env
    environment:
      QDRANT_URL: http://qdrant:6333
    depends_on:
      qdrant:
        condition: service_healthy
    restart: "no"

  backend:
    build: ./backend
    env_file: .env
    environment:
      QDRANT_URL: http://qdrant:6333
    ports:
      - "8000:8000"
    depends_on:
      indexer:
        condition: service_completed_successfully
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
      interval: 10s
      timeout: 3s
      retries: 5

volumes:
  qdrant_dev: {}
```

- [ ] **Step 8: Chạy toàn bộ stack** (lần đầu indexer embed 5.191 QA, mất vài phút)

```bash
docker compose -f docker-compose.dev.yml up -d --build
docker compose -f docker-compose.dev.yml logs -f indexer
```

Expected: log `index_progress` tăng dần, kết thúc bằng `{"event": "index_done", ..., "total": 5191, "embedded": 5191}` và container indexer thoát với mã 0. Nếu thấy `embed_retry` liên tục thì là do rate limit; indexer tự thử lại theo backoff.

- [ ] **Step 9: Kiểm tra health và việc chạy lại không embed lại**

```bash
curl -s localhost:8000/health
docker compose -f docker-compose.dev.yml up -d --force-recreate indexer
docker compose -f docker-compose.dev.yml logs indexer | tail -1
```

Expected:
- `{"status":"ok"}`.
- Lần chạy lại indexer in ra `"embedded": 0`.

- [ ] **Step 10: Tạo `README.md`** ở gốc repo

````markdown
# VietCuE Voicebot

Voice bot Android hỏi đáp văn hoá, lịch sử, pháp luật Việt Nam theo thời gian thực: `gemini-3.8-live` + RAG trên kho VietCuE (Qdrant).

- Đặc tả: [docs/superpowers/specs/2026-11-30-voicebot-design.md](docs/superpowers/specs/2026-11-30-voicebot-design.md)
- Kế hoạch: [docs/superpowers/plans/](docs/superpowers/plans/)

## Chạy backend ở máy local

```bash
cp .env.example .env        # điền GEMINI_API_KEY, APP_TOKEN
docker compose -f docker-compose.dev.yml up -d --build
curl localhost:8000/health
```

Test: `cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -e ".[dev,client]" && .venv/Scripts/python -m pytest`

Thử nói chuyện bằng mic laptop (đeo tai nghe):
`.venv/Scripts/python scripts/mic_client.py --token <APP_TOKEN>`
````

- [ ] **Step 11: Commit**

```bash
git add .env.example docker-compose.dev.yml README.md backend/Dockerfile backend/.dockerignore backend/scripts/check_gemini.py
git status --short | grep -E "^A.*\.env$" && echo "STOP: .env staged" || true
git commit -m "build: Dockerfile, dev compose, Gemini check script" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 11: Client mic trên laptop và thử end-to-end

**Files:**
- Create: `backend/scripts/mic_client.py`

- [ ] **Step 1: Tạo `backend/scripts/mic_client.py`**

```python
"""Client thử nghiệm: nói chuyện với backend bằng mic/loa của máy tính.

Đeo tai nghe khi dùng, vì client này không có khử tiếng vọng.
Chạy: .venv/Scripts/python scripts/mic_client.py --token <APP_TOKEN> [--url ws://localhost:8000/ws/voice]
"""

import argparse
import asyncio
import json
import threading

import sounddevice as sd
from websockets.asyncio.client import connect

IN_RATE = 16_000
OUT_RATE = 24_000
BLOCK = 640  # 40 ms ở 16 kHz


class Player:
    """Phát PCM 24 kHz từ bộ đệm; flush() xoá ngay khi bị ngắt lời."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self._lock = threading.Lock()
        self._stream = sd.RawOutputStream(samplerate=OUT_RATE, channels=1, dtype="int16", callback=self._callback)
        self._stream.start()

    def _callback(self, outdata, frames, time_info, status) -> None:
        size = len(outdata)
        with self._lock:
            chunk = bytes(self._buffer[:size])
            del self._buffer[:size]
        outdata[: len(chunk)] = chunk
        outdata[len(chunk) :] = b"\x00" * (size - len(chunk))

    def feed(self, data: bytes) -> None:
        with self._lock:
            self._buffer.extend(data)

    def flush(self) -> None:
        with self._lock:
            self._buffer.clear()

    def close(self) -> None:
        self._stream.stop()
        self._stream.close()


async def run(url: str, token: str) -> None:
    loop = asyncio.get_running_loop()
    mic_queue: asyncio.Queue[bytes] = asyncio.Queue()

    def on_mic(indata, frames, time_info, status) -> None:
        loop.call_soon_threadsafe(mic_queue.put_nowait, bytes(indata))

    player = Player()
    try:
        async with connect(url, additional_headers={"Authorization": f"Bearer {token}"}, max_size=None) as ws:
            with sd.RawInputStream(samplerate=IN_RATE, channels=1, dtype="int16", blocksize=BLOCK, callback=on_mic):
                print("Đã kết nối. Hãy nói... (Ctrl+C để thoát)", flush=True)

                async def send_mic() -> None:
                    while True:
                        await ws.send(await mic_queue.get())

                async def receive() -> None:
                    async for message in ws:
                        if isinstance(message, bytes):
                            player.feed(message)
                            continue
                        event = json.loads(message)
                        if event["type"] == "transcript":
                            print(f"[{event['role']}] {event['text']}", flush=True)
                        elif event["type"] == "interrupted":
                            player.flush()
                            print("[bị ngắt lời]", flush=True)
                        else:
                            print(event, flush=True)

                await asyncio.gather(send_mic(), receive())
    finally:
        player.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="ws://localhost:8000/ws/voice")
    parser.add_argument("--token", required=True)
    args = parser.parse_args()
    try:
        asyncio.run(run(args.url, args.token))
    except KeyboardInterrupt:
        print("\nĐã thoát.")
    except Exception as exc:
        print(f"Kết nối kết thúc: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Thử end-to-end** (stack từ Task 10 đang chạy, **đeo tai nghe**)

```bash
cd backend
set -a; source ../.env; set +a
PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/mic_client.py --token "$APP_TOKEN"
```

Lần lượt nói và đối chiếu với kết quả mong đợi:

| Nói | Kỳ vọng |
|---|---|
| "Xin chào" | Bot chào lại bằng tiếng Việt. Thấy `[user]`, `[bot]`, `{'type': 'state', 'value': 'speaking'}` |
| "Bánh chưng thường được làm vào dịp nào?" | Thấy `{'type': 'state', 'value': 'searching'}` trước khi bot trả lời; câu trả lời nhắc tới Tết |
| "Tòa án nào giải quyết khi người khởi kiện không cư trú ở Việt Nam?" | Có `searching`; trả lời nhắc tới TAND TP Hà Nội hoặc TP Hồ Chí Minh (khớp câu 152 trong bộ test) |
| Nói chen vào khi bot đang trả lời | Thấy `[bị ngắt lời]`, bot dừng và nghe câu mới |
| "Viết giúp tôi một đoạn code Python" | Bot từ chối lịch sự, gợi ý hỏi về Việt Nam |

- [ ] **Step 3: Kiểm tra log của backend**

```bash
cd ..
docker compose -f docker-compose.dev.yml logs backend | grep -E '"event": "(tool_call|first_audio|session_end)"'
```

Expected:
- Có dòng `tool_call` với `query` là câu hỏi đầy đủ và `hits` không rỗng cho các câu về bánh chưng và tòa án.
- Có `first_audio` kèm `latency_ms`.
- Có `session_end` khi thoát client.

Nếu một câu hỏi có trong kho mà `hits` rỗng thì ghi lại query đó: ngưỡng `SCORE_THRESHOLD=0.6` có thể quá cao và sẽ được hiệu chỉnh ở Plan 3. Muốn hạ tạm thì thêm `SCORE_THRESHOLD=0.5` vào `.env` rồi `docker compose -f docker-compose.dev.yml up -d backend`.

- [ ] **Step 4: Commit**

```bash
git add backend/scripts/mic_client.py
git commit -m "feat(backend): laptop mic client for end-to-end testing" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Kết thúc Plan 1

Backend chạy ở local, đã nói chuyện được bằng giọng qua mic laptop với RAG thật. Bước tiếp theo là viết **Plan 2 (Android app)** theo giao thức ở mục 5 của spec, dùng `ws://10.0.2.2:8000/ws/voice` với backend này.
