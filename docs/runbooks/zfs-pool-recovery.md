# OpenZFS Pool Emergency Recovery Runbook (`BinPool`)

> [!NOTE]
> **Operational Purpose:**
> Executable Standard Operating Procedures for **OpenZFS `BinPool` emergencies** on the primary Ubuntu Server (Fujitsu ESPRIMO P710 · 2× 4 TB Hitachi Enterprise HDD Mirror) — covering host boot-loop / kernel `D`-state deadlock containment, `zdb` uberblock auditing, TXG rewind triage, read-only alternate-root rescue, **zero-extra-hardware mirror-split rebuild**, and single-drive physical replacement (`zpool replace`).
> **Navigation:** [`Runbooks Index`](README.md) · [`power-outage-and-storage-health.md`](power-outage-and-storage-health.md) · [`disaster-recovery.md`](disaster-recovery.md)
> **Related Architecture:** [`ADR-005`](../adr/ADR-005-decouple-smart-home-haos-appliance.md) · [`ADR-009`](../adr/ADR-009-centralized-rustfs-s3-object-storage.md) · [`ADR-011`](../adr/ADR-011-long-term-mimir-s3-metrics.md) · [`compose/rustfs/`](../../compose/rustfs/) · [`compose/prom-exporters/`](../../compose/prom-exporters/) · [Dashboards](../../grafana-dashboards/README.md)

---

## 🧭 Emergency Triage Decision Tree

```mermaid
flowchart TD
    Incident["BinPool Storage Emergency"] --> Check{"Primary Symptom?"}

    Check -->|"One drive FAULTED/DEGRADED or S.M.A.R.T. errors\n(Current_Pending_Sector > 0 / Offline_Uncorrectable > 0)"| BranchA["Branch A: Single-Drive Physical Replacement\n(zpool offline -> swap -> zpool replace -> scrub)"]

    Check -->|"Host boot-loop, hung zpool import in D state,\nor dmesg ZFS PANIC (both drives healthy on S.M.A.R.T.)"| Phase1["Branch B — Phase 1: Mask ZFS Boot Services\nStop BinPool Docker Stacks & Clear Kernel Lock"]

    Phase1 --> Phase2["Phase 2–3: zdb Uberblock Audit &\nFast Metadata-Only TXG Rewind (-F -T)"]
    Phase2 --> RewindOK{"Rewind Imports RW\nWithout Panic?"}

    RewindOK -->|"Yes"| Unmask["Unmask ZFS Boot Services\nVerify Data & Restart Stacks"]
    RewindOK -->|"No (same metaslab panic on oldest TXG)"| Phase4["Phase 4: Read-Only Alternate-Root Import\n(-N -o readonly=on -R /mnt/binpool_ro)\n+ Stage Tier-1 Datasets to /srv SSD"]
    Phase4 --> Phase5["Phase 5–7: Zero-Extra-Hardware Mirror-Split Rebuild\nWipe 1 Drive -> rsync -aHAX -> Cutover -> zpool attach"]
    Phase5 --> Phase8["Phase 8: Restore refreservation=371G,\nSamba (sharesmb=off), Boot Services & Stacks"]
```

---

## 🛑 Five Golden Safety Rules Before Touching `BinPool`

> [!CAUTION]
> Review and enforce all five rules before running any destructive ZFS or disk command:

1. **Always Resolve & Verify `/dev/disk/by-id/wwn-*` Before Wiping Any Disk:**
   Never use ephemeral `/dev/sdX` paths in destructive commands (`zpool labelclear`, `wipefs`, `zpool create`, `zpool attach`). Run `ls -l /dev/disk/by-id/wwn-*` and `zpool status -P BinPool`, and record `<DRIVE_A_WWN>` (untouched read-only source) vs. `<DRIVE_B_WWN>` (wiped target).
2. **NEVER Use `zpool add` When Re-Attaching the Second Drive — ALWAYS Use `zpool attach`:**
   `zpool add` appends a single-disk vdev and turns `BinPool` into a non-redundant RAID-0 stripe that cannot be reversed without rebuilding the entire pool. Always use `zpool attach` to restore `mirror-0`.
