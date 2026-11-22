import json
import time
from datetime import datetime
from typing import Any, Dict, List


class TelemetryController:
    """Decoupled application controller mediating between GUI, SLM engine, and storage."""

    def __init__(self) -> None:
        self._history: List[Dict[str, Any]] = []

    def parse_and_save(self, raw_dump: str, command_hint: str = "auto") -> Dict[str, Any]:
        if not raw_dump or not raw_dump.strip():
            raise ValueError("Input dump cannot be empty.")
        if len(raw_dump) > 16000:
            raise ValueError("Input dump exceeds maximum 16 KB context limit.")

        start = time.perf_counter()
        # Temporary deterministic stub — will be replaced by llama-server HTTP client
        parsed_payload = {
            "command": command_hint if command_hint != "auto" else "traceroute",
            "target": "142.250.180.206",
            "status": "parsed_stub",
            "entries": [
                {"index": 1, "host": "gateway", "ip": "192.168.1.1", "metric": "1.12 ms"},
                {"index": 2, "host": "142.250.180.206", "ip": "142.250.180.206", "metric": "12.45 ms"},
            ],
        }
        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        record = {
            "id": len(self._history) + 1,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "command": parsed_payload["command"],
            "latency_ms": latency_ms,
            "payload": parsed_payload,
        }
        self._history.insert(0, record)
        return record

    def get_history(self, filter_text: str = "") -> List[Dict[str, Any]]:
        query = filter_text.strip().lower()
        if not query:
            return list(self._history)
        return [
            r for r in self._history
            if query in r["command"].lower() or query in json.dumps(r["payload"]).lower()
        ]
