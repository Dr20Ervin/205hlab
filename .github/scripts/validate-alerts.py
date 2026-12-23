#!/usr/bin/env python3
"""
Validates Grafana 13 Unified Alerting YAML provisioning files.

Checks templates, Discord contact points, notification policies, and Mimir/Loki
alert rules under compose/grafana/provisioning/alerting/, enforces non-Git-Sync
folder isolation, validates docs/runbooks/ and hlab-* dashboard links, writes
$GITHUB_STEP_SUMMARY, and optionally exports Mimir rules for mimirtool.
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

import yaml

RULE_UID_RE = re.compile(r"^hlab-alert-[a-z0-9-]+$")
DURATION_RE = re.compile(r"^\d+[smhd]$")
ENV_VAR_RE = re.compile(r"^\$\{[A-Z0-9_]+\}$")
ANY_ENV_BRACE_RE = re.compile(r"\$\{[A-Za-z0-9_]+\}")

RUNBOOK_URL_RE = re.compile(
    r"^https://github\.com/Dr20Ervin/205hlab/blob/main/"
    r"(docs/runbooks/[A-Za-z0-9._-]+\.md)(?:#.*)?$"
)
DASHBOARD_URL_RE = re.compile(
    r"^https://grafana\.205hlab\.com/d/([a-z0-9-]+)(?:/.*|\?.*)?$"
)

TEMPLATE_DEFINE_RE = re.compile(r"\{\{-?\s*define\s+\"([^\"]+)\"")
TEMPLATE_TRIMMED_DEFINE_RE = re.compile(r"\{\{-\s*define\b")
TEMPLATE_TRIMMED_OUTER_END_RE = re.compile(r"\{\{-?\s*end\s*-\}\}\s*$")
TEMPLATE_ACTION_RE = re.compile(r"\{\{-?\s*(define|if|range|with|block|end)\b")
TEMPLATE_CALL_RE = re.compile(r"\{\{-?\s*template\s+\"([^\"]+)\"")
DOUBLE_ESCAPED_ANN_VAR_RE = re.compile(r"\$\$(?:labels|values)\b")

ALLOWED_NO_DATA_STATES = {"OK", "NoData", "Alerting"}
ALLOWED_EXEC_ERR_STATES = {"OK", "Error", "Alerting", "KeepLast"}
ALLOWED_SEVERITIES = {"critical", "warning", "info"}
ALLOWED_EVALUATOR_TYPES = {"gt", "lt", "within_range", "outside_range"}
ALLOWED_MATCHER_OPS = {"=", "!=", "=~", "!~"}
ALLOWED_DS_ENV_VARS = {"${GRAFANA_MIMIR_DS_UID}", "${GRAFANA_LOKI_DS_UID}"}


@dataclass
class RuleSummary:
    """Summary row for a single validated alert rule."""

    file: str
    group: str
    uid: str
    title: str
    backend: str
    severity: str
    for_duration: str
    errors: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors


def load_yaml_dict(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Load a YAML file and verify its top-level value is a mapping."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"Failed to read file: {exc}"

    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return None, f"Invalid YAML: {exc}"

    if not isinstance(data, dict):
        return None, "Top-level YAML value must be a mapping"
    if data.get("apiVersion") != 1:
        return None, f"apiVersion must be 1, got {data.get('apiVersion')!r}"
    return data, None


def discover_git_sync_context(repo_root: Path) -> tuple[set[str], set[str]]:
    """Discover Git Sync folder titles and valid dashboard UIDs."""
    dashboards_dir = repo_root / "grafana-dashboards"
    folder_titles: set[str] = set()
    dashboard_uids: set[str] = set()

    if not dashboards_dir.is_dir():
        return folder_titles, dashboard_uids

    for folder_manifest in sorted(dashboards_dir.glob("*/_folder.json")):
        try:
            data = json.loads(folder_manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        title = data.get("spec", {}).get("title")
        if isinstance(title, str) and title.strip():
            folder_titles.add(title.strip())

    for dash_manifest in sorted(dashboards_dir.glob("*/*.json")):
        if dash_manifest.name == "_folder.json":
            continue
        try:
            data = json.loads(dash_manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        uid = data.get("metadata", {}).get("name")
        if isinstance(uid, str) and uid.strip():
            dashboard_uids.add(uid.strip())

    return folder_titles, dashboard_uids


def check_balanced_delimiters(expr: str) -> str | None:
    """Verify (), {}, [] are balanced outside quoted string literals."""
    pairs = {")": "(", "}": "{", "]": "["}
    stack: list[str] = []
    in_quote: str | None = None
    escaped = False

    for ch in expr:
        if escaped:
            escaped = False
            continue
        if in_quote is not None:
            if ch == "\\" and in_quote == '"':
                escaped = True
            elif ch == in_quote:
                in_quote = None
            continue
        if ch in ('"', "'", "`"):
            in_quote = ch
            continue
        if ch in ("(", "{", "["):
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack[-1] != pairs[ch]:
                return f"Unbalanced {ch!r} in expression"
            stack.pop()

    if in_quote is not None:
        return f"Unterminated string literal ({in_quote}) in expression"
    if stack:
        return f"Unclosed {stack[-1]!r} in expression"
    return None


def find_env_vars_in_obj(obj: Any, path: str = "model") -> list[str]:
    """Recursively find any ${...} env-var interpolation inside a model block."""
    hits: list[str] = []
    if isinstance(obj, str):
        for match in ANY_ENV_BRACE_RE.findall(obj):
            hits.append(f"{path}: forbidden env var {match!r} inside model")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            hits.extend(find_env_vars_in_obj(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            hits.extend(find_env_vars_in_obj(item, f"{path}[{i}]"))
    return hits


def to_pascal_alert_name(uid: str) -> str:
    """Convert hlab-alert-ups-on-battery -> HlabAlertUpsOnBattery."""
    return "".join(part.capitalize() for part in uid.split("-") if part)


def translate_annotation_for_mimir(text: str) -> str:
    """Translate Grafana rule annotation templates to Mimir $value / $labels."""
    translated = re.sub(
        r"\{\{\s*(?:printf\s+\"[^\"]+\"\s+|humanizeDuration\s+)?\$\$?values\.[A-Za-z0-9_]+\.Value\s*\}\}",
        "{{ $value }}",
        text,
    )
    translated = re.sub(r"\$\$?values\.[A-Za-z0-9_]+\.Value", "$value", translated)
    return translated.replace("$$", "$")


def validate_templates(path: Path, errors: list[str]) -> set[str]:
    """Validate templates.yaml and return defined template names."""
    defined: set[str] = set()
    if not path.is_file():
        errors.append(f"Missing required templates file: {path.name}")
        return defined

    data, err = load_yaml_dict(path)
    if err or data is None:
        errors.append(f"{path.name}: {err}")
        return defined

    templates = data.get("templates")
    if not isinstance(templates, list) or not templates:
        errors.append(f"{path.name}: templates must be a non-empty list")
        return defined

    for idx, entry in enumerate(templates):
        if not isinstance(entry, dict):
            errors.append(f"{path.name}: templates[{idx}] must be a mapping")
            continue
        name = entry.get("name")
        body = entry.get("template")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{path.name}: templates[{idx}].name must be non-empty")
            continue
        if not isinstance(body, str) or not body.strip():
            errors.append(f"{path.name}: templates[{idx}].template must be non-empty")
            continue

        actions = TEMPLATE_ACTION_RE.findall(body)
        depth = 0
        for act in actions:
            if act == "end":
                depth -= 1
                if depth < 0:
                    errors.append(
                        f"{path.name}: template {name!r} has unmatched {{{{ end }}}}"
                    )
                    break
            else:
                depth += 1
        if depth > 0:
            errors.append(
                f"{path.name}: template {name!r} has {depth} unclosed block(s)"
            )

        defs = TEMPLATE_DEFINE_RE.findall(body)
        if not defs:
            errors.append(
                f'{path.name}: template {name!r} must contain a {{{{ define "..." }}}} block'
            )
        if TEMPLATE_TRIMMED_DEFINE_RE.search(
            body
        ) or TEMPLATE_TRIMMED_OUTER_END_RE.search(body.strip()):
            errors.append(
                f'{path.name}: template {name!r} must use standard {{{{ define "..." }}}} / '
                "{{{{ end }}}} without outer '-' trim markers (Grafana invalidFormat guard)"
            )
        defined.update(defs)

    return defined


def validate_contact_points(
    path: Path,
    defined_templates: set[str],
    errors: list[str],
) -> set[str]:
    """Validate contact-points.yaml and return defined contact point names."""
    cp_names: set[str] = set()
    seen_uids: set[str] = set()

    if not path.is_file():
        errors.append(f"Missing required contact points file: {path.name}")
        return cp_names

    data, err = load_yaml_dict(path)
    if err or data is None:
        errors.append(f"{path.name}: {err}")
        return cp_names

    cps = data.get("contactPoints")
    if not isinstance(cps, list) or not cps:
        errors.append(f"{path.name}: contactPoints must be a non-empty list")
        return cp_names

    for idx, cp in enumerate(cps):
        if not isinstance(cp, dict):
            errors.append(f"{path.name}: contactPoints[{idx}] must be a mapping")
            continue
        name = cp.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{path.name}: contactPoints[{idx}].name must be non-empty")
            continue
        if name in cp_names:
            errors.append(f"{path.name}: duplicate contactPoint name {name!r}")
        cp_names.add(name)

        receivers = cp.get("receivers")
        if not isinstance(receivers, list) or not receivers:
            errors.append(
                f"{path.name}: contactPoint {name!r} must have non-empty receivers"
            )
            continue

        for r_idx, rec in enumerate(receivers):
            if not isinstance(rec, dict):
                errors.append(
                    f"{path.name}: contactPoint {name!r} receivers[{r_idx}] must be a mapping"
                )
                continue
            uid = rec.get("uid")
            if not isinstance(uid, str) or not uid.strip():
                errors.append(
                    f"{path.name}: contactPoint {name!r} receivers[{r_idx}].uid must be non-empty"
                )
            elif uid in seen_uids:
                errors.append(f"{path.name}: duplicate receiver uid {uid!r}")
            else:
                seen_uids.add(uid)

            rtype = rec.get("type")
            if rtype not in {"discord", "webhook"}:
                errors.append(
                    f"{path.name}: receiver {uid!r} expected type 'discord' or 'webhook', got {rtype!r}"
                )

            settings = rec.get("settings")
            if not isinstance(settings, dict):
                errors.append(
                    f"{path.name}: receiver {uid!r} settings must be a mapping"
                )
                continue

            url = settings.get("url")
            if not isinstance(url, str) or not ENV_VAR_RE.match(url.strip()):
                errors.append(
                    f"{path.name}: receiver {uid!r} settings.url must reference a "
                    f"${{ENV_VAR}} placeholder (got {url!r})"
                )

            if rtype == "discord":
                for field_name in ("title", "message"):
                    val = settings.get(field_name)
                    if not isinstance(val, str) or not val.strip():
                        errors.append(
                            f"{path.name}: receiver {uid!r} settings.{field_name} must be non-empty"
                        )
                        continue
                    for tmpl_ref in TEMPLATE_CALL_RE.findall(val):
                        if tmpl_ref not in defined_templates:
                            errors.append(
                                f"{path.name}: receiver {uid!r} references unknown template "
                                f"{tmpl_ref!r}"
                            )

    return cp_names


def validate_policy_node(
    node: Any,
    cp_names: set[str],
    errors: list[str],
    context: str,
    is_root: bool = False,
) -> None:
    """Recursively validate a Grafana notification policy node."""
    if not isinstance(node, dict):
        errors.append(f"{context} must be a mapping")
        return

    receiver = node.get("receiver")
    if not isinstance(receiver, str) or receiver not in cp_names:
        errors.append(
            f"{context}: receiver {receiver!r} not found in contact-points.yaml"
        )

    for dur_key in ("group_wait", "group_interval", "repeat_interval"):
        if dur_key in node:
            dur = node[dur_key]
            if not isinstance(dur, str) or not DURATION_RE.match(dur):
                errors.append(
                    f"{context}: {dur_key} must match ^\\d+[smhd]$, got {dur!r}"
                )

    if not is_root:
        matchers = node.get("object_matchers")
        if not isinstance(matchers, list) or not matchers:
            errors.append(f"{context}: child route must define object_matchers")
        else:
            for m_idx, matcher in enumerate(matchers):
                if (
                    not isinstance(matcher, list)
                    or len(matcher) != 3
                    or not all(isinstance(x, str) and x for x in matcher)
                    or matcher[1] not in ALLOWED_MATCHER_OPS
                ):
                    errors.append(
                        f"{context}: object_matchers[{m_idx}] must be "
                        "[label, op, value] with valid op"
                    )

    routes = node.get("routes")
    if routes is not None:
        if not isinstance(routes, list):
            errors.append(f"{context}: routes must be a list")
        else:
            for r_idx, child in enumerate(routes):
                validate_policy_node(
                    child,
                    cp_names,
                    errors,
                    context=f"{context}.routes[{r_idx}]",
                    is_root=False,
                )


def validate_policies(
    path: Path,
    cp_names: set[str],
    errors: list[str],
) -> None:
    """Validate policies.yaml."""
    if not path.is_file():
        errors.append(f"Missing required policies file: {path.name}")
        return

    data, err = load_yaml_dict(path)
    if err or data is None:
        errors.append(f"{path.name}: {err}")
        return

    policies = data.get("policies")
    if not isinstance(policies, list) or not policies:
        errors.append(f"{path.name}: policies must be a non-empty list")
        return

    for idx, pol in enumerate(policies):
        validate_policy_node(
            pol,
            cp_names,
            errors,
            context=f"{path.name}: policies[{idx}]",
            is_root=True,
        )


def validate_rule_files(
    repo_root: Path,
    rule_files: list[Path],
    git_sync_folders: set[str],
    dashboard_uids: set[str],
    global_errors: list[str],
) -> tuple[list[RuleSummary], list[dict[str, Any]]]:
    """Validate all rules-*.yaml files and collect PromQL rules for mimirtool."""
    summaries: list[RuleSummary] = []
    promql_groups: list[dict[str, Any]] = []
    seen_rule_uids: dict[str, str] = {}

    if not rule_files:
        global_errors.append("No rules-*.yaml alert rule files found")
        return summaries, promql_groups

    for rfile in rule_files:
        data, err = load_yaml_dict(rfile)
        if err or data is None:
            global_errors.append(f"{rfile.name}: {err}")
            continue

        groups = data.get("groups")
        if not isinstance(groups, list) or not groups:
            global_errors.append(f"{rfile.name}: groups must be a non-empty list")
            continue

        for g_idx, group in enumerate(groups):
            if not isinstance(group, dict):
                global_errors.append(f"{rfile.name}: groups[{g_idx}] must be a mapping")
                continue

            gname = str(group.get("name") or f"group-{g_idx}")
            folder = group.get("folder")
            interval = group.get("interval")
            group_errors: list[str] = []

            if not isinstance(folder, str) or not folder.strip():
                group_errors.append(f"{rfile.name} [{gname}]: missing folder")
            elif folder.strip() in git_sync_folders:
                group_errors.append(
                    f"{rfile.name} [{gname}]: folder {folder!r} collides with a "
                    "Grafana Git Sync dashboard folder (must use a dedicated non-Git-Sync folder)"
                )

            if not isinstance(interval, str) or not DURATION_RE.match(interval):
                group_errors.append(
                    f"{rfile.name} [{gname}]: interval must match ^\\d+[smhd]$, got {interval!r}"
                )

            global_errors.extend(group_errors)

            rules = group.get("rules")
            if not isinstance(rules, list) or not rules:
                global_errors.append(f"{rfile.name} [{gname}]: rules must be non-empty")
                continue

            seen_group_titles: set[str] = set()
            exported_rules: list[dict[str, Any]] = []

            for r_idx, rule in enumerate(rules):
                if not isinstance(rule, dict):
                    global_errors.append(
                        f"{rfile.name} [{gname}]: rules[{r_idx}] must be a mapping"
                    )
                    continue

                uid = str(rule.get("uid") or "")
                title = str(rule.get("title") or "")
                for_dur = str(rule.get("for") or "")
                labels = (
                    rule.get("labels") if isinstance(rule.get("labels"), dict) else {}
                )
                severity = str(labels.get("severity") or "—")

                rs = RuleSummary(
                    file=rfile.name,
                    group=gname,
                    uid=uid or "—",
                    title=title or "—",
                    backend="—",
                    severity=severity,
                    for_duration=for_dur or "—",
                )

                if not RULE_UID_RE.match(uid) or len(uid) > 40:
                    rs.errors.append(
                        f"uid {uid!r} must match ^hlab-alert-[a-z0-9-]+$ and be <= 40 chars"
                    )
                elif uid in seen_rule_uids:
                    rs.errors.append(
                        f"duplicate uid {uid!r} (already defined in {seen_rule_uids[uid]})"
                    )
                else:
                    seen_rule_uids[uid] = f"{rfile.name}:{gname}"

                if not title.strip():
                    rs.errors.append("title must be non-empty")
                elif title in seen_group_titles:
                    rs.errors.append(f"duplicate title {title!r} in group {gname!r}")
                else:
                    seen_group_titles.add(title)

                if not DURATION_RE.match(for_dur):
                    rs.errors.append(f"for must match ^\\d+[smhd]$, got {for_dur!r}")

                keep_firing_for = rule.get("keepFiringFor")
                if keep_firing_for is not None and (
                    not isinstance(keep_firing_for, str)
                    or not DURATION_RE.match(keep_firing_for)
                ):
                    rs.errors.append(
                        f"keepFiringFor must match ^\\d+[smhd]$, got {keep_firing_for!r}"
                    )

                if rule.get("noDataState") not in ALLOWED_NO_DATA_STATES:
                    rs.errors.append(
                        f"noDataState must be one of {sorted(ALLOWED_NO_DATA_STATES)}"
                    )
                if rule.get("execErrState") not in ALLOWED_EXEC_ERR_STATES:
                    rs.errors.append(
                        f"execErrState must be one of {sorted(ALLOWED_EXEC_ERR_STATES)}"
                    )

                condition = rule.get("condition")
                data_list = rule.get("data")
                if not isinstance(data_list, list) or len(data_list) < 2:
                    rs.errors.append(
                        "data must contain at least query A and threshold B"
                    )
                    summaries.append(rs)
                    continue

                by_ref = {
                    item.get("refId"): item
                    for item in data_list
                    if isinstance(item, dict) and item.get("refId")
                }
                if condition not in by_ref:
                    rs.errors.append(
                        f"condition {condition!r} missing from data refIds"
                    )

                item_a = by_ref.get("A")
                item_b = by_ref.get("B")
                expr_a = ""
                eval_type = ""
                eval_params: list[Any] = []

                if not isinstance(item_a, dict):
                    rs.errors.append("data missing refId 'A'")
                else:
                    ds_uid = item_a.get("datasourceUid")
                    if ds_uid not in ALLOWED_DS_ENV_VARS:
                        rs.errors.append(
                            f"refId A datasourceUid must be in {sorted(ALLOWED_DS_ENV_VARS)}, "
                            f"got {ds_uid!r}"
                        )
                    elif "MIMIR" in ds_uid:
                        rs.backend = "Mimir"
                    else:
                        rs.backend = "Loki"

                    rtr = item_a.get("relativeTimeRange")
                    if (
                        not isinstance(rtr, dict)
                        or not isinstance(rtr.get("from"), int)
                        or rtr.get("from", 0) <= 0
                        or rtr.get("to") != 0
                    ):
                        rs.errors.append(
                            "refId A relativeTimeRange must be {from > 0, to: 0}"
                        )

                    model_a = item_a.get("model")
                    if not isinstance(model_a, dict):
                        rs.errors.append("refId A model must be a mapping")
                    else:
                        rs.errors.extend(find_env_vars_in_obj(model_a, "data[A].model"))
                        raw_expr = model_a.get("expr")
                        if not isinstance(raw_expr, str) or not raw_expr.strip():
                            rs.errors.append("refId A model.expr must be non-empty")
                        else:
                            expr_a = raw_expr.strip()
                            bal_err = check_balanced_delimiters(expr_a)
                            if bal_err:
                                rs.errors.append(f"refId A expr: {bal_err}")

                if not isinstance(item_b, dict):
                    rs.errors.append("data missing refId 'B'")
                else:
                    if item_b.get("datasourceUid") != "__expr__":
                        rs.errors.append("refId B datasourceUid must be '__expr__'")
                    model_b = item_b.get("model")
                    if not isinstance(model_b, dict):
                        rs.errors.append("refId B model must be a mapping")
                    else:
                        rs.errors.extend(find_env_vars_in_obj(model_b, "data[B].model"))
                        if model_b.get("type") != "threshold":
                            rs.errors.append("refId B model.type must be 'threshold'")
                        conds = model_b.get("conditions")
                        if not isinstance(conds, list) or not conds:
                            rs.errors.append("refId B conditions must be non-empty")
                        else:
                            ev = (
                                conds[0].get("evaluator", {})
                                if isinstance(conds[0], dict)
                                else {}
                            )
                            eval_type = str(ev.get("type") or "")
                            eval_params = (
                                ev.get("params")
                                if isinstance(ev.get("params"), list)
                                else []
                            )
                            if eval_type not in ALLOWED_EVALUATOR_TYPES:
                                rs.errors.append(
                                    f"refId B evaluator.type {eval_type!r} invalid"
                                )
                            if not eval_params or not all(
                                isinstance(p, (int, float)) for p in eval_params
                            ):
                                rs.errors.append(
                                    "refId B evaluator.params must be non-empty numeric list"
                                )

                if severity not in ALLOWED_SEVERITIES:
                    rs.errors.append(
                        f"labels.severity must be one of {sorted(ALLOWED_SEVERITIES)}, "
                        f"got {severity!r}"
                    )
                category = labels.get("category")
                if not isinstance(category, str) or not category.strip():
                    rs.errors.append("labels.category must be non-empty")

                ann = rule.get("annotations")
                if not isinstance(ann, dict):
                    rs.errors.append("annotations must be a mapping")
                else:
                    for key in ("summary", "description"):
                        val = ann.get(key)
                        if not isinstance(val, str) or not val.strip():
                            rs.errors.append(f"annotations.{key} must be non-empty")
                        elif DOUBLE_ESCAPED_ANN_VAR_RE.search(val):
                            rs.errors.append(
                                f"annotations.{key} contains double-escaped $$labels/$$values "
                                "(must use single $labels / $values in Grafana rule annotations)"
                            )

                    rb_url = ann.get("runbook_url")
                    if not isinstance(rb_url, str):
                        rs.errors.append("annotations.runbook_url must be a string")
                    else:
                        rb_match = RUNBOOK_URL_RE.match(rb_url)
                        if not rb_match:
                            rs.errors.append(
                                f"annotations.runbook_url {rb_url!r} must target "
                                "https://github.com/Dr20Ervin/205hlab/blob/main/docs/runbooks/<file>.md"
                            )
                        else:
                            rb_path = (repo_root / rb_match.group(1)).resolve()
                            if not rb_path.is_file():
                                rs.errors.append(
                                    f"annotations.runbook_url target missing: {rb_match.group(1)}"
                                )

                    db_url = ann.get("dashboard_url")
                    if not isinstance(db_url, str):
                        rs.errors.append("annotations.dashboard_url must be a string")
                    else:
                        db_match = DASHBOARD_URL_RE.match(db_url)
                        if not db_match:
                            rs.errors.append(
                                f"annotations.dashboard_url {db_url!r} must target "
                                "https://grafana.205hlab.com/d/<hlab-uid>"
                            )
                        elif db_match.group(1) not in dashboard_uids:
                            rs.errors.append(
                                f"annotations.dashboard_url UID {db_match.group(1)!r} "
                                "not found in grafana-dashboards/"
                            )

                summaries.append(rs)

                if (
                    rs.backend == "Mimir"
                    and expr_a
                    and eval_type in {"gt", "lt"}
                    and len(eval_params) == 1
                ):
                    op = ">" if eval_type == "gt" else "<"
                    exported_rules.append(
                        {
                            "alert": to_pascal_alert_name(uid),
                            "expr": f"({expr_a}) {op} {eval_params[0]}",
                            "for": for_dur,
                            "labels": {k: str(v) for k, v in labels.items()},
                            "annotations": {
                                "summary": translate_annotation_for_mimir(
                                    str((ann or {}).get("summary", ""))
                                ),
                                "description": translate_annotation_for_mimir(
                                    str((ann or {}).get("description", ""))
                                ),
                            },
                        }
                    )

            if exported_rules:
                promql_groups.append(
                    {
                        "name": gname,
                        "interval": interval,
                        "rules": exported_rules,
                    }
                )

    return summaries, promql_groups


def escape_md(val: str) -> str:
    """Escape pipe characters for Markdown tables."""
    return val.replace("|", "\\|")


def write_step_summary(
    summary_path: Path,
    global_errors: list[str],
    rule_summaries: list[RuleSummary],
    templates_count: int,
    cp_count: int,
) -> None:
    """Append Markdown validation report to GITHUB_STEP_SUMMARY."""
    passed_rules = sum(1 for r in rule_summaries if r.passed)
    total_errors = len(global_errors) + sum(len(r.errors) for r in rule_summaries)

    lines = [
        "## Grafana Unified Alerting Validation Report",
        "",
        f"- **Templates:** {templates_count} | **Contact Points:** {cp_count} | "
        f"**Alert Rules:** {passed_rules}/{len(rule_summaries)} valid",
        "",
        "| File | Group | Rule UID | Backend | Severity | `for` | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for rs in rule_summaries:
        status = "[PASS]" if rs.passed else f"[FAIL] ({len(rs.errors)})"
        lines.append(
            f"| `{escape_md(rs.file)}` | `{escape_md(rs.group)}` | "
            f"`{escape_md(rs.uid)}` | {escape_md(rs.backend)} | "
            f"`{escape_md(rs.severity)}` | `{escape_md(rs.for_duration)}` | {status} |"
        )

    if total_errors > 0:
        lines.extend(["", "### Validation Errors", ""])
        for err in global_errors:
            lines.append(f"- **global**: {err}")
        for rs in rule_summaries:
            for err in rs.errors:
                lines.append(f"- **`{rs.file}:{rs.uid}`**: {err}")

    lines.extend(
        [
            "",
            f"**Summary:** {passed_rules}/{len(rule_summaries)} alert rules valid "
            f"({total_errors} error(s)).",
            "",
        ]
    )

    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with summary_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))


def run_validation(
    repo_root: Path,
    alerting_dir: Path,
    summary_file: Path | None,
    export_promql_rules: Path | None,
) -> int:
    """Run all Grafana Unified Alerting validation checks."""
    print("==========================================================")
    print("🔔 Validating Grafana 13 Unified Alerting provisioning")
    print("==========================================================")

    global_errors: list[str] = []
    rule_summaries: list[RuleSummary] = []
    defined_templates: set[str] = set()
    cp_names: set[str] = set()
    promql_groups: list[dict[str, Any]] = []

    if not alerting_dir.is_dir():
        global_errors.append(
            f"Alerting provisioning directory not found: {alerting_dir}"
        )
    else:
        git_sync_folders, dashboard_uids = discover_git_sync_context(repo_root)
        defined_templates = validate_templates(
            alerting_dir / "templates.yaml", global_errors
        )
        cp_names = validate_contact_points(
            alerting_dir / "contact-points.yaml", defined_templates, global_errors
        )
        validate_policies(alerting_dir / "policies.yaml", cp_names, global_errors)

        rule_files = sorted(alerting_dir.glob("rules-*.yaml"))
        rule_summaries, promql_groups = validate_rule_files(
            repo_root=repo_root,
            rule_files=rule_files,
            git_sync_folders=git_sync_folders,
            dashboard_uids=dashboard_uids,
            global_errors=global_errors,
        )

    for rs in rule_summaries:
        if rs.passed:
            print(
                f"  ✅ [{rs.file}] {rs.uid} ({rs.backend} | {rs.severity} | for={rs.for_duration})"
            )
        else:
            print(f"  ❌ [{rs.file}] {rs.uid} failed:")
            for err in rs.errors:
                print(f"     - {err}")

    if global_errors:
        print("❌ Global provisioning errors:")
        for err in global_errors:
            print(f"   - {err}")

    passed_rules = sum(1 for r in rule_summaries if r.passed)
    total_errors = len(global_errors) + sum(len(r.errors) for r in rule_summaries)

    if summary_file is not None:
        write_step_summary(
            summary_path=summary_file,
            global_errors=global_errors,
            rule_summaries=rule_summaries,
            templates_count=len(defined_templates),
            cp_count=len(cp_names),
        )

    if export_promql_rules is not None and total_errors == 0:
        export_promql_rules.parent.mkdir(parents=True, exist_ok=True)
        payload = {"namespace": "205hlab", "groups": promql_groups}
        export_promql_rules.write_text(
            yaml.safe_dump(payload, sort_keys=False),
            encoding="utf-8",
        )
        print(
            f"📤 Exported {sum(len(g['rules']) for g in promql_groups)} Mimir PromQL "
            f"rules to {export_promql_rules}"
        )

    print("==========================================================")
    print(
        f"📊 Results: {passed_rules}/{len(rule_summaries)} alert rules valid "
        f"({total_errors} error(s))."
    )
    print("==========================================================")

    if total_errors > 0:
        print("❌ Grafana Unified Alerting validation failed!")
        return 1

    print("🎉 All Grafana Unified Alerting configurations passed validation!")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Validate Grafana 13 Unified Alerting provisioning files."
    )
    parser.add_argument("--root", type=Path, default=default_root)
    parser.add_argument("--alerting-dir", type=Path, default=None)
    parser.add_argument("--summary-file", type=Path, default=None)
    parser.add_argument("--export-promql-rules", type=Path, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = parse_args(argv)
    repo_root = args.root.resolve()
    if args.alerting_dir is None:
        alerting_dir = repo_root / "compose" / "grafana" / "provisioning" / "alerting"
    elif args.alerting_dir.is_absolute():
        alerting_dir = args.alerting_dir
    else:
        alerting_dir = (repo_root / args.alerting_dir).resolve()

    summary_file = args.summary_file
    if summary_file is None:
        env_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
        if env_summary:
            summary_file = Path(env_summary)

    return run_validation(
        repo_root=repo_root,
        alerting_dir=alerting_dir,
        summary_file=summary_file,
        export_promql_rules=args.export_promql_rules,
    )


if __name__ == "__main__":
    sys.exit(main())