3. **Stage Irreplaceable Tier-1 Datasets to `/srv` Before Breaking Mirror Redundancy:**
   Copy small critical datasets (documents, manual/DB/appliance backups, and local S3 storage — identified from `/srv/binpool-recovery/binpool-layout.txt`) onto the 480 GB `/srv` SSD (`/srv/binpool-recovery/`) before wiping the first mirror half so a single-drive fault mid-migration cannot cause data loss.
4. **Stop `BinPool`-Dependent Docker Stacks Before Import, Export, or Cutover:**
   If Docker containers start while `/BinPool` is unmounted, Docker auto-creates empty bind-mount stub directories under `/BinPool`, causing ZFS mount collisions and silent Cockpit import failures.
5. **Always Use `tmux` + `sudo bash -c '...'` + `rsync -aHAX --numeric-ids` for Multi-Hour Copies:**
   Multi-terabyte sequential HDD transfers take several hours; wrapping the loop inside `tmux` and `sudo bash -c '...'` prevents SSH disconnects and mid-transfer `sudo` credential timeouts while preserving numeric container UIDs/GIDs (`10001:10001` for S3 storage containers and dedicated service UIDs on backup datasets), hardlinks, and extended attributes.

---

## 🔧 Branch A: Single-Drive Physical Failure (`zpool replace`)

Use this branch when `zpool status -v BinPool` reports `DEGRADED` or `FAULTED`, or `smartctl` shows `Current_Pending_Sector > 0`, `Offline_Uncorrectable > 0`, or rising `Reallocated_Sector_Ct` on one 4 TB Hitachi HDD while the pool still imports cleanly.

1. **Identify the exact faulted drive WWN and confirm S.M.A.R.T. health:**
   ```bash
   zpool status -P BinPool
   ls -l /dev/disk/by-id/wwn-*
   sudo smartctl -H /dev/disk/by-id/<FAULTED_WWN>
   ```
2. **Offline the failing drive before shutdown/swap:**
   ```bash
   sudo zpool offline BinPool /dev/disk/by-id/<FAULTED_WWN>
   ```
3. **Replace the physical drive:**
   Power off cleanly (`sudo shutdown -h now`) if the chassis is non-hot-swap, swap the faulted HDD for a healthy 4 TB+ replacement drive, boot Ubuntu, and identify the new disk WWN:
   ```bash
   ls -l /dev/disk/by-id/wwn-*
   ```
4. **Initiate mirror replacement and monitor resilvering:**
   ```bash
   sudo zpool replace BinPool /dev/disk/by-id/<FAULTED_WWN> /dev/disk/by-id/<NEW_WWN>
   watch -n 10 zpool status BinPool
   ```
5. **Run a post-resilver verification scrub:**
   Once `zpool status BinPool` reports `ONLINE` with `0` errors across both mirror drives:
   ```bash
   sudo zpool scrub BinPool
   ```

---

## 🚨 Branch B: Unimportable Pool, Kernel Panic & Zero-Extra-Hardware Mirror-Split Rebuild

### Phase 1 — Break the Boot Loop & Isolate `BinPool`

When OpenZFS hits a fatal range-tree assertion (`zfs_panic_recover`) during boot auto-import, `txg_sync` hangs in `zio_deadman()` and leaves `zpool import` wedged in an unkillable kernel `D`/`D+` state (`txg_wait_synced`).

1. **Temporary GRUB Boot Bypass:**
   At the GRUB menu, press `e` on the Ubuntu entry, append the following parameters to the `linux` kernel line, and boot with `Ctrl+X`:
   ```text
   systemd.mask=zfs-import-cache.service systemd.mask=zfs-import-scan.service
   ```
2. **Persist the Auto-Import Mask Until Recovery Completes:**
   Once SSH is reachable, mask both systemd units permanently for the duration of recovery so reboots return directly to a clean shell:
   ```bash
   sudo systemctl mask zfs-import-cache.service zfs-import-scan.service
   zpool list   # Expected: "no pools available"
   ```
