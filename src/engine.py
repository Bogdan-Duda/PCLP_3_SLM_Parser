import atexit
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Optional

import requests

from src.schema import TELEMETRY_JSON_SCHEMA, validate_parsed_payload

SYSTEM_PROMPT = (
    "You are a deterministic network telemetry parser. Extract structured data from raw CLI output "
    "(traceroute, ping, ifconfig, or ss). Populate 'entries' with each hop, packet reply, interface, or socket: "
    "'index' (1-based integer), 'host' (hostname or interface name, or 'unknown'), "
    "'ip' (IPv4/IPv6 address, or 'unknown'), and 'metric' (latency in ms, interface state, or port/state)."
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
        ctx_size: int = 1024,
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

    def parse_telemetry(self, raw_dump: str, command_hint: str = "auto") -> Dict[str, Any]:
        hint_prefix = "" if command_hint == "auto" else f"Command type hint: {command_hint}\n"
        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"{hint_prefix}Raw CLI output:\n{raw_dump}"},
            ],
            "temperature": 0.0,
            "max_tokens": 512,
            "response_format": {
                "type": "json_schema",
                "json_schema": TELEMETRY_JSON_SCHEMA,
            },
        }

        try:
            response = requests.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                timeout=45.0,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ConnectionError(f"Failed communicating with local llama-server: {exc}") from exc

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise ValueError(f"Malformed response envelope from llama-server: {exc}") from exc

        if command_hint != "auto" and parsed.get("command") == "unknown":
            parsed["command"] = command_hint

        return validate_parsed_payload(parsed)
