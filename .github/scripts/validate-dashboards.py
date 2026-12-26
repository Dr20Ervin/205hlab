#!/usr/bin/env python3
"""
Validates Grafana 13.3 Git Sync folders and dashboards in grafana-dashboards/.

Enforces 205hlab standards for filename/path safety, App Platform schema and
UID identity, zero transient export fields, title conventions, bounded
4-dimension tag taxonomy, cursor sync / timezone / LGTM defaults, and valid
runbook & cross-pillar navigation links.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ALLOWED_FOLDER_API = "folder.grafana.app/v1"
ALLOWED_DASHBOARD_APIS = {
    "dashboard.grafana.app/v1",
    "dashboard.grafana.app/v2",
}

FOLDER_UID_RE = re.compile(r"^hlab-folder-[a-z0-9-]+$")
DASHBOARD_UID_RE = re.compile(r"^hlab-[a-z0-9-]+$")
FOLDER_NAME_RE = re.compile(r"^[a-z0-9-]+$")
DASHBOARD_FILENAME_RE = re.compile(r"^[a-z0-9-]+\.json$")

FOLDER_UID_PREFIXES = {
    "core": "hlab-core-",
    "network": "hlab-net-",
    "hardware": "hlab-hw-",
    "home-assistant": "hlab-hass-",
    "saas": "hlab-saas-",
    "logs": "hlab-logs-",
    "traces": "hlab-traces-",
}

TRANSIENT_SPEC_FIELDS = {"id", "uid", "version", "__inputs", "__requires"}
FORBIDDEN_METADATA_KEYS = {
    "uid",
    "resourceVersion",
    "generation",
    "creationTimestamp",
}
FORBIDDEN_ANNOTATION_PREFIXES = ("grafana.app/folder",)

SIGNAL_TAGS = {"metrics", "logs", "traces", "lgtm"}
DOMAIN_TAGS = {
    "edge",
    "iam",
    "security",
    "network",
    "compute",
    "database",
    "storage",
    "hardware",
    "power",
    "smarthome",
    "saas",
}
ORIGIN_TAGS = {"custom", "community-tuned", "upstream-unmodified"}
MATURITY_TAGS = {"production", "draft"}
SERVICE_TAGS = {"svc:traefik", "svc:authentik", "svc:host"}
ALL_APPROVED_TAGS = (
    SIGNAL_TAGS | DOMAIN_TAGS | ORIGIN_TAGS | MATURITY_TAGS | SERVICE_TAGS
)

FOLDER_ALLOWED_SIGNALS = {
    "logs": {"logs"},
    "traces": {"traces"},
    "core": {"metrics", "lgtm"},
    "network": {"metrics", "lgtm"},
    "hardware": {"metrics", "lgtm"},
    "home-assistant": {"metrics", "lgtm"},
    "saas": {"metrics", "lgtm"},
}

ALLOWED_NON_JSON_EXTENSIONS = {".md", ".markdown"}

RUNBOOK_URL_RE = re.compile(
    r"^https://github\.com/Dr20Ervin/205hlab/blob/main/"
    r"(docs/runbooks/[A-Za-z0-9._-]+\.md)(?:#.*)?$"
)


@dataclass
class FolderResult:
    """Validation result for a single managed Grafana folder."""

    folder: str
    uid: str = "—"
    title: str = "—"
    has_readme: bool = False
    errors: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors


@dataclass
class DashboardResult:
    """Validation result for a single Grafana dashboard manifest."""

    folder: str
    filename: str
    schema: str = "—"
    uid: str = "—"
    title: str = "—"
    tag_count: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors


def load_json_object(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load a UTF-8 JSON file and verify its top-level value is a JSON object."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"Failed to read file: {exc}"

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON: {exc.msg} (line {exc.lineno}, col {exc.colno})"

    if not isinstance(data, dict):
        return None, "Top-level JSON value must be an object"
    return data, None


def check_clean_metadata(
    meta: Any,
    errors: list[str],
    context: str,
) -> dict[str, Any] | None:
    """Validate metadata dict has no server-managed keys or folder annotations."""
    if not isinstance(meta, dict):
        errors.append(f"{context}: metadata must be an object")
        return None

    for key in sorted(FORBIDDEN_METADATA_KEYS):
        if key in meta:
            errors.append(f"{context}: forbidden metadata.{key} present")

    annotations = meta.get("annotations")
    if annotations is not None:
        if not isinstance(annotations, dict):
            errors.append(f"{context}: metadata.annotations must be an object")
        else:
            for ann_key in sorted(annotations):
                if any(ann_key.startswith(p) for p in FORBIDDEN_ANNOTATION_PREFIXES):
                    errors.append(
                        f"{context}: forbidden metadata.annotations[{ann_key!r}] "
                        "(Git Sync derives folder placement from _folder.json)"
                    )
    return meta


def validate_folder(
    folder_dir: Path,
    seen_uids: dict[str, str],
) -> tuple[FolderResult, list[Path]]:
    """Validate a managed folder directory and its _folder.json / README.md."""
    folder_name = folder_dir.name
    res = FolderResult(folder=folder_name)
    dashboard_files: list[Path] = []

    if not FOLDER_NAME_RE.match(folder_name):
        res.errors.append(
            f"Folder directory name {folder_name!r} must match ^[a-z0-9-]+$"
        )

    entries = sorted(folder_dir.iterdir(), key=lambda p: p.name)
    for entry in entries:
        if entry.is_dir():
            res.errors.append(
                f"Nested subdirectory {entry.name!r} is forbidden "
                "(must keep flat 1-level folder hierarchy)"
            )
            continue

        suffix = entry.suffix.lower()
        if suffix == ".json":
            if entry.name != "_folder.json":
                dashboard_files.append(entry)
        elif suffix not in ALLOWED_NON_JSON_EXTENSIONS:
            res.errors.append(
                f"Unsupported file {entry.name!r} in Git Sync folder "
                "(only .json, .md, and .markdown are allowed)"
            )

    readme_path = folder_dir / "README.md"
    if not readme_path.is_file():
        res.errors.append("Missing required folder README.md")
    else:
        try:
            readme_text = readme_path.read_text(encoding="utf-8")
        except OSError as exc:
            res.errors.append(f"Failed to read README.md: {exc}")
        else:
            if not readme_text.strip():
                res.errors.append("Folder README.md must not be empty")
            else:
                res.has_readme = True

    folder_manifest = folder_dir / "_folder.json"
    if not folder_manifest.is_file():
        res.errors.append("Missing required _folder.json manifest")
        return res, dashboard_files

    data, load_err = load_json_object(folder_manifest)
    if load_err or data is None:
        res.errors.append(f"_folder.json: {load_err}")
        return res, dashboard_files

    if data.get("apiVersion") != ALLOWED_FOLDER_API:
        res.errors.append(
            f"_folder.json: apiVersion must be {ALLOWED_FOLDER_API!r}, "
            f"got {data.get('apiVersion')!r}"
        )
    if data.get("kind") != "Folder":
        res.errors.append(
            f"_folder.json: kind must be 'Folder', got {data.get('kind')!r}"
        )

    meta = check_clean_metadata(data.get("metadata"), res.errors, "_folder.json")
    if meta is not None:
        uid = meta.get("name")
        if not isinstance(uid, str) or not uid:
            res.errors.append("_folder.json: metadata.name must be a non-empty string")
        else:
            res.uid = uid
            if not FOLDER_UID_RE.match(uid):
                res.errors.append(
                    f"_folder.json: metadata.name {uid!r} must match "
                    "^hlab-folder-[a-z0-9-]+$"
                )
            if len(uid) > 24:
                res.errors.append(
                    f"_folder.json: metadata.name {uid!r} exceeds 24 chars ({len(uid)})"
                )
            rel_path = f"{folder_name}/_folder.json"
            if uid in seen_uids:
                res.errors.append(
                    f"_folder.json: duplicate metadata.name {uid!r} "
                    f"(already used by {seen_uids[uid]})"
                )
            else:
                seen_uids[uid] = rel_path

    spec = data.get("spec")
    if not isinstance(spec, dict):
        res.errors.append("_folder.json: spec must be an object")
    else:
        title = spec.get("title")
        if not isinstance(title, str) or not title.strip():
            res.errors.append("_folder.json: spec.title must be a non-empty string")
        else:
            if title != title.strip():
                res.errors.append(
                    f"_folder.json: spec.title {title!r} has leading/trailing whitespace"
                )
            res.title = title

    if not dashboard_files:
        res.errors.append("Folder contains no dashboard JSON files")

    return res, dashboard_files


def validate_tags(
    folder_name: str,
    spec: dict[str, Any],
    res: DashboardResult,
) -> list[str]:
    """Validate the bounded 4-dimension tag taxonomy on a dashboard."""
    raw_tags = spec.get("tags")
    if not isinstance(raw_tags, list) or not all(isinstance(t, str) for t in raw_tags):
        res.errors.append("spec.tags must be a list of strings")
        return []

    res.tag_count = len(raw_tags)
    if len(set(raw_tags)) != len(raw_tags):
        res.errors.append(f"spec.tags contains duplicate entries: {raw_tags}")

    if not (4 <= len(raw_tags) <= 7):
        res.errors.append(
            f"spec.tags must contain 4 to 7 tags, found {len(raw_tags)}: {raw_tags}"
        )

    unknown = [t for t in raw_tags if t not in ALL_APPROVED_TAGS]
    if unknown:
        res.errors.append(f"spec.tags contains unapproved tag(s): {unknown}")

    signals = [t for t in raw_tags if t in SIGNAL_TAGS]
    domains = [t for t in raw_tags if t in DOMAIN_TAGS]
    origins = [t for t in raw_tags if t in ORIGIN_TAGS]
    maturities = [t for t in raw_tags if t in MATURITY_TAGS]
    services = [t for t in raw_tags if t in SERVICE_TAGS]

    if len(signals) != 1:
        res.errors.append(
            f"spec.tags must contain exactly 1 signal tag from {sorted(SIGNAL_TAGS)}, "
            f"found {signals}"
        )
    elif folder_name in FOLDER_ALLOWED_SIGNALS:
        allowed = FOLDER_ALLOWED_SIGNALS[folder_name]
        if signals[0] not in allowed:
            res.errors.append(
                f"Signal tag {signals[0]!r} is invalid for folder '{folder_name}/' "
                f"(expected one of {sorted(allowed)})"
            )

    if not (1 <= len(domains) <= 2):
        res.errors.append(f"spec.tags must contain 1 to 2 domain tags, found {domains}")

    if len(origins) != 1:
        res.errors.append(
            f"spec.tags must contain exactly 1 provenance/origin tag from "
            f"{sorted(ORIGIN_TAGS)}, found {origins}"
        )

    if len(maturities) != 1:
        res.errors.append(
            f"spec.tags must contain exactly 1 maturity tag from "
            f"{sorted(MATURITY_TAGS)}, found {maturities}"
        )

    if len(services) > 2:
        res.errors.append(
            f"spec.tags allows at most 2 svc:* correlation tags, found {services}"
        )

    return services


def validate_links(
    repo_root: Path,
    spec: dict[str, Any],
    service_tags: list[str],
    res: DashboardResult,
) -> None:
    """Validate spec.links for LGTM cross-navigation and real runbooks."""
    links = spec.get("links")
    if not isinstance(links, list) or not links:
        res.errors.append("spec.links must be a non-empty list")
        return

    valid_runbook_count = 0
    lgtm_service_links: set[str] = set()

    for idx, link in enumerate(links):
        if not isinstance(link, dict):
            res.errors.append(f"spec.links[{idx}] must be an object")
            continue

        ltype = link.get("type")
        ltitle = link.get("title")
        if not isinstance(ltitle, str) or not ltitle.strip():
            res.errors.append(f"spec.links[{idx}].title must be a non-empty string")

        if ltype == "link":
            url = link.get("url")
            if not isinstance(url, str) or not url.strip():
                res.errors.append(f"spec.links[{idx}].url must be a non-empty string")
                continue

            match = RUNBOOK_URL_RE.match(url)
            if match:
                rel_runbook = match.group(1)
                target = (repo_root / rel_runbook).resolve()
                try:
                    target.relative_to((repo_root / "docs" / "runbooks").resolve())
                except ValueError:
                    res.errors.append(
                        f"spec.links[{idx}]: runbook path escapes docs/runbooks/: {url}"
                    )
                    continue
                if not target.is_file():
                    res.errors.append(
                        f"spec.links[{idx}]: runbook target does not exist: {rel_runbook}"
                    )
                else:
                    valid_runbook_count += 1
            elif "docs/runbooks" in url:
                res.errors.append(
                    f"spec.links[{idx}]: runbook URL must match canonical repo main "
                    f"branch format: {url!r}"
                )

        elif ltype == "dashboards":
            ltags = link.get("tags")
            if (
                not isinstance(ltags, list)
                or not ltags
                or not all(isinstance(t, str) for t in ltags)
            ):
                res.errors.append(
                    f"spec.links[{idx}] (dashboards) must specify non-empty string tags"
                )
                continue

            unknown_link_tags = [t for t in ltags if t not in ALL_APPROVED_TAGS]
            if unknown_link_tags:
                res.errors.append(
                    f"spec.links[{idx}] references unapproved tag(s): {unknown_link_tags}"
                )

            if link.get("asDropdown") is not True:
                res.errors.append(
                    f"spec.links[{idx}] (dashboards) must set asDropdown: true"
                )
            if link.get("keepTime") is not True:
                res.errors.append(
                    f"spec.links[{idx}] (dashboards) must set keepTime: true"
                )

            for tag in ltags:
                if tag in SERVICE_TAGS and link.get("includeVars") is True:
                    lgtm_service_links.add(tag)

        else:
            res.errors.append(
                f"spec.links[{idx}].type must be 'dashboards' or 'link', got {ltype!r}"
            )

    if valid_runbook_count == 0:
        res.errors.append(
            "spec.links must include at least one valid Operational Runbook link "
            "pointing to an existing file in docs/runbooks/"
        )

    missing_svc_links = [svc for svc in service_tags if svc not in lgtm_service_links]
    if missing_svc_links:
        res.errors.append(
            f"Dashboard declares {missing_svc_links} tag(s) without a matching "
            "LGTM dashboards link (includeVars: true)"
        )


def validate_dashboard(
    repo_root: Path,
    folder_name: str,
    dash_path: Path,
    seen_uids: dict[str, str],
    folder_titles: dict[str, str],
) -> DashboardResult:
    """Validate a single dashboard JSON manifest against 205hlab standards."""
    filename = dash_path.name
    res = DashboardResult(folder=folder_name, filename=filename)

    if not DASHBOARD_FILENAME_RE.match(filename):
        res.errors.append(f"Filename {filename!r} must match ^[a-z0-9-]+\\.json$")

    data, load_err = load_json_object(dash_path)
    if load_err or data is None:
        res.errors.append(load_err or "Failed to load JSON")
        return res

    api_version = data.get("apiVersion")
    if api_version not in ALLOWED_DASHBOARD_APIS:
        res.errors.append(
            f"apiVersion must be one of {sorted(ALLOWED_DASHBOARD_APIS)}, "
            f"got {api_version!r}"
        )
    else:
        res.schema = api_version.rsplit("/", 1)[-1]

    if data.get("kind") != "Dashboard":
        res.errors.append(f"kind must be 'Dashboard', got {data.get('kind')!r}")

    meta = check_clean_metadata(data.get("metadata"), res.errors, "manifest")
    if meta is not None:
        uid = meta.get("name")
        if not isinstance(uid, str) or not uid:
            res.errors.append("metadata.name must be a non-empty string")
        else:
            res.uid = uid
            if not DASHBOARD_UID_RE.match(uid):
                res.errors.append(f"metadata.name {uid!r} must match ^hlab-[a-z0-9-]+$")
            if len(uid) > 32:
                res.errors.append(
                    f"metadata.name {uid!r} exceeds 32 chars ({len(uid)})"
                )
            expected_prefix = FOLDER_UID_PREFIXES.get(folder_name)
            if expected_prefix and not uid.startswith(expected_prefix):
                res.errors.append(
                    f"metadata.name {uid!r} in '{folder_name}/' must start with "
                    f"{expected_prefix!r}"
                )
            rel_path = f"{folder_name}/{filename}"
            if uid in seen_uids:
                res.errors.append(
                    f"Duplicate metadata.name {uid!r} (already used by {seen_uids[uid]})"
                )
            else:
                seen_uids[uid] = rel_path

    spec = data.get("spec")
    if not isinstance(spec, dict):
        res.errors.append("spec must be an object")
        return res

    for transient in sorted(TRANSIENT_SPEC_FIELDS):
        if transient in spec:
            res.errors.append(f"Forbidden transient field spec.{transient} present")

    # Title check: "<Service or Signal> — <Operational Focus>"
    title = spec.get("title")
    if not isinstance(title, str) or not title.strip():
        res.errors.append("spec.title must be a non-empty string")
    else:
        res.title = title
        if title != title.strip():
            res.errors.append(
                f"spec.title {title!r} has leading or trailing whitespace"
            )
        if " \u2014 " not in title:
            res.errors.append(
                f"spec.title {title!r} must use ' — ' (em-dash) separator: "
                "'<Service or Signal> — <Operational Focus>'"
            )
        else:
            parts = title.split(" \u2014 ")
            if len(parts) != 2 or any(not p.strip() or p != p.strip() for p in parts):
                res.errors.append(
                    f"spec.title {title!r} must have two clean non-empty parts "
                    "separated by a single ' — '"
                )
        if title in folder_titles:
            res.errors.append(
                f"Duplicate spec.title {title!r} in folder '{folder_name}/' "
                f"(already used by {folder_titles[title]})"
            )
        else:
            folder_titles[title] = filename

    # Schema-specific layout, cursor sync, timezone, and LGTM time guardrails
    time_from: Any = None
    if api_version == "dashboard.grafana.app/v2":
        if not isinstance(spec.get("elements"), dict):
            res.errors.append("v2 spec.elements must be an object")
        if not isinstance(spec.get("layout"), dict):
            res.errors.append("v2 spec.layout must be an object")
        if spec.get("cursorSync") != "Crosshair":
            res.errors.append(
                f"v2 spec.cursorSync must be 'Crosshair', got {spec.get('cursorSync')!r}"
            )
        time_settings = spec.get("timeSettings")
        if not isinstance(time_settings, dict):
            res.errors.append("v2 spec.timeSettings must be an object")
        else:
            if time_settings.get("timezone") != "browser":
                res.errors.append(
                    "v2 spec.timeSettings.timezone must be 'browser', "
                    f"got {time_settings.get('timezone')!r}"
                )
            time_from = time_settings.get("from")
    elif api_version == "dashboard.grafana.app/v1":
        if not isinstance(spec.get("panels"), list):
            res.errors.append("v1 spec.panels must be a list")
        if spec.get("graphTooltip") != 1:
            res.errors.append(
                f"v1 spec.graphTooltip must be 1, got {spec.get('graphTooltip')!r}"
            )
        if spec.get("timezone") != "browser":
            res.errors.append(
                f"v1 spec.timezone must be 'browser', got {spec.get('timezone')!r}"
            )
        time_obj = spec.get("time")
        if isinstance(time_obj, dict):
            time_from = time_obj.get("from")

    if folder_name in {"logs", "traces"} and time_from != "now-1h":
        res.errors.append(
            f"Dashboards in '{folder_name}/' must default time range from 'now-1h' "
            f"(Loki/Tempo guardrail), got {time_from!r}"
        )

    service_tags = validate_tags(folder_name, spec, res)
    validate_links(repo_root, spec, service_tags, res)

    return res


def escape_md(value: str) -> str:
    """Escape pipe characters for Markdown table cells."""
    return value.replace("|", "\\|")


def write_step_summary(
    summary_path: Path,
    root_errors: list[str],
    folder_results: list[FolderResult],
    dashboard_results: list[DashboardResult],
) -> None:
    """Append a Markdown validation report to GITHUB_STEP_SUMMARY (or target file)."""
    passed_folders = sum(1 for r in folder_results if r.passed)
    passed_dashboards = sum(1 for r in dashboard_results if r.passed)
    total_errors = (
        len(root_errors)
        + sum(len(r.errors) for r in folder_results)
        + sum(len(r.errors) for r in dashboard_results)
    )

    lines: list[str] = [
        "## 📊 Grafana Dashboard Validation Report",
        "",
        "### 📁 Managed Folders",
        "",
        "| Folder | UID (`metadata.name`) | UI Title (`spec.title`) | `README.md` | Status |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for fr in folder_results:
        readme_col = "✅ Present" if fr.has_readme else "❌ Missing"
        status_col = "✅ Valid" if fr.passed else f"❌ Failed ({len(fr.errors)})"
        lines.append(
            f"| **`{escape_md(fr.folder)}/`** | `{escape_md(fr.uid)}` | "
            f"{escape_md(fr.title)} | {readme_col} | {status_col} |"
        )

    lines.extend(
        [
            "",
            "### 📈 Dashboards",
            "",
            "| Folder | File | Schema | UID (`metadata.name`) | Title (`spec.title`) | Tags | Status |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for dr in dashboard_results:
        status_col = "✅ Valid" if dr.passed else f"❌ Failed ({len(dr.errors)})"
        lines.append(
            f"| `{escape_md(dr.folder)}/` | `{escape_md(dr.filename)}` | "
            f"`{escape_md(dr.schema)}` | `{escape_md(dr.uid)}` | "
            f"{escape_md(dr.title)} | {dr.tag_count} | {status_col} |"
        )

    if total_errors > 0:
        lines.extend(["", "### ❌ Validation Errors", ""])
        for err in root_errors:
            lines.append(f"- **root**: {err}")
        for fr in folder_results:
            for err in fr.errors:
                lines.append(f"- **`{fr.folder}/`**: {err}")
        for dr in dashboard_results:
            for err in dr.errors:
                lines.append(f"- **`{dr.folder}/{dr.filename}`**: {err}")

    lines.extend(
        [
            "",
            f"**Summary:** {passed_folders}/{len(folder_results)} folders and "
            f"{passed_dashboards}/{len(dashboard_results)} dashboards valid "
            f"({total_errors} error(s)).",
            "",
        ]
    )

    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with summary_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))


def run_validation(
    repo_root: Path,
    dashboards_dir: Path,
    summary_file: Path | None,
) -> int:
    """Discover and validate all Grafana Git Sync folders and dashboards."""
    print("==========================================================")
    print("🔍 Discovering and validating Grafana 13.3 dashboards")
    print("==========================================================")

    root_errors: list[str] = []
    folder_results: list[FolderResult] = []
    dashboard_results: list[DashboardResult] = []
    seen_uids: dict[str, str] = {}

    if not dashboards_dir.is_dir():
        root_errors.append(f"Dashboards directory not found: {dashboards_dir}")
    else:
        root_jsons = sorted(dashboards_dir.glob("*.json"))
        for rj in root_jsons:
            root_errors.append(
                f"Dashboard or JSON manifest {rj.name!r} must reside inside a "
                "managed subfolder, not grafana-dashboards/ root"
            )

        subdirs = sorted(
            (p for p in dashboards_dir.iterdir() if p.is_dir()),
            key=lambda p: p.name,
        )
        if not subdirs:
            root_errors.append(
                "No managed folder directories found under grafana-dashboards/"
            )

        for folder_dir in subdirs:
            fr, dash_files = validate_folder(folder_dir, seen_uids)
            folder_results.append(fr)
            if fr.passed:
                print(f"✅ [folder:{fr.folder}] {fr.uid} ({fr.title})")
            else:
                print(f"❌ [folder:{fr.folder}] validation failed:")
                for err in fr.errors:
                    print(f"   - {err}")

            folder_titles: dict[str, str] = {}
            for dash_path in dash_files:
                dr = validate_dashboard(
                    repo_root=repo_root,
                    folder_name=fr.folder,
                    dash_path=dash_path,
                    seen_uids=seen_uids,
                    folder_titles=folder_titles,
                )
                dashboard_results.append(dr)
                if dr.passed:
                    print(
                        f"  ✅ [{dr.folder}/{dr.filename}] "
                        f"{dr.schema} | {dr.uid} | {dr.title}"
                    )
                else:
                    print(f"  ❌ [{dr.folder}/{dr.filename}] validation failed:")
                    for err in dr.errors:
                        print(f"     - {err}")

    if root_errors:
        print("❌ [root] validation failed:")
        for err in root_errors:
            print(f"   - {err}")

    passed_folders = sum(1 for r in folder_results if r.passed)
    passed_dashboards = sum(1 for r in dashboard_results if r.passed)
    total_errors = (
        len(root_errors)
        + sum(len(r.errors) for r in folder_results)
        + sum(len(r.errors) for r in dashboard_results)
    )

    if summary_file is not None:
        write_step_summary(
            summary_path=summary_file,
            root_errors=root_errors,
            folder_results=folder_results,
            dashboard_results=dashboard_results,
        )

    print("==========================================================")
    print(
        f"📊 Results: {passed_folders}/{len(folder_results)} folders, "
        f"{passed_dashboards}/{len(dashboard_results)} dashboards valid "
        f"({total_errors} error(s))."
    )
    print("==========================================================")

    if total_errors > 0:
        print("❌ Grafana dashboard validation failed!")
        return 1

    print(
        f"🎉 All {len(folder_results)} folders and {len(dashboard_results)} "
        "dashboards passed validation successfully!"
    )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Validate Grafana 13.3 Git Sync folders and dashboards."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=default_root,
        help="Repository root directory (defaults to repo root relative to script).",
    )
    parser.add_argument(
        "--dashboards-dir",
        type=Path,
        default=None,
        help="Dashboards directory (defaults to <root>/grafana-dashboards).",
    )
    parser.add_argument(
        "--summary-file",
        type=Path,
        default=None,
        help="Markdown summary output path (defaults to $GITHUB_STEP_SUMMARY if set).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = parse_args(argv)
    repo_root = args.root.resolve()
    if args.dashboards_dir is None:
        dashboards_dir = repo_root / "grafana-dashboards"
    elif args.dashboards_dir.is_absolute():
        dashboards_dir = args.dashboards_dir
    else:
        dashboards_dir = (repo_root / args.dashboards_dir).resolve()

    summary_file = args.summary_file
    if summary_file is None:
        env_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
        if env_summary:
            summary_file = Path(env_summary)

    return run_validation(
        repo_root=repo_root,
        dashboards_dir=dashboards_dir,
        summary_file=summary_file,
    )


if __name__ == "__main__":
    sys.exit(main())