3. **Stop All `BinPool`-Dependent Docker Stacks:**
   Stop any running containers that bind-mount `/BinPool` (especially `rustfs`, `mimir`, `databasus`, `paperless`, `jelly`, `servarr`, `downloaderr`, `kavita`) so they do not error-loop or recreate empty stub directories under `/BinPool`.
4. **Clear an Unkillable Kernel `D`-State Deadlock:**
   If a prior `zpool import` attempt already hung in `txg_wait_synced`, a standard `sudo reboot` will hang waiting on `job session ... scope/stop running`. Force an immediate kernel reset:
   ```bash
   sudo reboot -f
   ```
   *(Safe when `BinPool` is not imported read-write and the root OS SSD uses journaled `ext4`.)*

---

### Phase 2 — Kernel Panic, S.M.A.R.T. & Uberblock Ring-Buffer Audit

1. **Capture the exact ZFS panic signature and import phase:**
   ```bash
   sudo dmesg -T | grep -i -A 8 "PANIC"
   sudo tail -n 20 /proc/spl/kstat/zfs/dbgmsg
   ```
2. **Verify both physical HDDs are healthy:**
   Confirm whether corruption is physical disk failure (route to Branch A) or in-memory/on-disk metadata corruption on healthy hardware:
   ```bash
   ls -l /dev/disk/by-id/wwn-*
   sudo smartctl -H /dev/disk/by-id/<DRIVE_A_WWN>
   sudo smartctl -H /dev/disk/by-id/<DRIVE_B_WWN>
   ```
3. **Inspect the raw 128-entry uberblock ring buffer via `zdb`:**
   Reading raw uberblocks bypasses hung ZFS kernel locks and reveals the oldest surviving transaction group (`<OLDEST_TXG>`):
   ```bash
   sudo zdb -ul /dev/disk/by-id/<DRIVE_A_WWN>-part1 | awk '/txg =/ {print $3}' | sort -nu | head -n 10
   ```

---

### Phase 3 — Fast Metadata-Only TXG Rewind Triage

1. **Disable slow full data-block verification during rewind testing** (cuts scan time from hours to minutes):
   ```bash
   echo 0 | sudo tee /sys/module/zfs/parameters/spa_load_verify_data
   sudo zpool import -F -T <OLDEST_TXG> BinPool
   ```
2. **Monitor import phases in a second SSH session:**
   ```bash
   sudo tail -f /proc/spl/kstat/zfs/dbgmsg
   grep -E "sd[a-z] " /proc/diskstats
   ```
3. **Evaluate the outcome:**
   - **If import succeeds read-write without panic:** Verify datasets, restore `spa_load_verify_data=1`, unmask ZFS boot services, and run `sudo zpool scrub BinPool`.
   - **If `dbgmsg` logs `spa_load(BinPool, config trusted): LOADED` and then panics during `Syncing ZIL claims` on the same metaslab:** All file data and directory trees are intact, but the space-map corruption predates every uberblock in the ring buffer. OpenZFS has **no in-place `fsck`** to rebuild a corrupted space map — stop rewind attempts immediately, clear the `D`-state deadlock (`sudo reboot -f`), and proceed to Phase 4.

---

### Phase 4 — Read-Only Alternate-Root Mount & Tier-1 SSD Safety Net

Importing with `-o readonly=on` bypasses ZIL claim syncing and the write allocator/metaslab allocatable map completely, allowing 100% of intact datasets to be read cleanly.

1. **Import `BinPool` read-only under an alternate root (`/mnt/binpool_ro`)** to avoid colliding with any Docker stub directories under `/BinPool`:
   ```bash
   sudo mkdir -p /mnt/binpool_ro
   sudo zpool import -f -N -o readonly=on -R /mnt/binpool_ro BinPool
   sudo zfs mount -a
   zfs list -r BinPool
   ```
2. **Export the exact dataset layout and properties before touching any disk:**
   ```bash
   sudo mkdir -p /srv/binpool-recovery
   zfs list -r -o name,used,avail,mountpoint,compression,recordsize,atime,xattr,acltype,quota,refreservation BinPool \
     | sudo tee /srv/binpool-recovery/binpool-layout.txt
   ```
