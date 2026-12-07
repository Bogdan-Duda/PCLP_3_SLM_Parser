from typing import Any, Dict

MAX_DUMP_CHARS = 8000

TELEMETRY_JSON_SCHEMA: Dict[str, Any] = {
    "name": "network_telemetry",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "enum": ["traceroute", "ping", "ifconfig", "ss", "unknown"],
            },
            "target": {"type": "string", "maxLength": 64},
            "status": {
                "type": "string",
                "enum": ["ok", "degraded", "unreachable"],
            },
            "entries": {
                "type": "array",
                "maxItems": 20,
                "items": {
                    "type": "object",
                    "properties": {
                        "index": {"type": "integer"},
                        "host": {"type": "string", "maxLength": 48},
                        "ip": {"type": "string", "maxLength": 48},
                        "metric": {"type": "string", "maxLength": 32},
                    },
                    "required": ["index", "host", "ip", "metric"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["command", "target", "status", "entries"],
        "additionalProperties": False,
    },
}


def validate_raw_input(raw_dump: str) -> str:
    if not isinstance(raw_dump, str) or not raw_dump.strip():
        raise ValueError("Input telemetry dump cannot be empty.")
    cleaned = raw_dump.strip()
    if len(cleaned) > MAX_DUMP_CHARS:
        raise ValueError(f"Input exceeds maximum {MAX_DUMP_CHARS} character context limit.")
    return cleaned


def validate_parsed_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    required_keys = {"command", "target", "status", "entries"}
    if not isinstance(payload, dict) or not required_keys.issubset(payload.keys()):
        raise ValueError("SLM output missing required schema keys.")
    if not isinstance(payload["entries"], list):
        raise ValueError("SLM output 'entries' must be a list.")
    return payload
