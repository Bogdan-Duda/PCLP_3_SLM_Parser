import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from src.engine import LlamaInferenceEngine
from src.schema import validate_raw_input
from src.storage import TelemetryStorage


class TelemetryController:
    """Mediates between the Tkinter GUI, local llama-server engine, and SQLite storage."""

    def __init__(
        self,
        engine: Optional[LlamaInferenceEngine] = None,
        storage: Optional[TelemetryStorage] = None,
    ) -> None:
        self.engine = engine if engine is not None else LlamaInferenceEngine()
        self.storage = storage if storage is not None else TelemetryStorage()

    def parse_and_save(self, raw_dump: str, command_hint: str = "auto") -> Dict[str, Any]:
        cleaned_dump = validate_raw_input(raw_dump)

        start = time.perf_counter()
        parsed_payload = self.engine.parse_telemetry(cleaned_dump, command_hint=command_hint)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        command = parsed_payload.get("command", "unknown")
        target = parsed_payload.get("target", "unknown")
        status = parsed_payload.get("status", "ok")

        record_id = self.storage.save_run(
            timestamp=timestamp,
            command=command,
            target=target,
            status=status,
            latency_ms=latency_ms,
            raw_input=cleaned_dump,
            payload=parsed_payload,
        )

        return {
            "id": record_id,
            "timestamp": timestamp,
            "command": command,
            "target": target,
            "status": status,
            "latency_ms": latency_ms,
            "payload": parsed_payload,
        }

    def get_history(self, filter_text: str = "") -> List[Dict[str, Any]]:
        return self.storage.list_runs(filter_text)

    def shutdown(self) -> None:
        self.engine.stop_server()