3. **Check free space on `/srv` and stage irreplaceable Tier-1 datasets to the 480 GB SSD:**
   Verify available space first with `df -h /srv` and `/srv/binpool-recovery/binpool-layout.txt`, then back up small critical datasets before breaking mirror redundancy:
   ```bash
   df -h /srv
   sudo bash -c '
   # Replace placeholders with your small critical datasets from /srv/binpool-recovery/binpool-layout.txt
   for ds in <TIER1_DATASET_1> <TIER1_DATASET_2> <TIER1_DATASET_3>; do
     echo "=== Staging Tier-1 dataset: $ds ==="
     mkdir -p "/srv/binpool-recovery/$ds"
     rsync -aHAX --numeric-ids --info=progress2 \
       "/mnt/binpool_ro/BinPool/$ds/" \
       "/srv/binpool-recovery/$ds/"
   done
   '
   ```

---

### Phase 5 — Zero-Extra-Hardware Mirror Split & Clean Pool Creation

> [!CAUTION]
> Verify the exact `wwn-*` mapping via `zpool status -P BinPool` and `ls -l /dev/disk/by-id/wwn-*` before wiping. Wipe **only `<DRIVE_B_WWN>`** while leaving `<DRIVE_A_WWN>` untouched as the degraded read-only source.

1. **Confirm WWN assignment, export `BinPool`, and wipe only Drive B (`<DRIVE_B_WWN>`):**
   ```bash
   # Verify exact disk IDs before wiping
   zpool status -P BinPool
   ls -l /dev/disk/by-id/wwn-*

   # Export read-only pool and clear ZFS/partition signatures on Drive B ONLY
   sudo zpool export BinPool
   sudo zpool labelclear -f /dev/disk/by-id/<DRIVE_B_WWN>-part1
   sudo wipefs -a /dev/disk/by-id/<DRIVE_B_WWN>
   ```
2. **Re-import degraded read-only `BinPool` on untouched Drive A (`<DRIVE_A_WWN>`):**
   ```bash
   sudo zpool import -f -N -o readonly=on -R /mnt/binpool_ro BinPool
   sudo zfs mount -a
   ```
3. **Initialize clean single-drive target pool `BinPoolNew` on Drive B (`<DRIVE_B_WWN>`):**
   ```bash
   sudo zpool create -f \
     -o ashift=12 \
     -O compression=lz4 \
     -O xattr=sa \
     -O acltype=posix \
     BinPoolNew /dev/disk/by-id/<DRIVE_B_WWN>
   ```
4. **Recreate every `BinPool` child dataset using the exact properties and quotas recorded in `/srv/binpool-recovery/binpool-layout.txt`:**
   ```bash
   # Recreate each dataset using the exact properties saved in /srv/binpool-recovery/binpool-layout.txt
   sudo zfs create -o compression=<COMPRESSION> -o recordsize=<RECORDSIZE> -o atime=<on|off> -o quota=<QUOTA> BinPoolNew/<DATASET_NAME>

   # Example for datasets without a quota cap (e.g., object storage / S3 backing dataset)
   sudo zfs create -o compression=zstd -o recordsize=128K -o atime=off BinPoolNew/<S3_DATASET>
   ```
5. **Confirm both pools are mounted simultaneously** (`BinPool` `DEGRADED`/RO at `/mnt/binpool_ro/BinPool` and `BinPoolNew` `ONLINE`/RW at `/BinPoolNew`):
   ```bash
   zpool list
   zfs list -r BinPool BinPoolNew
   ```

---

### Phase 6 — Permission-Preserving Data Migration (`tmux` + `rsync`)

Full migration of ~1.8 TiB across sequential 4 TB enterprise HDDs takes ~5 hours (~110–135 MB/s). Run the loop inside `tmux` with `sudo bash -c '...'` so SSH drops and mid-transfer `sudo` credential timeouts cannot interrupt the copy:

```bash
tmux new -s zfs_rebuild
sudo bash -c '
# List every child dataset from /srv/binpool-recovery/binpool-layout.txt (or discover dynamically via zfs list)
for ds in <DATASET_1> <DATASET_2> <DATASET_3>; do
  echo "=== Copying $ds ==="
  rsync -aHAX --numeric-ids --info=progress2 \
    "/mnt/binpool_ro/BinPool/$ds/" \
    "/BinPoolNew/$ds/"
done
'
```

