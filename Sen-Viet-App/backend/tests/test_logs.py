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
