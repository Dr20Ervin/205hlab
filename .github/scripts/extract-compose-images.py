#!/usr/bin/env python3
"""Extract unique container image references from active Compose stacks.

Scans immediate subdirectories under ``compose/`` (excluding ``archived/``)
for ``compose.yaml`` or ``compose.yml``, resolves any static variable
references via ``example.env`` or inline defaults, deduplicates image names,
and prints the sorted list.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ENV_EXPR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:-|-)([^}]*))?\}")


def load_example_env(env_path: Path) -> dict[str, str]:
    """Load non-empty key=value pairs from an example.env file."""
    env_vars: dict[str, str] = {}
    if not env_path.is_file():
        return env_vars

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip("'\"")
        if key and val:
            env_vars[key] = val
    return env_vars


def resolve_image_ref(raw_image: str, env_vars: dict[str, str]) -> str:
    """Resolve static ${VAR} or ${VAR:-default} expressions in an image string."""

    def replace(match: re.Match[str]) -> str:
        var_name, operator, default = match.group(1), match.group(2), match.group(3)
        if var_name in env_vars:
            return env_vars[var_name]
        if operator in (":-", "-") and default is not None:
            return default
        return match.group(0)

    return ENV_EXPR_RE.sub(replace, raw_image.strip())


def find_compose_file(stack_dir: Path) -> Path | None:
    """Return compose.yaml or compose.yml in a stack directory if present."""
    for filename in ("compose.yaml", "compose.yml"):
        candidate = stack_dir / filename
        if candidate.is_file():
            return candidate
    return None


def extract_images(compose_dir: Path) -> list[str]:
    """Extract sorted unique static container images from compose stacks."""
    if not compose_dir.is_dir():
        raise FileNotFoundError(f"Compose directory not found: {compose_dir}")

    images: set[str] = set()
    for stack_dir in sorted(compose_dir.iterdir(), key=lambda p: p.name):
        if not stack_dir.is_dir() or "archived" in stack_dir.parts:
            continue

        compose_file = find_compose_file(stack_dir)
        if compose_file is None:
            continue

        try:
            data = yaml.safe_load(compose_file.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise ValueError(f"Failed to parse {compose_file}: {exc}") from exc

        if not isinstance(data, dict):
            continue

        services = data.get("services")
        if not isinstance(services, dict):
            continue

        env_vars = load_example_env(stack_dir / "example.env")
        for svc_name, svc_cfg in services.items():
            if not isinstance(svc_cfg, dict):
                continue
            raw_image = svc_cfg.get("image")
            if not isinstance(raw_image, str) or not raw_image.strip():
                continue

            resolved = resolve_image_ref(raw_image, env_vars)
            if "${" in resolved:
                print(
                    f"Warning: skipping unresolved image {resolved!r} "
                    f"in {compose_file} (service {svc_name})",
                    file=sys.stderr,
                )
                continue
            images.add(resolved)

    return sorted(images)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    default_compose = Path(__file__).resolve().parents[2] / "compose"
    parser = argparse.ArgumentParser(
        description="Extract unique container images from compose/*/compose.yaml.",
    )
    parser.add_argument(
        "--compose-dir",
        type=Path,
        default=default_compose,
        help="Path to the compose directory (default: <repo>/compose).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output the image list as a JSON array instead of one per line.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run image extraction CLI."""
    args = parse_args(argv)
    try:
        images = extract_images(args.compose_dir)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(images))
    else:
        for image in images:
            print(image)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