Before proceeding to cutover, verify 1:1 dataset usage, zero pool errors, and preserved container numeric ownership (`10001:10001` for RustFS):

```bash
zfs list -r BinPool BinPoolNew
zpool status BinPoolNew
stat -c "%u:%g %n" /BinPoolNew/<S3_DATASET>/data /BinPoolNew/<S3_DATASET>/logs
```

---

### Phase 7 — Cutover, Rename & Restore Mirror Redundancy

1. **Force-export the old read-only `BinPool` and wipe Drive A (`<DRIVE_A_WWN>`):**
   *(Use `zpool export -f` to clear busy handles — `zpool destroy` fails on read-only pools.)*
   ```bash
   sudo zpool export -f BinPool
   sudo zpool labelclear -f /dev/disk/by-id/<DRIVE_A_WWN>-part1
   sudo wipefs -a /dev/disk/by-id/<DRIVE_A_WWN>
   ```
2. **Clear Docker bind-mount stub directories at `/BinPool` and rename `BinPoolNew` → `BinPool`:**
   ```bash
   # Remove stub directory ONLY if /BinPool is confirmed unmounted
   mountpoint -q /BinPool || sudo rm -rf /BinPool

   sudo zpool export BinPoolNew
   sudo zpool import BinPoolNew BinPool
   ```
3. **Re-attach Drive A (`<DRIVE_A_WWN>`) to Drive B (`<DRIVE_B_WWN>`) to rebuild `mirror-0`:**
   ```bash
   sudo zpool attach BinPool \
     /dev/disk/by-id/<DRIVE_B_WWN> \
     /dev/disk/by-id/<DRIVE_A_WWN>
   ```

> [!CAUTION]
> Double-check that the command above is **`zpool attach`** (never `zpool add`). Monitor the resilver (`~4–5 hours` for ~1.8 TiB at ~110–120 MB/s) until `BinPool` shows `ONLINE` with `0` errors on both mirror drives:
> ```bash
> watch -n 15 zpool status BinPool
> ```

---

### Phase 8 — Restore Pool Properties, Samba, Boot Services & Docker Stacks

1. **Restore the 10% free-space reservation, keep native ZFS SMB disabled, and restart Samba:**
   ```bash
   sudo zfs set refreservation=371G BinPool
   # Apply to every Samba-shared dataset on BinPool
   sudo zfs set sharesmb=off BinPool/<SMB_DATASET_1> BinPool/<SMB_DATASET_2>
   sudo systemctl restart smbd
   ```
2. **Re-enable ZFS boot auto-import and restore default data verification:**
   ```bash
   sudo systemctl unmask zfs-import-cache.service zfs-import-scan.service
   echo 1 | sudo tee /sys/module/zfs/parameters/spa_load_verify_data
   ```
3. **Restart `BinPool`-dependent Docker stacks in dependency order:**
   Start `rustfs` first → `mimir` and `databasus` → `paperless`, `jelly`, `servarr`, `downloaderr`, and `kavita`. Confirm:
   - RustFS S3 buckets (`databasus-backups`, `dockhand-backups`, `mimir-blocks`) are healthy and writable.
   - Samba shares are readable from LAN clients.
   - Grafana **OpenZFS — Pools & ARC Storage** ([`zfs-storage.json`](../../grafana-dashboards/hardware/zfs-storage.json)) reports `ONLINE` and `0` errors.
4. **Remove temporary recovery staging directories ONLY after resilver finishes cleanly with `0` errors:**
   ```bash
   sudo rm -rf /srv/binpool-recovery /mnt/binpool_ro
   ```

---

## 💡 Critical Operational Gotchas & Pitfalls

