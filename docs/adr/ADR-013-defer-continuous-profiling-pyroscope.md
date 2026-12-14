# ADR-013: Defer Continuous Profiling (Grafana Pyroscope) on Single-Node Production

| Field | Value |
| :--- | :--- |
| **Status** | `Accepted` *(Architectural Boundary — Re-Evaluate on Custom Workloads)* |
| **Date** | `2026-12` |
| **Deciders** | Vajda Ervin-Oliver |
| **Domain** | Observability & Telemetry |
| **Related Stacks & Docs** | [`compose/alloy/`](../../compose/alloy/), [`compose/grafana/`](../../compose/grafana/), [`compose/rustfs/`](../../compose/rustfs/), [`ADR-008`](ADR-008-self-hosted-public-portfolio-whoami.md), [`ADR-009`](ADR-009-centralized-rustfs-s3-object-storage.md), [`ADR-010`](ADR-010-centralized-loki-alloy-logging.md), [`ADR-011`](ADR-011-long-term-mimir-s3-metrics.md), [`ADR-012`](ADR-012-lightweight-tempo-otel-tracing.md) |

---

## Context and Problem Statement

With [ADR-010](ADR-010-centralized-loki-alloy-logging.md), [ADR-011](ADR-011-long-term-mimir-s3-metrics.md), and [ADR-012](ADR-012-lightweight-tempo-otel-tracing.md), `205hlab` operates a complete 4-for-4 **Grafana LGTM** observability stack (**Loki**, **Grafana**, **Tempo**, and **Mimir**) fed by **Grafana Alloy**. Because Grafana Alloy natively supports `pyroscope.ebpf` and `pyroscope.scrape`, and RustFS ([ADR-009](ADR-009-centralized-rustfs-s3-object-storage.md)) provides S3-compatible object storage, adding **Grafana Pyroscope** to complete the **LGTM+P** stack (continuous profiling) is technically straightforward.

However, `205hlab` runs on a single bare-metal tower (**Fujitsu ESPRIMO P710**, Intel Core i7-3770 4C/8T, 32 GB non-ECC DDR3, consumer SATA SSDs, and noise-sensitive 7200 RPM `BinPool` HDDs) whose workload consists almost entirely of **third-party, pre-compiled containers** (Traefik, Authentik, PostgreSQL 18, Paperless-ngx, Jellyfin, Servarr). The only custom-authored production workload is `whoami` ([ADR-008](ADR-008-self-hosted-public-portfolio-whoami.md)), a zero-application-JavaScript static site served from `nginx-unprivileged`, alongside short-lived operational scripts.

Should `205hlab` deploy Grafana Pyroscope in production to achieve continuous profiling, or intentionally cap production observability at LGTM?

## Decision Drivers

- **Actionable Signal vs. Unnecessary Complexity (Anti-RDD):** Every production stack on `205hlab` must solve a real operational problem rather than expanding maintenance surface solely for resume-driven completeness.
- **Workload Ownership:** Continuous profiling delivers its primary value when engineers can act on flame graphs by optimizing hot loops, memory allocations, or lock contention in their own application source code.
- **Hardware, Kernel & Acoustic Budgets:** Avoid continuous CPU sampling overhead (1–2% host-wide eBPF tax on a 4C/8T CPU), extra RAM (~300–500 MB), SSD write amplification, background S3 compaction writes on `BinPool` HDDs ([ADR-010](ADR-010-centralized-loki-alloy-logging.md)), and additional kernel-space complexity on an older non-ECC host.
- **Security & Privilege Minimization:** Avoid granting Grafana Alloy elevated kernel capabilities (`CAP_SYS_ADMIN` / `CAP_BPF` / `CAP_PERFMON`) and `pid: host` required for `pyroscope.ebpf` unless strictly justified.

## Considered Options

1. **Option 1 (Chosen):** **Defer Pyroscope** — Cap production observability at **LGTM** and reserve continuous profiling for the isolated staging/R&D lab
2. **Option 2:** Deploy **Monolithic Grafana Pyroscope** in production with `pyroscope.ebpf` + `pyroscope.scrape` via Alloy
3. **Option 3:** Deploy **Monolithic Grafana Pyroscope** with **pull-only `pyroscope.scrape`** (Go `/debug/pprof` endpoints only, no eBPF)

### Options Analysis

#### Option 1 — Defer Pyroscope (Stop at LGTM in Production)
- **Pros:**
  - Zero additional CPU, RAM, SSD, or `BinPool` HDD I/O overhead.
  - Preserves Alloy's isolated PID namespace and avoids kernel eBPF capabilities (`CAP_BPF` / `CAP_PERFMON` / `CAP_SYS_ADMIN`).
  - Existing **Mimir** (cAdvisor/node/PostgreSQL metrics), **Loki** (curated logs), and **Tempo** (Traefik/Authentik traces) already provide full operational visibility for third-party infrastructure containers.
