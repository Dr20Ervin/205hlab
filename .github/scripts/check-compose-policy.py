#!/usr/bin/env python3
"""
Enforces 205hlab Docker Compose security and configuration policies across all
active stacks under compose/ (excluding archived/**).

Rules enforced per service:
  1. Pinned image tag (no :latest or untagged images unless allowlisted).
  2. security_opt includes 'no-new-privileges:true' (unless allowlisted).
  3. deploy.resources.limits is defined (unless allowlisted).
  4. Any /var/run/docker.sock mount is read-only (:ro or read_only: true).
  5. Every ${VAR} referenced in compose.yaml is documented in example.env.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml

COMPOSE_ROOT = Path("compose")

# Explicit allowlists for intentional exceptions and tracked baseline gaps.
# New services or stacks added without complying will still fail CI.
# Format: ("stack_name", "service_name"): "reason"
ALLOW_LATEST_IMAGE: dict[tuple[str, str], str] = {
    ("changedetection", "changedetection"): "Tracked baseline: rolling :latest tag",
    ("changedetection", "playwright-chrome"): "Tracked baseline: rolling :latest tag",
    ("downloaderr", "qbittorrent"): "Tracked baseline: rolling :latest tag",
    ("downloaderr", "metube"): "Tracked baseline: rolling :latest tag",
    ("downloaderr", "qui"): "Tracked baseline: rolling :latest tag",
    ("jelly", "jellyfin"): "Tracked baseline: rolling :latest tag",
    ("jelly", "seerr"): "Tracked baseline: rolling :latest tag",
    ("kavita", "kavita"): "Tracked baseline: rolling :latest tag",
    (
        "kavita",
        "metakavita",
    ): "Intentional exception: non-critical companion using rolling :latest tag",
    ("mealie", "mealie"): "Tracked baseline: rolling :latest tag",
    ("network-mon", "speedtest-tracker"): "Tracked baseline: rolling :latest tag",
    ("network-mon", "openspeedtest"): "Tracked baseline: rolling :latest tag",
    ("network-mon", "myip"): "Tracked baseline: rolling :latest tag",
    ("paperless", "webserver"): "Tracked baseline: rolling :latest tag",
    ("postgres", "adminer"): "Tracked baseline: rolling :latest tag",
    ("prom-exporters", "cadvisor"): "Tracked baseline: rolling :latest tag",
    ("prom-exporters", "technitium_exporter"): "Tracked baseline: rolling :latest tag",
    ("prom-exporters", "postgres-exporter"): "Tracked baseline: rolling :latest tag",
    ("prom-exporters", "zfs-exporter"): "Tracked baseline: rolling :latest tag",
    ("prom-exporters", "smartctl-exporter"): "Tracked baseline: rolling :latest tag",
    ("reactive-resume", "reactive-resume"): "Tracked baseline: rolling :latest tag",
    ("searxng", "searxng"): "Tracked baseline: rolling :latest tag",
    ("servarr", "prowlarr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "byparr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "bazarr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "radarr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "sonarr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "lidarr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "chaptarr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "profilarr"): "Tracked baseline: rolling :latest tag",
    ("servarr", "parser"): "Tracked baseline: rolling :latest tag",
    ("tracearr", "tracearr"): "Tracked baseline: rolling :latest tag",
    ("umami", "umami"): "Tracked baseline: rolling :latest tag",
    ("vikunja", "vikunja"): "Tracked baseline: rolling :latest tag",
    ("web-tools", "it-tools"): "Tracked baseline: rolling :latest tag",
    ("web-tools", "omni-tools"): "Tracked baseline: rolling :latest tag",
    ("web-tools", "drawio"): "Tracked baseline: rolling :latest tag",
    ("web-tools", "bentopdf"): "Tracked baseline: rolling :latest tag",
    ("whoami", "whoami"): "Tracked baseline: rolling :latest tag",
    ("wyoming", "wyoming-whisper"): "Tracked baseline: rolling :latest tag",
    ("wyoming", "wyoming-piper"): "Tracked baseline: rolling :latest tag",
    ("wyoming", "wyoming-openwakeword"): "Tracked baseline: rolling :latest tag",
}

ALLOW_NO_NEW_PRIVS_MISSING: dict[tuple[str, str], str] = {
    ("authentik", "server"): "Tracked baseline: pending hardening pass",
    ("authentik", "worker"): "Tracked baseline: pending hardening pass",
    ("changedetection", "changedetection"): "Tracked baseline: pending hardening pass",
    (
        "changedetection",
        "playwright-chrome",
    ): "Tracked baseline: pending hardening pass",
    ("databasus", "databasus"): "Tracked baseline: pending hardening pass",
    ("databasus", "databasus-verifier"): "Tracked baseline: pending hardening pass",
    (
        "downloaderr",
        "gluetun",
    ): "Intentional exception: VPN network namespace requires NET_ADMIN",
    ("downloaderr", "qbittorrent"): "Tracked baseline: pending hardening pass",
    ("downloaderr", "metube"): "Tracked baseline: pending hardening pass",
    ("downloaderr", "qui"): "Tracked baseline: pending hardening pass",
    ("freshrss", "freshrss"): "Tracked baseline: pending hardening pass",
    ("grafana", "grafana"): "Tracked baseline: pending hardening pass",
    ("jelly", "jellyfin"): "Tracked baseline: pending hardening pass",
    ("jelly", "seerr"): "Tracked baseline: pending hardening pass",
    ("kavita", "kavita"): "Tracked baseline: pending hardening pass",
    ("mealie", "mealie"): "Tracked baseline: pending hardening pass",
    ("network-mon", "speedtest-tracker"): "Tracked baseline: pending hardening pass",
    ("network-mon", "openspeedtest"): "Tracked baseline: pending hardening pass",
    ("network-mon", "myip"): "Tracked baseline: pending hardening pass",
    ("paperless", "broker"): "Tracked baseline: pending hardening pass",
    ("paperless", "gotenberg"): "Tracked baseline: pending hardening pass",
    ("paperless", "tika"): "Tracked baseline: pending hardening pass",
    ("paperless", "webserver"): "Tracked baseline: pending hardening pass",
    ("postgres", "postgres"): "Tracked baseline: pending hardening pass",
    ("postgres", "adminer"): "Tracked baseline: pending hardening pass",
    (
        "prom-exporters",
        "node-exporter",
    ): "Intentional exception: host hardware/proc metrics",
    (
        "prom-exporters",
        "cadvisor",
    ): "Intentional exception: host cgroup/container metrics",
    (
        "prom-exporters",
        "technitium_exporter",
    ): "Tracked baseline: pending hardening pass",
    ("prom-exporters", "postgres-exporter"): "Tracked baseline: pending hardening pass",
    ("prom-exporters", "zfs-exporter"): "Tracked baseline: pending hardening pass",
    (
        "prom-exporters",
        "smartctl-exporter",
    ): "Intentional exception: requires SYS_RAWIO for SMART disk access",
    ("reactive-resume", "valkey"): "Tracked baseline: pending hardening pass",
    ("reactive-resume", "reactive-resume"): "Tracked baseline: pending hardening pass",
    (
        "searxng",
        "gluetun-search",
    ): "Intentional exception: VPN network namespace requires NET_ADMIN",
    ("searxng", "valkey"): "Tracked baseline: pending hardening pass",
    ("searxng", "searxng"): "Tracked baseline: pending hardening pass",
    ("servarr", "prowlarr"): "Tracked baseline: pending hardening pass",
    ("servarr", "byparr"): "Tracked baseline: pending hardening pass",
    ("servarr", "bazarr"): "Tracked baseline: pending hardening pass",
    ("servarr", "radarr"): "Tracked baseline: pending hardening pass",
    ("servarr", "sonarr"): "Tracked baseline: pending hardening pass",
    ("servarr", "lidarr"): "Tracked baseline: pending hardening pass",
    ("servarr", "chaptarr"): "Tracked baseline: pending hardening pass",
    ("servarr", "profilarr"): "Tracked baseline: pending hardening pass",
    ("servarr", "parser"): "Tracked baseline: pending hardening pass",
    ("technitium", "technitium"): "Tracked baseline: pending hardening pass",
    ("tracearr", "tracearr-valkey"): "Tracked baseline: pending hardening pass",
    ("tracearr", "tracearr-db"): "Tracked baseline: pending hardening pass",
    ("tracearr", "tracearr"): "Tracked baseline: pending hardening pass",
    ("vikunja", "vikunja"): "Tracked baseline: pending hardening pass",
}

ALLOW_MISSING_RESOURCE_LIMITS: dict[tuple[str, str], str] = {}

ALLOW_DOCKER_SOCK_RW: dict[tuple[str, str], str] = {
    (
        "databasus",
        "databasus-verifier",
    ): "Intentional exception: spawns ephemeral PostgreSQL restore-verification containers",
}

ALLOW_MISSING_ENV_VARS: dict[str, set[str]] = {
    "mealie": {
        "ALLOW_PASSWORD_LOGIN",
        "ALLOW_SIGNUP",
        "OIDC_AUTH_ENABLED",
        "OIDC_AUTO_REDIRECT",
        "OIDC_REMEMBER_ME",
        "OIDC_REQUIRES_EMAIL_VERIFICATION",
    },
    "prom-exporters": {
        "TECHNITIUM_BASE_URL",
        "TECHNITIUM_NODES",
        "TECHNITIUM_STATS_RANGE",
        "TECHNITIUM_TOP_LIMIT",
        "TECHNITIUM_VERIFY_SSL",
    },
    "servarr": {"LOG_LEVEL"},
}

# Matches ${VAR}, ${VAR:-default}, ${VAR:?err}, etc., skipping escaped $${VAR}.
ENV_VAR_RE = re.compile(r"(?<!\$)\$\{([A-Za-z_][A-Za-z0-9_]*)(?:[:?\-+][^}]*)?\}")


def load_env_keys(example_env_path: Path) -> set[str]:
    """Return all variable names defined (or commented as KEY=) in example.env."""
    keys: set[str] = set()
    if not example_env_path.is_file():
        return keys
    for raw_line in example_env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            # Allow documented optional keys like `# OPTIONAL_VAR=foo`
            candidate = line.lstrip("#").strip()
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", candidate):
                keys.add(candidate.split("=", 1)[0].strip())
            continue
        if "=" in line:
            keys.add(line.split("=", 1)[0].strip())
    return keys


def is_docker_sock_ro(vol: Any) -> tuple[bool, bool]:
    """Return (mounts_docker_sock, is_read_only)."""
    if isinstance(vol, str):
        parts = vol.split(":")
        source = parts[0].strip()
        if source != "/var/run/docker.sock":
            return False, True
        if len(parts) >= 3:
            opts = {o.strip() for o in parts[2].split(",")}
            return True, "ro" in opts
        return True, False

    if isinstance(vol, dict):
        if vol.get("source") != "/var/run/docker.sock":
            return False, True
        return True, bool(vol.get("read_only", False))

    return False, True


def has_no_new_privileges(service_cfg: dict[str, Any]) -> bool:
    sec_opts = service_cfg.get("security_opt") or []
    if not isinstance(sec_opts, list):
        return False
    normalized = {str(opt).strip().lower().replace("=", ":") for opt in sec_opts}
    return "no-new-privileges:true" in normalized


def is_unpinned_image(image: str) -> bool:
    # Ignore pure env-var image refs if not literally ending in :latest
    # Handle digests (@sha256:...) as pinned.
    if "@sha256:" in image:
        return False
    # Strip registry port before checking tag colon
    last_slash = image.rfind("/")
    tail = image[last_slash + 1 :]
    if ":" not in tail:
        return True
    tag = tail.rsplit(":", 1)[1]
    return tag == "latest" or tag == ""


def check_stack(stack_dir: Path) -> list[str]:
    stack_name = stack_dir.name
    compose_file = stack_dir / "compose.yaml"
    if not compose_file.is_file():
        compose_file = stack_dir / "compose.yml"
    if not compose_file.is_file():
        return []

    raw_text = compose_file.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_text) or {}
    services = data.get("services") or {}
    violations: list[str] = []

    for svc_name, svc_cfg in services.items():
        if not isinstance(svc_cfg, dict):
            continue
        key = (stack_name, svc_name)

        # 1. Pinned image tag
        image = svc_cfg.get("image")
        if isinstance(image, str) and is_unpinned_image(image):
            if key not in ALLOW_LATEST_IMAGE:
                violations.append(
                    f"[{compose_file.as_posix()}] service '{svc_name}': unpinned image '{image}'"
                )

        # 2. no-new-privileges:true
        if not has_no_new_privileges(svc_cfg):
            if key not in ALLOW_NO_NEW_PRIVS_MISSING:
                violations.append(
                    f"[{compose_file.as_posix()}] service '{svc_name}': missing 'security_opt: [no-new-privileges:true]'"
                )

        # 3. deploy.resources.limits
        limits = svc_cfg.get("deploy", {}).get("resources", {}).get("limits")
        if not isinstance(limits, dict) or not limits:
            if key not in ALLOW_MISSING_RESOURCE_LIMITS:
                violations.append(
                    f"[{compose_file.as_posix()}] service '{svc_name}': missing 'deploy.resources.limits'"
                )

        # 4. /var/run/docker.sock must be :ro
        for vol in svc_cfg.get("volumes") or []:
            mounts_sock, is_ro = is_docker_sock_ro(vol)
            if mounts_sock and not is_ro and key not in ALLOW_DOCKER_SOCK_RW:
                violations.append(
                    f"[{compose_file.as_posix()}] service '{svc_name}': /var/run/docker.sock must be mounted read-only (:ro)"
                )

    # 5. example.env parity
    referenced_vars = set(ENV_VAR_RE.findall(raw_text))
    if referenced_vars:
        example_env = stack_dir / "example.env"
        if not example_env.is_file():
            violations.append(
                f"[{compose_file.as_posix()}]: references env vars {sorted(referenced_vars)} but 'example.env' is missing"
            )
        else:
            defined_vars = load_env_keys(example_env)
            allow_vars = ALLOW_MISSING_ENV_VARS.get(stack_name, set())
            missing_vars = sorted(referenced_vars - defined_vars - allow_vars)
            if missing_vars:
                violations.append(
                    f"[{compose_file.as_posix()}]: env vars {missing_vars} not documented in '{example_env.as_posix()}'"
                )

    return violations


def main() -> int:
    if not COMPOSE_ROOT.is_dir():
        print(f"Error: '{COMPOSE_ROOT}' directory not found.", file=sys.stderr)
        return 1

    stack_dirs = sorted(
        d for d in COMPOSE_ROOT.iterdir() if d.is_dir() and d.name != "archived"
    )

    all_violations: list[str] = []
    checked_stacks = 0

    for stack_dir in stack_dirs:
        if (stack_dir / "compose.yaml").is_file() or (
            stack_dir / "compose.yml"
        ).is_file():
            checked_stacks += 1
            all_violations.extend(check_stack(stack_dir))

    print(f"Checked {checked_stacks} active compose stack(s) under {COMPOSE_ROOT}/.")
    if all_violations:
        print(f"\nFound {len(all_violations)} policy violation(s):", file=sys.stderr)
        for v in all_violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    print("All compose policy checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