1. **Docker Bind Mounts Block ZFS Auto-Mount:** When `BinPool` is offline, Docker auto-creates empty stub folders under `/BinPool`, causing Cockpit ZFS imports to fail silently and blocking native mountpoints. Always import to `-N -R /mnt/binpool_ro` during recovery and run `mountpoint -q /BinPool || sudo rm -rf /BinPool` before mounting the rebuilt pool.
2. **Cockpit's `Share` Column vs. Samba (`smb.conf`):** Cockpit's ZFS tab only displays ZFS's native `sharesmb` property. Because `205hlab` configures SMB shares via Samba (`/etc/samba/smb.conf` / Cockpit File Sharing), setting `sharesmb=on` throws `SMB share creation failed`; keeping `sharesmb=off` and restarting `smbd` is the correct state.
3. **Why `zpool scrub` Cannot Fix RAM-Originated Space-Map Corruption:** A scrub only heals checksum mismatches between mirror copies. When a silent bitflip corrupts a space map in non-ECC RAM *before* ZFS calculates the block checksum, ZFS writes identical corrupt blocks with mathematically valid checksums to both mirror drives. Additionally, `zpool scrub` cannot run on a read-only pool.
4. **Why Cockpit Shows `ONLINE / 0 errors / Allocated: 0 B` During Read-Only Import:** On `readonly=on` imports, ZFS skips loading metaslab allocatable maps (producing `Allocated: 0 B` in the UI), and the `0 errors` scan line reflects the *prior* monthly scrub rather than live read-write health.
5. **`rsync -aHAX --numeric-ids` Is Mandatory for Container Volumes:** Preserves numeric UIDs/GIDs (such as `10001:10001` for S3 storage containers and dedicated service UIDs on backup datasets), hardlinks, and extended attributes without host-user remapping.
6. **`zpool destroy` Fails on Read-Only Pools:** Always decommission a read-only source pool using `zpool export -f`, `zpool labelclear -f /dev/disk/by-id/<WWN>-part1`, and `wipefs -a /dev/disk/by-id/<WWN>`.
7. **`zpool attach` vs. `zpool add`:** `zpool attach` restores `mirror-0` redundancy; `zpool add` appends an unmirrored stripe vdev.
8. **Multi-Hour Transfers & Unkillable Kernel `D` State:** Run long `rsync` loops inside `tmux` with `sudo bash -c '...'` to survive SSH drops and `sudo` timeouts, and use `sudo reboot -f` when `zpool import` is wedged in `txg_wait_synced`.

---

## 🛠️ Quick-Reference ZFS Emergency Diagnostics Cheat Sheet

| Purpose | Command |
| :--- | :--- |
| **Bypass auto-import at GRUB** | Append `systemd.mask=zfs-import-cache.service systemd.mask=zfs-import-scan.service` to the `linux` kernel line |
| **Disable ZFS auto-import (CLI)** | `sudo systemctl mask zfs-import-cache.service zfs-import-scan.service` |
| **Re-enable ZFS auto-import (CLI)** | `sudo systemctl unmask zfs-import-cache.service zfs-import-scan.service` |
| **Check live ZFS import phase** | `sudo tail -n 20 /proc/spl/kstat/zfs/dbgmsg` |
| **Check for ZFS space-map panics** | `sudo dmesg -T \| grep -i -A 8 "PANIC"` |
| **List oldest TXGs on disk (`zdb`)** | `sudo zdb -ul /dev/disk/by-id/<DRIVE_A_WWN>-part1 \| awk '/txg =/ {print $3}' \| sort -nu \| head -n 10` |
| **Skip data scan during rewind test** | `echo 0 \| sudo tee /sys/module/zfs/parameters/spa_load_verify_data` |
| **Emergency RO rescue import** | `sudo zpool import -f -N -o readonly=on -R /mnt/binpool_ro BinPool && sudo zfs mount -a` |
| **Restore 2-way mirror (`attach`)** | `sudo zpool attach BinPool /dev/disk/by-id/<DRIVE_B_WWN> /dev/disk/by-id/<DRIVE_A_WWN>` |

---

## ✅ Post-Recovery Sign-Off Checklist & 🛡️ Preventive Hardening

### Post-Recovery Sign-Off

