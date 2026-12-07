import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from src.collector import LiveCommandCollector
from src.engine import LlamaInferenceEngine
from src.interpreter import interpret_telemetry
from src.schema import validate_raw_input
from src.storage import TelemetryStorage


class TelemetryController:
    """Mediates between the Tkinter GUI, live OS collector, llama-server engine, and SQLite storage."""

    def __init__(
        self,
        engine: Optional[LlamaInferenceEngine] = None,
        storage: Optional[TelemetryStorage] = None,
        collector: Optional[LiveCommandCollector] = None,
    ) -> None:
        self.engine = engine if engine is not None else LlamaInferenceEngine()
        self.storage = storage if storage is not None else TelemetryStorage()
        self.collector = collector if collector is not None else LiveCommandCollector()

    def capture_live_command(
        self, command_name: str, target: str = "1.1.1.1"
    ) -> Tuple[str, Dict[str, Any]]:
        return self.collector.run_command(command_name, target=target)

    def parse_and_save(self, raw_dump: str, command_hint: str = "auto") -> Dict[str, Any]:
        cleaned_dump = validate_raw_input(raw_dump)

        start = time.perf_counter()
        result = self.engine.parse_telemetry(cleaned_dump, command_hint=command_hint)
        if isinstance(result, tuple):
            parsed_payload, slm_stats = result
        else:
            parsed_payload = result
            slm_stats = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "tokens_per_sec": 0.0,
                "raw_slm_output": "",
            }
        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        command = parsed_payload.get("command", "unknown")
        target = parsed_payload.get("target", "unknown")
        status = parsed_payload.get("status", "ok")
        summary = interpret_telemetry(parsed_payload)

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
            "summary": summary,
            "slm_stats": slm_stats,
        }

    def get_history(self, filter_text: str = "") -> List[Dict[str, Any]]:
        runs = self.storage.list_runs(filter_text)
        for r in runs:
            r["summary"] = interpret_telemetry(r["payload"])
        return runs

    def shutdown(self) -> None:
        self.engine.stop_server()
