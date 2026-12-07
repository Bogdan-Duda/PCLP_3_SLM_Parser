from typing import Any, Dict, List


def interpret_telemetry(payload: Dict[str, Any]) -> str:
    """Generates a deterministic, plain-English diagnostic summary from structured telemetry."""
    command = str(payload.get("command", "unknown")).lower()
    target = str(payload.get("target", "unknown"))
    status = str(payload.get("status", "unknown")).lower()
    entries: List[Dict[str, Any]] = payload.get("entries", [])

    if not entries:
        return (
            f"Diagnostic Summary ({command.upper()} -> {target}): "
            f"No active hosts, interfaces, or sockets were extracted (status: {status.upper()})."
        )

    if command == "ping":
        ips = sorted({str(e.get("ip", "unknown")) for e in entries if e.get("ip") not in ("", "unknown", "none")})
        ip_str = ", ".join(ips) if ips else target
        latencies = [str(e.get("metric", "")) for e in entries if e.get("metric")]
        sample_lat = latencies[0] if latencies else "N/A"
        if status == "unreachable":
            return f"PING Result: Target '{target}' is UNREACHABLE. Zero valid echo replies were received."
        return (
            f"PING Result: Host '{target}' ({ip_str}) is ONLINE and reachable. "
            f"Captured {len(entries)} reply packet(s) with response latency around {sample_lat}."
        )

    if command == "traceroute":
        hops = len(entries)
        last_hop = entries[-1]
        last_ip = last_hop.get("ip", "unknown")
        last_lat = last_hop.get("metric", "N/A")
        return (
            f"TRACEROUTE Result: Traced {hops} network hop(s) toward '{target}'. "
            f"The path reached node {last_ip} in {last_lat} (route status: {status.upper()})."
        )

    if command == "ifconfig":
        active_devs = []
        inactive_devs = []
        for e in entries:
            dev = str(e.get("host", "unknown"))
            ip = str(e.get("ip", "none"))
            metric = str(e.get("metric", "")).upper()
            label = f"{dev} ({ip})" if ip not in ("", "none", "unknown") else dev
            if "DOWN" in metric or ip in ("", "none", "unknown"):
                inactive_devs.append(label)
            else:
                active_devs.append(label)

        parts = [f"INTERFACE Audit: Detected {len(entries)} network adapter(s)."]
        if active_devs:
            parts.append(f"ACTIVE / ONLINE: {', '.join(active_devs)}.")
        if inactive_devs:
            parts.append(f"INACTIVE / NO IP: {', '.join(inactive_devs)}.")
        return " ".join(parts)

    if command == "ss":
        sockets = [
            f"{e.get('host', 'proc')} @ {e.get('ip', '*')} ({e.get('metric', 'OPEN')})"
            for e in entries[:4]
        ]
        extra = f" (+{len(entries) - 4} more)" if len(entries) > 4 else ""
        return (
            f"SOCKET Audit: Found {len(entries)} active network connection(s)/listener(s): "
            f"{'; '.join(sockets)}{extra}."
        )

    return (
        f"Telemetry Summary ({command.upper()}): Extracted {len(entries)} structured record(s) "
        f"for target '{target}' (overall status: {status.upper()})."
    )
