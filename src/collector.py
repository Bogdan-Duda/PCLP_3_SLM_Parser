import re
import shutil
import subprocess
import time
from typing import Dict, Tuple

SAFE_TARGET_RE = re.compile(r"^[a-zA-Z0-9.\-:]+$")


class LiveCommandCollector:
    """Executes allow-listed, read-only OS network diagnostic commands safely."""

    SUPPORTED_COMMANDS = ("ping", "traceroute", "ifconfig", "ss")

    def run_command(self, command_name: str, target: str = "1.1.1.1") -> Tuple[str, Dict[str, str | float | int]]:
        if command_name not in self.SUPPORTED_COMMANDS:
            raise ValueError(f"Unsupported command '{command_name}'. Allowed: {self.SUPPORTED_COMMANDS}")

        clean_target = target.strip() or "1.1.1.1"
        if not SAFE_TARGET_RE.match(clean_target):
            raise ValueError("Invalid target host/IP format. Use alphanumeric characters, dots, colons, or hyphens.")

        cmd = self._build_argv(command_name, clean_target)
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=12.0,
                check=False,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(f"System utility '{cmd[0]}' is not installed on this host.") from exc
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(f"Command '{' '.join(cmd)}' timed out after 12s.") from exc

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        combined_output = (proc.stdout or "") + (f"\n[STDERR]\n{proc.stderr}" if proc.stderr.strip() else "")
        if not combined_output.strip():
            combined_output = f"(No output returned by {' '.join(cmd)})"

        meta = {
            "executed_argv": " ".join(cmd),
            "exit_code": proc.returncode,
            "capture_ms": elapsed_ms,
        }
        return combined_output.strip(), meta

    def _build_argv(self, command_name: str, target: str) -> list[str]:
        if command_name == "ping":
            return ["ping", "-c", "3", "-W", "2", target]

        if command_name == "traceroute":
            if shutil.which("traceroute"):
                return ["traceroute", "-n", "-m", "6", "-w", "1", target]
            if shutil.which("tracepath"):
                return ["tracepath", "-n", "-m", "6", target]
            raise RuntimeError("Neither 'traceroute' nor 'tracepath' is installed (install via: sudo apt install traceroute).")

        if command_name == "ifconfig":
            if shutil.which("ifconfig"):
                return ["ifconfig"]
            if shutil.which("ip"):
                return ["ip", "addr"]
            raise RuntimeError("Neither 'ifconfig' nor 'ip' is available on this system.")

        if command_name == "ss":
            if shutil.which("ss"):
                return ["ss", "-tunap"]
            if shutil.which("netstat"):
                return ["netstat", "-tunap"]
            raise RuntimeError("Neither 'ss' nor 'netstat' is available on this system.")

        raise ValueError(f"Unhandled command: {command_name}")