- [ ] `zpool status BinPool` confirms resilver completed with `0` Read/Write/Checksum errors and `ONLINE` mirror state across both 4 TB Hitachi HDDs.
- [ ] All datasets recorded in `/srv/binpool-recovery/binpool-layout.txt`, their quotas/properties, and `refreservation=371G` verified via `zfs list -r -o name,used,avail,quota,refreservation BinPool`.
- [ ] `sharesmb=off` verified on shared datasets, `smbd` restarted, and LAN SMB shares readable.
- [ ] `zfs-import-cache.service` & `zfs-import-scan.service` unmasked and `spa_load_verify_data=1` restored.
- [ ] `rustfs`, `mimir`, `databasus`, and all `BinPool`-dependent Docker stacks healthy; S3 buckets (`databasus-backups`, `dockhand-backups`, `mimir-blocks`) verified.
- [ ] Temporary recovery directories removed (`sudo rm -rf /srv/binpool-recovery /mnt/binpool_ro`).

### Preventive Hardening (Fujitsu ESPRIMO P710 Non-ECC Host)

- **Non-ECC DDR3 RAM Validation (`MemTest86+`):** Run at least 2–4 full passes on all 32 GB of non-ECC DDR3 RAM during maintenance windows (semi-annually and after any unexplained metadata corruption) to rule out a degraded DIMM causing silent in-memory bitflips.
- **Kernel / OpenZFS DKMS Compatibility Guard:** Before accepting major Ubuntu HWE kernel upgrades (e.g., `7.0.x` kernel jumps), verify OpenZFS DKMS module compatibility and release notes to avoid log-spacemap flush regressions.
- **3-2-1 Offsite S3 Replication:** Because the local RustFS S3 dataset resides on `BinPool` and shares the same physical failure domain, enforce scheduled encrypted `rclone` replication of `databasus-backups` and `dockhand-backups` to offsite object storage (Backblaze B2 or Cloudflare R2) as tracked in [`disaster-recovery.md`](disaster-recovery.md).

---

## 📚 Reference Incident Case Study: `INC-2026-12-13-ZFS-01`

<details>
<summary><strong>Click to expand RCA, kernel panic mechanics, and 23-hour chronology for INC-2026-12-13-ZFS-01</strong></summary>

### Incident Summary

| Field | Details |
| :--- | :--- |
| **Incident ID** | `INC-2026-12-13-ZFS-01` |
| **Window** | `2026-12-13` → `2026-12-14 04:34 EET` *(~23 hours total elapsed resolution)* |
| **Severity** | `SEV-1` *(Primary bulk storage & local RustFS S3 tier offline; host boot-loop / kernel `D`-state deadlock)* |
| **Host & Kernel** | Primary Ubuntu Server (Fujitsu ESPRIMO P710 · 32 GB Non-ECC DDR3 RAM · Ubuntu LTS Kernel `7.0.0-48-generic`) |
| **Affected Pool** | `BinPool` *(2× 4 TB Hitachi HGST HUS72404 Enterprise HDDs in OpenZFS Mirror)* |
| **Data Loss (RPO)** | **0 B** *(1.77 TiB across 100% of 7 datasets recovered)* |

### Root Cause (`ms_id=145` Metaslab Space-Map Overlap)

During every read-write import, OpenZFS hit a fatal range-tree assertion in metaslab 145 (`ms_id=145`) because two free-space ranges overlapped — **Segment B** (`0x2451522e000 → 0x2451522f000`, `4 KiB`) sat completely nested inside **Segment A** (`0x2451522b000 → 0x2451522f000`, `16 KiB`):

```text
PANIC: zfs: rt={spa=BinPool vdev_guid=14621823592352841007 ms_id=145 ms_allocatable}:
adding segment (offset=2451522b000 size=4000) overlapping with existing one (offset=2451522e000 size=1000)
```

Because both physical Hitachi HDDs had `0` bad sectors, clean S.M.A.R.T. attributes, and `0` SATA/I/O errors, the corruption originated in host memory or kernel space before hitting disk:
1. **Non-ECC DDR3 Bitflip (Primary Suspect):** A silent bitflip corrupted `ms_id=145`'s in-memory space-map tree *before* ZFS calculated the block checksum, writing valid checksums for corrupted metadata identically to both mirror drives. Continuous small-block I/O (`mimir`, `rustfs`) keeps space maps active in RAM longer.
2. **Kernel / OpenZFS Module Edge Case (Secondary Suspect):** Out-of-tree OpenZFS module race condition on kernel `7.0.0-48-generic` (`PREEMPT lazy`) during log-spacemap flushing.

