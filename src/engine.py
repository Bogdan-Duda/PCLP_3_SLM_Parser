import atexit
import json
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests

from src.schema import TELEMETRY_JSON_SCHEMA, validate_parsed_payload

SYSTEM_PROMPT = (
    "You are a concise network telemetry parser. Convert raw CLI output (ping, traceroute, ifconfig, ip addr, ss) "
    "into compact JSON. Rules:\n"
    "- 'command': one of traceroute, ping, ifconfig, ss, unknown.\n"
    "- 'target': primary target IP/host or 'local'.\n"
    "- 'status': ok, degraded, or unreachable.\n"
    "- 'entries': array of objects with 'index' (1, 2...), 'host' (short hostname or interface name like eth0/lo), "
    "'ip' (single IPv4 address or 'none'), and 'metric' (short value like '12.4 ms', 'UP', or 'LISTEN')."
)


class LlamaInferenceEngine:
    """Manages a local llama-server subprocess and grammar-masked HTTP extraction."""

    def __init__(
        self,
        server_bin: str = "bin/llama-server",
        model_path: str = "models/smollm-135m-instruct-add-basics-q8_0.gguf",
        host: str = "127.0.0.1",
        port: int = 9931,
        threads: int = 2,
        ctx_size: int = 4096,
        auto_start: bool = True,
    ) -> None:
        self.server_bin = Path(server_bin)
        self.model_path = Path(model_path)
        self.host = host
        self.port = port
        self.threads = threads
        self.ctx_size = ctx_size
        self.base_url = f"http://{self.host}:{self.port}"
        self._process: Optional[subprocess.Popen] = None

        if auto_start:
            self.start_server()
            atexit.register(self.stop_server)

    def start_server(self, timeout_sec: float = 25.0) -> None:
        if self.is_healthy():
            return
        if not self.server_bin.is_file():
            raise FileNotFoundError(f"llama-server binary not found at: {self.server_bin}")
        if not self.model_path.is_file():
            raise FileNotFoundError(f"GGUF model weights not found at: {self.model_path}")

        cmd = [
            str(self.server_bin),
            "-m",
            str(self.model_path),
            "--host",
            self.host,
            "--port",
            str(self.port),
            "-t",
            str(self.threads),
            "-c",
            str(self.ctx_size),
        ]
        self._process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                raise RuntimeError(f"llama-server exited prematurely with code {self._process.returncode}")
            if self.is_healthy():
                return
            time.sleep(0.25)

        self.stop_server()
        raise TimeoutError(f"llama-server failed to become ready within {timeout_sec}s.")

    def stop_server(self) -> None:
        if self._process and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                self._process.kill()
        self._process = None

    def is_healthy(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/health", timeout=1.0)
            return resp.status_code == 200
        except requests.RequestException:
            return False

    def parse_telemetry(
        self, raw_dump: str, command_hint: str = "auto"
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        hint_prefix = "" if command_hint == "auto" else f"Command type: {command_hint}\n"
        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"{hint_prefix}Raw CLI output:\n{raw_dump}"},
            ],
            "temperature": 0.0,
            "repeat_penalty": 1.1,
            "max_tokens": 1536,
            "response_format": {
                "type": "json_schema",
                "json_schema": TELEMETRY_JSON_SCHEMA,
            },
        }

        try:
            response = requests.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                timeout=60.0,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ConnectionError(f"Failed communicating with local llama-server: {exc}") from exc

        data = response.json()
        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
            finish_reason = choice.get("finish_reason", "stop")
            if finish_reason == "length":
                raise ValueError("SLM output hit max_tokens limit before closing JSON object.")
            parsed = json.loads(content)
        except ValueError:
            raise
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise ValueError(f"Malformed response envelope from llama-server: {exc}") from exc

        if command_hint != "auto" and parsed.get("command") == "unknown":
            parsed["command"] = command_hint

        usage = data.get("usage", {})
        timings = data.get("timings", {})
        stats = {
            "prompt_tokens": usage.get("prompt_tokens", timings.get("prompt_n", 0)),
            "completion_tokens": usage.get("completion_tokens", timings.get("predicted_n", 0)),
            "tokens_per_sec": round(float(timings.get("predicted_per_second", 0.0)), 2),
            "raw_slm_output": content,
        }

        return validate_parsed_payload(parsed), stats
