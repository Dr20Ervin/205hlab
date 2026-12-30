# Home Assistant Dashboards (`home-assistant/`)

> **Folder UID:** `hlab-folder-hass` · **Primary Backend:** Grafana Mimir 3.2 (`365d` RustFS S3) · **Collector:** Grafana Alloy v1.22

## Purpose & Scope

This folder holds **universal, zero-hardcoded-ID** metrics dashboards for the decoupled **ASUS X540SA Home Assistant OS (HAOS)** appliance (`hass` Prometheus namespace) alongside the experimental [`apc-ups-power.json`](./apc-ups-power.json) dashboard moved from `hardware/`.

### Design Principles

- **Universal Auto-Discovery:** None of the four new dashboards hardcode `entity_id` or `friendly_name` values. Panels discover matching `hass_*` metrics automatically through multi-select `*_entity` variables (defaulting to `All`), paired with single-select role dropdowns (`$total_power`, `$baseline_power`, `$outdoor_temp`, `$mold_entity`) for comparison panels.
- **Draft Maturity Gate:** All five manifests currently carry the `draft` tag until live-verified against Mimir 3.2 in Grafana 13.4. Once exact metric names and units are confirmed, promote individual dashboards to `production`.
- **Mimir Query Protection:** Optional/noisy sections (**Plant & Soil Moisture**, **HAOS Appliance Telemetry**, **Lights & Switches On-Time**) start **collapsed by default** so Grafana defers their queries until expanded.
- **`apc-ups-power.json` vs. `peanut-nut-ups.json`:** The HAOS-sourced [`apc-ups-power.json`](./apc-ups-power.json) lives here with smart-home dashboards, while direct NUT `upsd` exporter telemetry stays in [`../hardware/peanut-nut-ups.json`](../hardware/peanut-nut-ups.json).

## Cross-Signal Navigation

```mermaid
flowchart LR
    Energy["Energy & Power<br/>(./energy-power.json)"] -->|smarthome| Climate["Climate & Environment<br/>(./climate-environment.json)"]
    Climate -->|smarthome| Fleet["Device & Fleet Health<br/>(./fleet-health.json)"]
    Fleet -->|smarthome| Activity["Occupancy & Activity<br/>(./activity-occupancy.json)"]
    Energy -->|smarthome| UPS["APC UPS — Power & Battery<br/>(./apc-ups-power.json)"]
    UPS -->|Hardware Peers| PeaNUT["PeaNUT — NUT UPS<br/>(../hardware/peanut-nut-ups.json)"]
```

- **Peer Dashboards:** Use the top-bar `Home Assistant Peers` (`smarthome` tag) dropdown to move between all five dashboards while preserving the selected time range.
- **Hardware Power Correlation:** [`apc-ups-power.json`](./apc-ups-power.json) also keeps `Hardware Peers` (`hardware` tag) for quick jumps to [`../hardware/peanut-nut-ups.json`](../hardware/peanut-nut-ups.json) and host telemetry.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.4 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Key Metrics | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**Home Assistant — Energy & Power**](./energy-power.json) | `hlab-hass-energy-power` | Mimir (`prometheus`) | Total/baseline power (`W`), device breakdown, hourly/24h energy (`kWh`), estimated cost | `metrics`, `smarthome`, `power`, `custom`, `draft` |
| [**Home Assistant — Climate & Environment**](./climate-environment.json) | `hlab-hass-climate-env` | Mimir (`prometheus`) | Indoor/outdoor temperature (`°C`), humidity (`%`), mold risk, ΔT, optional soil moisture | `metrics`, `smarthome`, `custom`, `draft` |
| [**Home Assistant — Device & Fleet Health**](./fleet-health.json) | `hlab-hass-fleet-health` | Mimir (`prometheus`) | Entity availability, battery `%` & coin-cell `mV`, connectivity timelines, RSSI (`dBm`), optional `system_monitor` | `metrics`, `smarthome`, `hardware`, `custom`, `draft` |
| [**Home Assistant — Occupancy & Activity**](./activity-occupancy.json) | `hlab-hass-activity` | Mimir (`prometheus`) | 5-room Canvas occupancy heatmap, room presence & motion timelines, door/window cycles, optional lights/switches on-time | `metrics`, `smarthome`, `security`, `custom`, `draft` |
| [**APC UPS — Power & Battery**](./apc-ups-power.json) | `hlab-hass-apc-ups` | Mimir (`prometheus`) | Battery charge %, AC input voltage, UPS load, runtime remaining (HAOS source, experimental) | `metrics`, `smarthome`, `power`, `custom`, `draft` |

## Dashboard Variables

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS_PROMETHEUS` | `datasource` (`prometheus`) | Hidden (`hideVariable`) | Resolves dynamically to Mimir 3.2 without hardcoded UIDs |
| `$job`, `$instance` | `query` | Visible | Auto-discovers Home Assistant scrape jobs/instances via `hass_entity_available` |
| `*_entity` (e.g. `$power_entity`, `$temp_entity`, `$battery_entity`, `$health_binary_entity`, `$contact_entity`, `$presence_entity`) | `query` (multi-select, `All`) | Visible | Universal auto-discovery filters matching `hass_sensor_*`, `hass_binary_sensor_state`, `hass_light_*`, `hass_switch_state` |
| `$total_power`, `$baseline_power`, `$total_energy`, `$outdoor_temp`, `$mold_entity`, `$room_*_entity` | `query` (single-select) | Visible | Role dropdowns allowing any HA instance to pick key comparison and Canvas floorplan room sensors without editing JSON |
| `$kwh_cost`, `$currency` | `textbox` / `custom` | Visible | Tariff inputs for estimated energy cost panels in [`energy-power.json`](./energy-power.json) |

## Operational Runbooks & ADRs

- [**ADR-005: Decouple Smart Home HAOS Appliance**](../../docs/adr/ADR-005-decouple-smart-home-haos-appliance.md) · [**ADR-011: Long-Term Mimir S3 Metrics**](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md)
- [**Runbook: Power Outage & Storage Health**](../../docs/runbooks/power-outage-and-storage-health.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels.
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and use the `hlab-hass-*` UID prefix.
3. Keep all entity selectors ending in `_entity` and keep secondary detail rows collapsed by default to protect Mimir from burst queries.