- **Cons:**
  - No always-on function-level flame graphs or `Logs ↔ Traces ↔ Profiles` correlation in production Grafana.

#### Option 2 — Monolithic Grafana Pyroscope with `pyroscope.ebpf` + `pyroscope.scrape`
- **Pros:**
  - Completes the full **LGTM+P** observability suite and enables before/after container upgrade regression diffs.
  - Demonstrates host-wide eBPF kernel profiling in a live environment.
- **Cons:**
  - Low practical return: identifying an internal hot function inside third-party containers (Paperless, Jellyfin, Sonarr) rarely yields an actionable fix beyond cgroup caps, config tuning, or upstream bug reports.
  - Custom production code (`whoami` static HTML/CSS and maintenance scripts) has no long-running compute bottlenecks to profile.
  - Widens Alloy's host privilege footprint (`CAP_BPF` / `CAP_SYS_ADMIN` + `pid: host`) and adds another storage/compaction lifecycle to maintain.

#### Option 3 — Pull-Only `pyroscope.scrape` (Go `/debug/pprof` Only, No eBPF)
- **Pros:**
  - Avoids granting Alloy `pid: host` or kernel eBPF capabilities by scraping native Go `pprof` endpoints on Traefik, Mimir, Loki, Tempo, and Alloy.
- **Cons:**
  - Still fails the primary workload-ownership driver (all scraped Go binaries are upstream third-party builds).
  - Requires enabling debug profiling endpoints across core infrastructure services and still introduces Pyroscope container, RAM, and block-compaction overhead with minimal operational payoff.

## Decision Outcome

**Chosen Option:** **Option 1 — Defer Grafana Pyroscope on Single-Node Production**

`205hlab` intentionally standardizes its production observability ceiling at **LGTM** (**Loki + Grafana + Tempo + Mimir + Alloy**). Continuous profiling is excluded from `compose/` until production hosts custom-developed, long-running backend services where function-level CPU/memory flame graphs directly inform code optimization.

## Consequences

### Positive Consequences
- **Right-Sized Architecture:** Applies the same operational discipline used to defer **FreeIPA** ([ADR-002](ADR-002-authentik-unified-iam.md)) and keep **K3s / Vault** in staging ([ADR-004](ADR-004-dockhand-gitops-continuous-deployment.md)).
- **Preserved Container Boundary:** [`compose/alloy/`](../../compose/alloy/) retains `no-new-privileges:true`, an isolated PID namespace, and zero kernel eBPF capabilities.
- **Predictable Resource & Acoustic Profile:** Preserves CPU headroom on the i7-3770 and keeps SSD/HDD write patterns strictly bounded.

### Negative Consequences & Mitigations
- **Trade-off (No Continuous Historical Flame Graphs):** Cannot retroactively inspect function-level CPU/heap spikes from past incidents.
  - **Mitigation:** Use **Mimir** cAdvisor/process metrics + **Tempo** traces to pinpoint misbehaving containers, and run short-lived, on-demand profiling (`perf` on the host or temporary `/debug/pprof` capture on Go services) only when actively diagnosing a persistent anomaly.

### Re-Evaluation Triggers
This ADR should be superseded (`Superseded by ADR-XXX`) if any of the following occur:
1. `205hlab` deploys custom-authored, long-running backend services (e.g., Go, Rust, C++, or Python APIs) where function-level profiling directly drives code optimization.
2. Persistent, unexplained CPU or memory regressions occur in core Go/C infrastructure (Traefik, Authentik, Mimir, PostgreSQL) that cannot be diagnosed with Mimir metrics, Loki logs, and Tempo traces.
3. Hardware migrates to a higher-headroom multi-node or ECC-backed cluster running custom workloads that justify continuous profiling in production (until then, eBPF profiling experimentation belongs in the isolated staging/R&D lab).

## Compliance & Verification (Fitness Functions)

- **Alloy Privilege Boundary:** [`compose/alloy/compose.yaml`](../../compose/alloy/compose.yaml) retains `no-new-privileges:true` and contains no `pid: host`, `privileged: true`, or `cap_add` (`CAP_BPF`, `CAP_PERFMON`, `CAP_SYS_ADMIN`) entries.
- **No Active Profiling Pipeline:** [`compose/alloy/config/`](../../compose/alloy/config/) contains zero `pyroscope.*` components and no `compose/pyroscope/` stack exists in `compose/`.
- **Observability Baseline Intact:** Full **LGTM** telemetry remains verified via [ADR-010](ADR-010-centralized-loki-alloy-logging.md), [ADR-011](ADR-011-long-term-mimir-s3-metrics.md), and [ADR-012](ADR-012-lightweight-tempo-otel-tracing.md).
