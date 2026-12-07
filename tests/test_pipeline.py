import json
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.collector import LiveCommandCollector
from src.controller import TelemetryController
from src.engine import LlamaInferenceEngine
from src.schema import MAX_DUMP_CHARS, validate_parsed_payload, validate_raw_input
from src.storage import TelemetryStorage


def test_validate_raw_input_rejects_empty_and_oversized() -> None:
    with pytest.raises(ValueError):
        validate_raw_input("   \n\t  ")
    with pytest.raises(ValueError):
        validate_raw_input("x" * (MAX_DUMP_CHARS + 1))
    assert validate_raw_input("  ping 8.8.8.8  ") == "ping 8.8.8.8"


def test_validate_parsed_payload_enforces_schema_keys() -> None:
    valid = {
        "command": "ping",
        "target": "8.8.8.8",
        "status": "ok",
        "entries": [{"index": 1, "host": "dns.google", "ip": "8.8.8.8", "metric": "9.4 ms"}],
    }
    assert validate_parsed_payload(valid) == valid

    with pytest.raises(ValueError):
        validate_parsed_payload({"command": "ping"})


def test_live_collector_blocks_command_and_target_injection() -> None:
    collector = LiveCommandCollector()
    with pytest.raises(ValueError):
        collector.run_command("rm -rf", "1.1.1.1")
    with pytest.raises(ValueError):
        collector.run_command("ping", "1.1.1.1; cat /etc/passwd")


@patch("src.collector.subprocess.run")
def test_live_collector_executes_ping_cleanly(mock_run) -> None:
    mock_run.return_value = MagicMock(
        stdout="64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=8.1 ms\n",
        stderr="",
        returncode=0,
    )
    collector = LiveCommandCollector()
    out, meta = collector.run_command("ping", "1.1.1.1")
    assert "64 bytes from 1.1.1.1" in out
    assert meta["exit_code"] == 0
    assert meta["executed_argv"] == "ping -c 3 -W 2 1.1.1.1"


def test_sqlite_storage_save_list_and_filter(tmp_path) -> None:
    db_file = tmp_path / "test_telemetry.db"
    storage = TelemetryStorage(str(db_file))

    payload_1 = {
        "command": "traceroute",
        "target": "1.1.1.1",
        "status": "ok",
        "entries": [{"index": 1, "host": "gw", "ip": "192.168.1.1", "metric": "1.1 ms"}],
    }
    payload_2 = {
        "command": "ping",
        "target": "8.8.8.8",
        "status": "ok",
        "entries": [{"index": 1, "host": "google", "ip": "8.8.8.8", "metric": "10.2 ms"}],
    }

    id1 = storage.save_run("2026-12-07 16:00:00", "traceroute", "1.1.1.1", "ok", 140.5, "raw1", payload_1)
    id2 = storage.save_run("2026-12-07 16:01:00", "ping", "8.8.8.8", "ok", 95.0, "raw2", payload_2)

    assert id1 == 1
    assert id2 == 2
    assert len(storage.list_runs()) == 2
    filtered = storage.list_runs("8.8.8.8")
    assert len(filtered) == 1
    assert filtered[0]["command"] == "ping"


@patch("src.engine.requests.post")
def test_engine_parses_valid_llama_server_response(mock_post) -> None:
    engine = LlamaInferenceEngine(auto_start=False)
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "command": "ping",
                            "target": "1.1.1.1",
                            "status": "ok",
                            "entries": [
                                {"index": 1, "host": "one.one.one.one", "ip": "1.1.1.1", "metric": "7.2 ms"}
                            ],
                        }
                    )
                }
            }
        ],
        "usage": {"prompt_tokens": 110, "completion_tokens": 42},
        "timings": {"predicted_per_second": 64.5},
    }
    mock_post.return_value = mock_resp

    result, stats = engine.parse_telemetry("64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=7.2 ms")
    assert result["command"] == "ping"
    assert result["entries"][0]["ip"] == "1.1.1.1"
    assert stats["tokens_per_sec"] == 64.5


@patch("src.engine.requests.post")
def test_engine_raises_connection_error_on_server_failure(mock_post) -> None:
    engine = LlamaInferenceEngine(auto_start=False)
    mock_post.side_effect = requests.RequestException("Connection refused")

    with pytest.raises(ConnectionError):
        engine.parse_telemetry("ping 127.0.0.1")


def test_controller_end_to_end_with_mock_engine(tmp_path) -> None:
    mock_engine = MagicMock()
    mock_engine.parse_telemetry.return_value = (
        {
            "command": "ifconfig",
            "target": "eth0",
            "status": "ok",
            "entries": [{"index": 1, "host": "eth0", "ip": "192.168.1.42", "metric": "UP"}],
        },
        {"prompt_tokens": 90, "completion_tokens": 35, "tokens_per_sec": 58.2, "raw_slm_output": "{}"},
    )
    storage = TelemetryStorage(str(tmp_path / "e2e.db"))
    controller = TelemetryController(engine=mock_engine, storage=storage)

    record = controller.parse_and_save("eth0: flags=4163<UP,BROADCAST,RUNNING> inet 192.168.1.42")
    assert record["id"] == 1
    assert record["command"] == "ifconfig"
    assert len(controller.get_history("eth0")) == 1


def test_interpret_telemetry_generates_plain_english_summary() -> None:
    from src.interpreter import interpret_telemetry

    msg = interpret_telemetry(
        {
            "command": "ifconfig",
            "target": "local",
            "status": "ok",
            "entries": [
                {"index": 1, "host": "eth0", "ip": "172.24.112.15", "metric": "UP"},
                {"index": 2, "host": "lo", "ip": "127.0.0.1", "metric": "UP"},
            ],
        }
    )
    assert "INTERFACE Audit" in msg
    assert "eth0 (172.24.112.15)" in msg