```mermaid
flowchart TD
    Import["zpool import BinPool"] --> Mode{"Import Mode?"}
    Mode -->|"readonly=on"| RO["spa_load() walks directory trees\nand verifies block checksums"]
    RO --> ROSuccess["ONLINE (Read-Only)\nNever loads ms_id=145 allocatable map\nAll 7 datasets readable"]
    Mode -->|"Read-Write (Default or -F -T)"| RW["spa_load() passes -> Syncing ZIL claims\n(Writes new TXG)"]
    RW --> Alloc["z_wr_iss -> zio_dva_allocate\n-> metaslab_load(ms_id=145)"]
    Alloc --> Panic["Overlap Detected -> zfs_panic_recover()\ntxg_sync hangs in zio_deadman()"]
    Panic --> Deadlock["zpool import permanently hung\nin kernel D state (txg_wait_synced)"]
```

### Condensed 9-Phase Chronology

| Phase | Action Taken | Result / Observation |
| :--- | :--- | :--- |
| **1. Containment** | Masked `zfs-import-cache.service` & `zfs-import-scan.service` via GRUB, then `systemctl mask`; stopped `rustfs` and `mimir`. | Stopped boot-loop panics; SSH stabilized (`zpool list` returned `no pools available`). |
| **2. Rewind Triage** | Verified full data+metadata at TXG `1300775` (`LOADED`), then ran metadata-only rewind (`spa_load_verify_data=0`). | Metadata passed (`2.96 GB` read), then panicked on `ms_id=145` during ZIL sync (`txg_wait_synced` D-state deadlock). |
| **3. Uberblock Audit** | Audited ring buffer via `zdb -ul`; oldest valid TXG was `1300750` (newest `1300780`); attempted final rewind to `1300750`. | Hit identical `ms_id=145` panic; confirmed corruption predated all 128 uberblocks and in-place rewind was exhausted. |
| **4. Read-Only Mount** | `sudo reboot -f`; CLI RO import with `-f -N -o readonly=on -R /mnt/binpool_ro` + `zfs mount -a` (bypassed `/BinPool` Docker stubs). | Pool mounted cleanly; all 7 datasets verified readable. |
| **5. Tier-1 Safety Net** | Staged the 5 small Tier-1 critical datasets (~52 GB) to `/srv/binpool-recovery` + saved layout properties. | Irreplaceable data secured on 480 GB `/srv` SSD before breaking mirror redundancy. |
| **6. Mirror Split** | Exported `BinPool`, wiped only target Drive B (`labelclear` + `wipefs -a`), re-imported degraded RO `BinPool` on Drive A, created `BinPoolNew` + 7 datasets. | `BinPool` (`DEGRADED`, RO) and `BinPoolNew` (`ONLINE`, RW) mounted simultaneously. |
| **7. Full Migration** | Executed `rsync -aHAX --numeric-ids --info=progress2` loop inside `tmux` (`23:26 → 04:29`; the two largest bulk datasets completed in 2h33m @ 132 MB/s and 2h13m @ 111 MB/s). | **100% of data migrated** (`1.77 TiB` allocated, `0` errors, 1:1 dataset match). |
| **8. Cutover & Resilver** | Force-exported RO `BinPool`, wiped Drive A, cleared `/BinPool` stubs, renamed `BinPoolNew` → `BinPool`, ran `zpool attach` to rebuild `mirror-0`. | `BinPool` back `ONLINE` at `/BinPool`; resilver running at `114 MB/s` (~4h26m ETA, `0` errors). |
| **9. Service Restore** | Set `refreservation=371G`, `sharesmb=off`, restarted `smbd`, unmasked ZFS boot services, verified SMB shares & cleared stacks for startup. | Full service restoration with `0 B` data loss. |

</details>
