# Aether ROCm Worker Stability Investigation (Task 048)

| Field | Value |
|-------|-------|
| Task | `ROCM-STABILITY-048` (Task 048) |
| Host investigated | `aether` (read-only, SSH BatchMode only) |
| Investigation window | 2026-10-19 through 2026-12-16 (baseline/supplemental `14:15:18Z`–`14:32:08Z`; interim interactive `15:06:33Z`–`15:06:47Z`; persisted final snapshot `15:27:04Z`) |
| Branch / base | `investigate/rocm-worker-stability` from `f431c04d2df5ff9ec9db661c6662ad1c1137ce97` |
| Production changes | None. Read-only investigation only. |
| Raw evidence | Host-local outside Git; this report contains sanitized summaries only. Evidence root: `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z/` |
| Methodology / manifest | Outside Git in the evidence root: `analysis/methodology.md`, `analysis/reproduce_incident_analysis.py`, `analysis/reconciliation-results.txt`, and `evidence-sha256-manifest.txt` |

## 1. Executive summary

The historical "worker instability" on Aether is not one failure mode. Deduplication
of retained systemd user-journal records found **147 unique failure events** in four
distinct classes:

| Class | Unique events | Window (UTC) | Status |
|-------|---------------|--------------|--------|
| Configuration/startup exit-code failures | 74 | 2026-10-19 22:04:01–22:16:47 | Resolved; not GPU/ROCm |
| Early low-memory systemd `oom-kill` | 29 | 2026-10-20 22:43:44–2026-10-24 16:56:29 | Cause unresolved; kernel logs missing |
| High-memory kernel-confirmed OOM kills | 8 | 2026-10-31 14:23:59–2026-11-19 10:19:39 | Last occurred 2026-11-19 |
| ROCm/HIP illegal-address `core-dump` | 36 | 2026-10-28 03:18:26–2026-12-14 22:24:34 | Signature repeats through v0.10.0 cutover eve |

Key conclusions:

- The **Oct 19 exit-code burst** was a missing-queue-path configuration/startup
  error inside the service restart loop, not a ROCm failure. It stopped when the
  worker started successfully at 22:16:58.
- The **Oct 20–24 OOM kills** had modest per-service memory peaks (1.6–2.1 GiB),
  mostly as 3-attempt retry loops for individual jobs. Kernel logs for that period
  are not retained, so the system-wide trigger cannot be established.
- The **Oct 31 / Nov 5 / Nov 19 OOM kills** are directly matched 1:1 to kernel
  `Out of memory: Killed process ... (lt)` records. In every case the worker
  process itself held ~24.6–27.3 GiB anonymous RSS, with 4.7–6.6 GiB swap peak.
  All eight events cluster around three long-duration audio jobs (~9.4–9.9 hours)
  that were retried three times each before failing with `worker_interrupted`
  (`max attempts exceeded`). `strata` started Oct 30 19:51:44, just before this
  series; at baseline its KFD process row allocated ~66.95 GB VRAM and rocm-smi
  reported device-wide GPU use 100% (per-process GPU utilization was not
  measured). The kernel records show the OOM victim (`lt`) holding large
  anonymous memory itself; `strata` presence is a contributing-pressure question,
  not a standalone explanation.
- The **36 ROCm core-dumps** share one observed signature across 36 independent
  incidents (this is not a controlled reproduction): `rocdevice.cpp`
  `Memory Fault Error` inside CTranslate2's ROCm/HIP Thrust `__fill` kernel,
  followed by `terminate` (`illegal memory access` or `device free failed:
  hipErrorIllegalAddress`), SIGABRT, and `code=dumped`. Each has a matching kernel
  amdgpu page-fault cluster (10 page-fault records) and matching `Process lt` PID.
  The last events include Dec 7 (6), Dec 11 (1), and Dec 14 (3). There are no
  retained coredump files and no GPU reset/timeout kernel lines.
- Recorded idle-unload log lines do not establish idle unload as a cause of or
  protection against the core-dumps: 32 of 36 crashing process lifetimes contain
  at least one recorded `Unloading idle model` line and 4 contain none; every
  crashing block contains at least one recorded `Running yt-dlp CLI` line.
  Absence of a recorded unload line is not proof that no unload occurred; no
  control group or statistical test was performed, so these presence/absence
  observations do not establish an association or support causal exclusion.
  Crashes began before `strata` started and span the ROCm-era source revisions.
- Source comparison shows v0.10.0 (`910937e`) did not change worker loop, model
  cache, transcriber, job runner, or hardware behavior relative to v0.9.0. The
  Dec 14 core-dumps occurred before v0.10.0 cutover; no source-based reason exists
  to expect v0.10.0 alone to remove the ROCm fault.
- **Current state:** production worker PID 18380 (v0.10.0) was observed active
  with `NRestarts=0`, `Result=success`, `MemoryPeak=2,298,322,944` B, shared
  lock + slot 0 at both the `15:06:33Z`–`15:06:47Z` interim read-only observation
  and the persisted `15:27:04Z` final snapshot. Queue counts advanced normally
  through producer/worker activity (not investigation actions): at 15:06 the
  first read showed pending 76, processing 1, retry 0, completed 9684, failed
  260, cancelled 1816 (a second read showed pending 85), while the persisted
  15:27:04Z snapshot showed pending 351, processing 1, retry 1, completed 9691,
  failed 262, cancelled 1816, with no systemd worker failure or kernel
  OOM/GPU reset/page-fault match emitted by its since-14:15 filtered journal
  queries. Exact cause of the two additional failed records and one retry record
  was not captured. No production observation is claimed after 15:27:04Z.
- **Concurrency recommendation:** keep effective Aether worker concurrency at
  **one active worker**. Do not start a second worker while `strata` is active
  and the ROCm fault / long-audio memory behavior are unresolved. As a separate
  future guardrail, lower configured `max_workers` from 2 to 1 in an approved
  single-variable change if desired; concurrency was not shown to cause the past
  incidents because only one worker ran, but two workers would multiply host
  memory and GPU risk.

## 2. Current production baseline

Baseline evidence was captured read-only on Aether at
`2026-12-16T14:15:18Z`–`14:32:08Z`; an interim read-only observation was made at
`15:06:33Z`–`15:06:47Z`; the persisted final snapshot
(`analysis/final-health-snapshot.txt`) is dated `2026-12-16T15:27:04Z`. Raw host
output is stored outside Git.

### Host, OS, GPU

| Item | Observed |
|------|----------|
| OS / kernel | Ubuntu 25.10; kernel `6.17.0-41-generic` |
| Hardware | GMKtec `NucBox_EVO-X2`, BIOS `EVO-X2 1.05` (`06/06/2025`) |
| GPU | AMD Ryzen AI MAX+ 395 / Radeon 8060S, `gfx1151` |
| Reported VRAM | `103,079,215,104` B |
| Kernel cmdline | `amd_iommu=off ttm.pages_limit=33554432 ttm.page_pool_size=33554432 amdgpu.gttsize=81920` |
| Memory at baseline | ~30 GiB total, ~7.4 GiB used, ~23 GiB available; ~1.5 GiB swap used |

### Installed runtime and libraries

| Item | Observed |
|------|----------|
| `local-transcribe` | `0.10.0` |
| Python | `3.13.7` |
| `faster-whisper` | `1.2.1` |
| `ctranslate2` | `4.8.3` |
| `rocm-sdk-core` | `7.13.0a20260515` (from pipx venv ROCm SDK packages) |
| Loaded ROCm libraries | pipx `_rocm_sdk_core/lib` and `_rocm_sdk_libraries_gfx1151/lib`, plus mapped `/opt/rocm-7.2.0/lib/librocm-core.so.1.0.70200` |
| Worker library environment | No `LD_LIBRARY_PATH`; package import preloads ROCm libraries via `dlopen(RTLD_GLOBAL)` |
| Backend | `amd-rocm`; CTranslate2 uses its internal `cuda` device name |

### Service, worker, and configuration

| Item | Observed |
|------|----------|
| Unit | `local-transcribe-worker.service` (systemd user), enabled/active |
| ExecStart | `lt worker run --standby` via pipx venv (bare `lt` is absent from non-interactive PATH) |
| Main PID | `18380`, started `2026-12-16T04:06:01Z` |
| Restart policy | `Restart=on-failure`, `RestartUSec=10s`; no drop-ins |
| Resource limits | `MemoryMax/High/SwapMax=infinity`, `CPUQuota=infinity`, `TasksMax=37209` |
| Worker memory (baseline) | RSS ~894 MB; VmHWM ~2.36 GiB; cgroup memory ~492 MB; swap 0 |
| Locks | local flock, shared POSIX read `worker/worker.lock`, exclusive write `slot-0.lock` |
| FDs / maps | `/dev/kfd` + `/dev/dri/renderD128` open; 339 ROCm/HIP mappings |
| Config hash / key settings | sha256 `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`; `max_workers: 2`, `expected_nfs_version: 3`; queue path/UUID unchanged; config mtime Nov 14 20:41 |
| Mount | NFSv3 hard/TCP `local_lock=none`; NFS server clock ~6h07m behind client (file mtimes can look earlier than content timestamps; clocks not modified) |
| Other GPU consumer | `strata` PID `104831` (container cgroup), started Oct 30 19:51:44; KFD per-process VRAM allocation ~66.95 GB; opens `/dev/kfd` and render node. `rocm-smi` reported device-wide GPU use 100%; per-process GPU utilization attributable to `strata` was not measured (KFD CU occupancy `UNKNOWN`) |
| GPU memory | KFD per-process VRAM: worker ~255.7 MB; total device VRAM used ~67.37 GB of ~103.08 GB |
| Queue baseline | pending 0, processing 0, retry 0, completed 9678, failed 260, cancelled 1816; cap 2; active 1/2; slot 0 `aether-18380` |
| Queue hashes baseline | 32,650-file manifest `c506115e...`; worker state `20913077...`; compatibility `batch_status.json` `c67329e0...` |

### Read-only health observations: interim 15:06 vs persisted final 15:27

**Interim observation (`2026-12-16T15:06:33Z`–`15:06:47Z`).** This was an
interactive read-only console check during the investigation and was not saved
as a standalone evidence file; it is recorded here for reconciliation with the
persisted snapshot.

- Service active/running, PID 18380, `NRestarts=0`, `Result=success`,
  `MemoryCurrent=653,737,984` B, `MemoryPeak=2,298,322,944` B, swap 0.
- Queue at first read: pending 76, processing 1, retry 0, completed 9684,
  failed 260, cancelled 1816; a second read minutes later in the same observation
  showed pending 85 with the other counts unchanged; state heartbeat
  `15:06:47Z`, active job `4bd5ecf7-...`, 1/2 active workers.
- One normal idle unload occurred at `14:55:31Z`; no new systemd failure, ROCm
  fault, kernel GPU error, or OOM match appeared in the 14:15–15:06 window.
- Config hash and preserved failed record (`failed/3ae4d3b8-...json`, sha
  `e30a56f8...`), reservation (`keys/...json`, sha `a703b4cf...`), and
  compatibility export `batch_status.json` (`c67329e0...`) were unchanged.

**Persisted final snapshot (`analysis/final-health-snapshot.txt`, captured
`2026-12-16T15:27:04Z`).** This is the separate later observation; its values
differ because production queue activity continued between 15:06 and 15:27.

- Service active/running, PID 18380, `NRestarts=0`, `Result=success`,
  `MemoryCurrent=675,065,856` B, `MemoryPeak=2,298,322,944` B, swap 0.
- Queue: pending 351, processing 1, retry 1, completed 9691, failed 262,
  cancelled 1816; cap 2; active workers 1/2; slot 0 PID 18380 processing job
  `87eebbe0-...`; worker state hash `0cbf7854...`.
- Preserved failed record `e30a56f8...`, reservation `a703b4cf...`, config
  `e4d37bcd...`, and compatibility export `c67329e0...` remained unchanged.
- The snapshot command included filtered since-14:15 user-journal and kernel
  queries for systemd worker failures, ROCm fault lines, kernel OOM, GPU reset,
  and page-fault lines; those queries emitted no lines. The two additional failed
  records and one retry record are queue-level count changes, not systemd service
  failures; their exact cause was not captured in the snapshot and was not
  investigated in this documentation-only review.
- NFS timestamp offset was accounted for without changing clocks. No production
  observation is claimed after `15:27:04Z`.

## 3. Evidence inventory, deduplication, and limitations

### Retained evidence and hashes

| Source | Coverage / counts | Notes |
|--------|-------------------|-------|
| Worker systemd user journal | Captured `2026-12-16T14:24:44Z`; 19,708 lines; content `2026-10-19T22:04:01Z`–`2026-12-16T12:53:10Z`; 159 starts, 147 unique failure timestamps, 146 scheduled restarts; sha `85c43fb3...` | Deduplicated by unique failure timestamp + failing PID/context; not raw line counts |
| Kernel journal | Captured `2026-12-16T14:24:44Z`; 5,897 lines; content `2026-10-25T15:27:57Z`–`2026-12-16T04:27:49Z`; sha `ed59953e...` | Oct 19–24 kernel context not retained; later OOM/page-fault correlation available |
| Worker application log | Captured `2026-12-16T14:24:44Z`; 7,754 lines; content ends `2026-12-16T12:53:10Z`; 156 `Logging to:` starts; 257 idle unloads (first `2026-10-24 21:28:01`, last `2026-12-16 12:53:10`); 343 job-failed lines (mixed app/download/publish/interrupted errors); 33 CPU-fallback messages (all Oct 19 22:17–23:31); 7 duplicate-recovery warnings; sha `0e85d5cf...` | Job-failed count is not crash count |
| Coredump stores | Inventory captured `2026-12-16T14:24:43Z`; `coredumpctl` absent; `/var/crash`, `/var/lib/systemd/coredump`, `/var/lib/apport/coredump` empty/readable; apport enabled; `kernel.core_pattern` points to apport | No retained core files |

### Evidence coverage after the 12:53 UTC raw-log cutoff

The retained raw worker journal and worker application log end at
`2026-12-16T12:53:10Z`; the retained kernel journal ends at
`2026-12-16T04:27:49Z`. They do not contain a continuous post-12:53 stream.
Evidence after that cutoff consists only of the following supplemental
point-in-time captures/filtered queries under the evidence root:

| Supplemental file (relative to evidence root) | Capture time (UTC) | Content / observation window |
|-----------------------------------------------|--------------------|------------------------------|
| `queue/before-snapshot.txt` | `2026-12-16T14:15:18Z` | Baseline config summary/hash, service fields, queue state |
| `baseline/tool-availability-and-service.txt` | `2026-12-16T14:15:18Z` | Tool availability and user service status |
| `baseline/host-os-gpu-identity.txt` | `2026-12-16T14:16:30Z` | OS/kernel/firmware/GPU identity |
| `baseline/packages-runtime-process.txt` | `2026-12-16T14:16:30Z` | Packages/runtime, unit properties, worker process/fds/maps/locks |
| `baseline/memory-gpu-consumers-queue.txt` | `2026-12-16T14:16:30Z` | Memory/swap, NFS mounts, rocm-smi KFD VRAM/device GPU use, queue baseline, lock/state hashes |
| `baseline/rocm-libraries-and-wrapper.txt` | `2026-12-16T14:18:02Z` | ROCm library mappings and wrapper/runtime environment |
| `logs/retention-and-sizes.txt` | `2026-12-16T14:23:34Z` | Journal retention/boot list, log sizes, coverage counts, coredump directories |
| `coredump/coredump-and-apport-inventory.txt` | `2026-12-16T14:24:43Z` | Coredump directory inventory, apport/core_pattern, systemd coredump context |
| `baseline/other-gpu-consumer-and-system.txt` | `2026-12-16T14:32:08Z` | Other GPU consumer (`strata`) process/cgroup details and system-journal strata excerpts |
| Interactive read-only observation (not saved as a standalone evidence file) | `2026-12-16T15:06:33Z`–`15:06:47Z` | Interim service/queue/active-job check; values reconciled in section 2 and task record |
| `analysis/final-health-snapshot.txt` | Captured `2026-12-16T15:27:04Z` | Persisted final service/queue/hash snapshot plus filtered since-14:15 user/kernel journal queries (no failure-signature matches emitted) |

These captures support point-in-time statements at the listed times only; they
do not establish continuous incident coverage between `12:53:10Z` and
`15:27:04Z`, and no production observation is claimed after `15:27:04Z`.

### Deduplication and reproducible methodology

Each unique systemd failure timestamp (with its failing PID/context and matching
worker log block) is one incident. Repeated journal lines from a single crash,
including the ROCm register/kernel dump and 10 amdgpu page-fault records, were
counted once per PID/timestamp cluster. Crash-to-recovery destinations were
re-derived directly from the next worker startup recovery line, giving 35 retry
and 1 terminal failure for the 36 core-dumps.

Exact reproducible extraction, deduplication, and recovery-correlation
methodology is retained outside Git at
`.../evidence/task048-rocm-stability-20261216T1410Z/analysis/methodology.md`
with executable script `analysis/reproduce_incident_analysis.py` and output
`analysis/reconciliation-results.txt`. Run with:

```bash
python3 /home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z/analysis/reproduce_incident_analysis.py
```

The script reads `logs/worker-journal-raw.txt` and
`logs/kernel-journal-raw.txt`, matches
`Failed with result '([^']+)'` records, groups process blocks by systemd
`Started local-transcribe-worker.service`, checks signature/page-fault/OOM
sets, and joins each core-dump failure to the earliest next worker start plus
the earliest `Recovered processing job <uuid> -> <dest>/` line within 120
seconds; it asserts 147 unique failure timestamps (74 exit-code, 37 oom-kill,
36 core-dump), 36 unique core-dump jobs, and recovery destinations 35 retry /
1 failed matching `analysis/crash-recovery-mapping.tsv` row-for-row. The
original intermediate `analysis/incident-events.tsv` and
`analysis/incident-dedup.tsv` remain preserved outside Git; the raw-log script
and `crash-recovery-mapping.tsv` are the authoritative extraction/recovery
references for this report.

A full SHA-256 manifest of all retained evidence files (19 entries, including
the added methodology/script/reconciliation files, excluding the manifest
itself; manifest sha256 `ad1949c4...`) is preserved outside Git at
`.../evidence/task048-rocm-stability-20261216T1410Z/evidence-sha256-manifest.txt`.
It was generated from the evidence root with:

```bash
find . -type f ! -name 'evidence-sha256-manifest.txt' -print0 \
  | sort -z | xargs -0 sha256sum > evidence-sha256-manifest.txt
```

### Evidence limitations

- **Raw-stream cutoff:** raw worker journal/application-log content ends
  `2026-12-16T12:53:10Z` and kernel content ends `2026-12-16T04:27:49Z`;
  post-cutoff evidence is limited to the supplemental files/windows listed
  above. The 15:27 filtered journal queries emitted no failure-signature matches,
  but the absence of a continuous raw stream after 12:53 precludes a complete
  event-by-event account in that interval.
- **Kernel retention gap:** kernel journal starts `2026-10-25T15:27:57Z`, so the
  74 config failures (not kernel-related) and 29 Oct 20–24 OOM kills lack kernel
  OOM/page-fault records. The Oct 24 16:56:29 OOM event has no PID/worker-start
  block and only a 62.1M memory peak; treat it as a retained uncertainty.
- **No core files:** no `coredumpctl`, empty coredump directories, no saved core;
  deeper native stack/registers beyond the journal dump cannot be inspected.
- **No per-process GPU utilization:** `rocm-smi` reports device-wide GPU use
  100%; KFD shows `strata` VRAM allocation ~66.95 GB and worker ~255.7 MB, but
  per-process GPU utilization/occupancy is `UNKNOWN`, so `strata` numeric GPU
  use is not measured.
- **No controlled reproduction or statistical test:** the 36 native crashes
  share an observed signature, not a controlled reproduction; idle-unload
  findings are recorded log-line presence/absence only (4 blocks with no
  recorded unload line are not proof no unload occurred), and no association or
  causal exclusion is established.
- **NFS timestamp skew:** NFS server clock is ~6h07m behind Aether; all timeline
  ordering uses journal timestamps, not file mtimes. Clocks were not changed.
- **No active reproduction:** under the read-only safety constraints no GPU
  transcription, synthetic workload, fault reproduction, or competing inference
  was run.

## 4. Deduplicated UTC incident timeline

### 4.1 Configuration/startup exit-code burst — 74 unique events, 2026-10-19

All 74 occurred `2026-10-19T22:04:01Z`–`22:16:47Z` in ~10-second restart loops.
Each failing process raised:

`QueuePathError: No queue directory configured. Pass --queue-dir or set queue.path in ~/.config/local-transcribe/config.yaml`

at `cli_worker.py:78` / `queue_paths.py:157`. The final process PID 1013842
started at `22:16:58Z`, logged `Recovered processing job 9e27f869-... ->
retry/`, and ran normally. Between `22:17` and `23:31` the worker ran CPU fallback
(33 CPU-fallback warnings); after the ROCm-enabled backend/preload install and
service restart at `23:32:12Z` (PID 1043071), no further CPU-fallback warnings
appeared. This class is configuration/startup failure, not a ROCm crash.

### 4.2 Early low-memory systemd OOM kills — 29 unique events

Counts by date: Oct 20 = 6, Oct 21 = 12, Oct 22 = 3, Oct 23 = 3, Oct 24 = 5.
No matching kernel OOM records are retained for these dates.

| Failure (UTC) | PID | Systemd memory peak | Swap peak |
|---------------|-----|---------------------|-----------|
| 2026-10-20T22:43:44Z | 1050639 | 2.1G | 423.1M |
| 2026-10-20T22:44:15Z | 1361608 | 1.6G | 76K |
| 2026-10-20T22:45:12Z | 1361862 | 1.6G | — |
| 2026-10-20T22:47:59Z | 1362129 | 1.6G | 4.3M |
| 2026-10-20T22:49:06Z | 1362399 | 1.6G | — |
| 2026-10-20T23:17:14Z | 1362686 | 1.6G | 1.5M |
| 2026-10-21T00:20:33Z | 1368780 | 1.6G | 840K |
| 2026-10-21T00:20:56Z | 1369400 | 1.6G | — |
| 2026-10-21T00:21:30Z | 1369559 | 1.6G | — |
| 2026-10-21T02:36:02Z | 1369751 | 1.6G | — |
| 2026-10-21T09:16:16Z | 1370260 | 1.6G | 256K |
| 2026-10-21T09:19:39Z | 1371112 | 1.6G | — |
| 2026-10-21T11:34:13Z | 1371291 | 1.6G | 1.5M |
| 2026-10-21T11:52:24Z | 1372161 | 1.6G | — |
| 2026-10-21T19:40:45Z | 1372481 | 1.6G | — |
| 2026-10-21T20:02:11Z | 1373518 | 1.6G | 36K |
| 2026-10-21T20:03:30Z | 1373818 | 1.6G | — |
| 2026-10-21T22:30:43Z | 1373984 | 1.6G | 1M |
| 2026-10-22T07:07:05Z | 1374561 | 1.6G | — |
| 2026-10-22T21:09:18Z | 1375643 | 1.6G | — |
| 2026-10-22T23:20:50Z | 1377173 | 1.6G | 256K |
| 2026-10-23T14:16:57Z | 1378244 | 1.6G | 24K |
| 2026-10-23T14:25:14Z | 1379650 | 1.6G | — |
| 2026-10-23T17:47:16Z | 1379998 | 1.6G | 76K |
| 2026-10-24T06:41:12Z | 1381478 | 1.6G | — |
| 2026-10-24T14:29:49Z | 2994 | 1.7G | 599.3M |
| 2026-10-24T16:15:18Z | 5514 | 1.7G | 569.1M |
| 2026-10-24T16:56:09Z | 2933 | 2.1G | 975M |
| 2026-10-24T16:56:29Z | — | 62.1M | 16.3M |

These events mostly recurred in 3-attempt retry loops for individual jobs. Systemd
reported `oom-kill`, but the modest service peaks mean host-wide memory pressure
or victim selection cannot be reconstructed without the missing kernel logs.

### 4.3 High-memory kernel-confirmed OOM kills — 8 unique events

All eight match retained kernel `Out of memory: Killed process ... (lt)` records
1:1. Kernel victims had 24.6–27.3 GiB anonymous RSS, ~61–63 GiB total-vm,
`oom_score_adj:200`; systemd peaks were 24.7–26.8 GiB with 4.7–6.6 GiB swap peak.

| Failure (UTC) | PID | Systemd peak | Swap peak | Kernel context / job association |
|---------------|-----|--------------|-----------|----------------------------------|
| 2026-10-31T14:23:59Z | 112196 | 24.8G | 6.6G | kernel OOM matched; job `70c91746` attempt (long audio ~9.9h) |
| 2026-10-31T14:25:24Z | 130303 | 25.6G | 5.8G | kernel OOM matched; same job retry |
| 2026-10-31T14:26:47Z | 130427 | 26.8G | 4.7G | kernel OOM matched; same job -> failed 3/3 |
| 2026-11-05T04:06:45Z | 130535 | 24.7G | 6.5G | kernel OOM matched; job `8116b2f4` attempt (long audio ~9.4h) |
| 2026-11-05T04:09:13Z | 855286 | 25.2G | 5.9G | kernel OOM matched; same job retry (third attempt later core-dumped and failed) |
| 2026-11-19T10:15:59Z | 1248375 | 25.1G | 5.7G | kernel OOM matched; job `c7f04e45` attempt (long audio ~9.7h) |
| 2026-11-19T10:17:48Z | 1258728 | 25.7G | 5.2G | kernel OOM matched; same job retry |
| 2026-11-19T10:19:39Z | 1258852 | 26.1G | 4.7G | kernel OOM matched; same job -> failed 3/3 |

`strata` started Oct 30 19:51:44, before this series. Kernel invoker contexts
included `strata`, `tailscaled`, and `lt`, and global OOM selected the worker
process as the largest anonymous-memory holder. The series is therefore
confirmed as worker host-memory growth/OOM during long-duration jobs, with
system-wide pressure as a potential cofactor rather than a proven sole cause.

### 4.4 ROCm/HIP illegal-address core-dumps — 36 unique events

The 36 events share the following observed signature (repeat observation, not a
controlled reproduction):

- `:0:rocdevice.cpp:3576 ... Memory Fault Error [host: aether, GPU index: 0, ...]`
  in `thrust::THRUST_200805_400200_NS::hip_rocprim::__parallel_for::kernel<...>`
  and `__fill::functor<permutation_iterator<device_ptr<__half>,
  device_ptr<int const>>, __half>`.
- `terminate called after throwing an instance of 'std::runtime_error'` followed
  by `what(): CUDA failed with error an illegal memory access was encountered`
  (23 events) or `what(): device free failed: hipErrorIllegalAddress: an illegal
  memory access was encountered` (13 events).
- systemd: `Main process exited, code=dumped, status=6/ABRT`, then
  `Failed with result 'core-dump'`.
- Kernel: each has a matching amdgpu page-fault cluster of 10 page-fault records
  plus matching `Process lt pid`; 36 clusters total = 360 page-fault records.
  There are no kernel GPU reset or timeout records.
- Recovery from the next worker start: 35 -> `retry/`, 1 -> `failed/`
  (2026-11-05T04:51:11Z job `8116b2f4`, 3/3 attempts; this job also had the two
  Nov 5 OOM kills above).

Counts by date include **Dec 7 = 6, Dec 11 = 1, Dec 14 = 3** (also Nov 6 = 3,
Dec 2 = 3, and other single/double days).

| # | Failure (UTC) | PID | Systemd peak | Next-start recovery |
|---|---------------|-----|--------------|---------------------|
| 1 | 2026-10-28T03:18:26Z | 24233 | 12.2G | retry (`1b6b5e65`) |
| 2 | 2026-10-28T14:11:23Z | 35985 | 11.9G | retry (`607cd5c5`) |
| 3 | 2026-10-30T19:58:25Z | 42313 | 13.5G | retry (`a82637ae`) |
| 4 | 2026-10-31T03:31:54Z | 105057 | 10.6G | retry (`d305211e`) |
| 5 | 2026-11-05T04:51:11Z | 855492 | 25.7G | failed (`8116b2f4`) |
| 6 | 2026-11-06T09:10:04Z | 857054 | 4.9G | retry (`4c9db0f0`) |
| 7 | 2026-11-06T09:12:54Z | 909706 | 3G | retry (`2eb750c3`) |
| 8 | 2026-11-06T09:16:26Z | 909913 | 1.7G | retry (`e4ae67b7`) |
| 9 | 2026-11-10T14:29:45Z | 910154 | 19G | retry (`26256b4b`) |
| 10 | 2026-11-17T15:59:38Z | 1123518 | 9.8G | retry (`c896be74`) |
| 11 | 2026-11-19T03:49:30Z | 1213904 | 7.6G | retry (`0cefdd3d`) |
| 12 | 2026-11-20T14:26:40Z | 1258971 | 10.3G | retry (`ad4b0254`) |
| 13 | 2026-11-22T15:52:51Z | 1299376 | 10.7G | retry (`31f6b5a1`) |
| 14 | 2026-11-23T13:44:01Z | 3601018 | 7G | retry (`90f8af6c`) |
| 15 | 2026-11-28T23:57:55Z | 2104187 | 15.1G | retry (`93eeb76b`) |
| 16 | 2026-11-29T15:31:28Z | 3900994 | 7.9G | retry (`e4c58a47`) |
| 17 | 2026-11-30T14:24:56Z | 3909633 | 7.6G | retry (`650fa9a0`) |
| 18 | 2026-11-30T18:35:53Z | 3921760 | 6.1G | retry (`49bb74dd`) |
| 19 | 2026-12-02T18:11:33Z | 3927512 | 3.7G | retry (`692bd0bf`) |
| 20 | 2026-12-02T21:04:09Z | 3956834 | 4.7G | retry (`f210cfc4`) |
| 21 | 2026-12-02T21:33:43Z | 3960132 | 6.5G | retry (`81e07954`) |
| 22 | 2026-12-03T16:07:13Z | 3961025 | 9.1G | retry (`cc7b4323`) |
| 23 | 2026-12-04T14:51:25Z | 3971354 | 8.1G | retry (`4ac796b2`) |
| 24 | 2026-12-04T15:48:00Z | 3990254 | 1.8G | retry (`63011a22`) |
| 25 | 2026-12-07T03:35:44Z | 3991305 | 4.5G | retry (`f39f27e0`) |
| 26 | 2026-12-07T12:49:37Z | 4022406 | 6.1G | retry (`66ae4f9a`) |
| 27 | 2026-12-07T14:02:11Z | 4031451 | 4.2G | retry (`da03a65e`) |
| 28 | 2026-12-07T15:28:11Z | 4032904 | 2.9G | retry (`86a7ee6e`) |
| 29 | 2026-12-07T19:02:36Z | 4034955 | 2.7G | retry (`f04d29cf`) |
| 30 | 2026-12-07T21:27:48Z | 4039874 | 3.8G | retry (`ce162a21`) |
| 31 | 2026-12-08T15:34:59Z | 4052941 | 4.7G | retry (`59b140d4`) |
| 32 | 2026-12-08T17:22:26Z | 4062648 | 8.8G | retry (`978791b5`) |
| 33 | 2026-12-11T17:02:13Z | 4063795 | 10.4G | retry (`06d19e32`) |
| 34 | 2026-12-14T17:09:27Z | 4124930 | 8G | retry (`08895747`) |
| 35 | 2026-12-14T20:20:18Z | 4156054 | 3G | retry (`cbab3d95`) |
| 36 | 2026-12-14T22:24:34Z | 4158190 | 17.4G | retry (`f4669a5d`) |

Timing/log-presence observations (descriptive only, not a controlled comparison):
each crash followed the last recorded `Running yt-dlp CLI` line in its process
block by about 12 seconds to 42 minutes (0.2–41.7 min); every crashing block
contains at least one recorded yt-dlp line; 32 of 36 blocks contain at least one
recorded idle-unload line, while 4 contain none. Absence of a recorded unload
line is not proof that no unload occurred. These presence/absence observations
do not establish a statistical association or support causal exclusion with
respect to idle unload.

## 5. Source review and historical comparison

### Current v0.10.0 behavior

- **Import-time ROCm preload:** `src/local_transcribe/__init__.py` calls
  `hardware.prepare_gpu_runtime()` at import; `preload_rocm_libraries()` loads
  ROCm SDK `.so` files with `RTLD_GLOBAL`, best-effort and never raises.
  `gpu_backend()` identifies `amd-rocm` by mapped ROCm library markers;
  CTranslate2's device string remains `cuda` for both CUDA and ROCm builds.
- **Device resolution:** `transcriber.resolve_device_and_compute()` calls
  `prepare_gpu_runtime()`, resolves `auto`/GPU/ROCm, sets `CT2_USE_CUDA=0` on CPU
  fallback, and explicit `rocm` fails closed if ROCm is unusable. v0.10.0 baseline
  probe reports `amd-rocm` with one visible device.
- **Model lifecycle / idle unload:** `ModelCache` holds one `CachedModel` keyed by
  `(model, device, compute_type)`, default idle threshold 300s.
  `maybe_unload_idle()` only sets `self._entry = None`; it relies on CPython
  reference counting to destroy the CTranslate2/Whisper model, with no explicit
  `del`, `gc.collect()`, or accelerator-free call. The worker invokes idle
  maintenance only on the "nothing claimable" loop path (`worker.py`), so it does
  not run mid-transcription. `job_runner` calls `mark_used()` in a `finally`
  block after `transcribe_with_model()`, including on exceptions.
- **Construction/destruction:** `default_model_loader()` calls
  `WhisperModel(model_name, device=effective_device, compute_type=...)`;
  `transcribe_with_model()` runs `model.transcribe(...)` and iterates segments.
  No explicit model destructor or GPU cleanup exists; process exit/systemd
  restart releases the GPU context.
- **Exceptions / restart / shutdown:** `run_worker()` catches only Python
  `Exception` around job execution; OOM/SIGKILL and SIGABRT bypass Python
  handling and rely on systemd `Restart=on-failure` (10s). There is no custom
  SIGTERM/SIGINT handler in the queue worker (the legacy `pipeline.py` has one for
  `--direct`); normal/exception exits run `finally` to release claims, state,
  slot lock, shared `worker.lock`, and local flock; NLM locks release on process
  death. On restart `recover_processing()` checks per-job NLM claim locks and
  `promote_retries()` requeues retries. Recovery worked for all observed crashes:
  35 core-dump jobs went to `retry/`, 1 hit max attempts; no duplicate execution
  was observed.
- **Queue transitions/leases:** per-job claim locks, worker slots, shared legacy
  lock, and lease heartbeat are present in `worker.py`; recovery leaves
  non-readable/duplicate artifacts intact (7 duplicate-recovery warnings in the
  worker log). Attempt counts survive crash/retry until max attempts.

### Historical revisions

- `fe71870` / `16cf38c` (Oct 7) introduced idle unload and start-of-idle-clock
  after transcription; these were already ancestors of the ROCm backend change.
- `601b7f8` (Oct 19 23:06) added AMD ROCm backend/preload; Aether's first
  post-fix worker PID 1013842 initially used CPU fallback, then service restarted
  at `23:32:12Z` with ROCm active. First idle unload log is `2026-10-24 21:28:01`;
  first ROCm core-dump is `2026-10-28 03:18:26`. This temporal order supports
  ROCm enablement/idle-unload era relevance, but does not isolate either as the
  trigger.
- v0.9.0 multi-worker/recovery work (`ceb869c` / `42d12b2`, Nov 14) added
  concurrency, slots, NLM claim/recovery, and leases. Core-dumps already occurred
  Oct 28–Nov 6 before v0.9.0 and continued after; no evidence multi-worker code
  caused the core-dump signature. Aether's service restart at Nov 14 20:41:51
  and config mtime align with the 0.9 rollout, and Task 047 preflight records
  0.9.0 as the pre-upgrade Aether version.
- v0.10.0 (`910937e`, Dec 14 22:46) diff from v0.9.0 contains version stamp and
  queue reporting/status/worker-slot inspection/transcript filename helper
  changes only; no behavioral changes to worker loop, `ModelCache`,
  `transcriber`, `job_runner`, or `hardware`. Earlier diffs from `25b89f1` to
  `f431c04` are mostly typing/refactor/exception-narrowing plus the v0.9 worker
  concurrency/recovery rewrite. Source review therefore finds no v0.10.0
  fix for the ROCm fault; the Dec 14 core-dumps predate the Dec 16 v0.10.0
  cutover.

## 6. Root-cause assessment (confirmed facts vs hypotheses)

### A. Oct 19 exit-code burst — **confirmed, resolved**

- **Confirmed:** 74 unique startup failures, same `QueuePathError` missing
  queue-path configuration; ~10s systemd restart loop; final successful startup
  and job recovery at 22:16:58; later ROCm install/restart ended CPU fallback.
- **Hypothesis:** none needed; configuration/startup sequence explains all events.
- **Confidence:** high. **Current relevance:** none observed since.
- **Safest next step:** none; preserve config hash/path and existing unit.

### B. Oct 20–24 low-memory OOM kills — **confirmed systemd classification; cause unresolved**

- **Confirmed:** 29 unique `Failed with result 'oom-kill'` events; per-service
  peaks 1.6–2.1 GiB (one 62.1M uncertain event); recurrence in 3-attempt job
  retry loops; kernel logs unavailable for this boot period.
- **Supporting:** systemd explicitly reports OOM-killer kill; retries correlate
  with queue `worker_interrupted` records.
- **Contradictory/missing:** worker's own peak was modest; no kernel OOM detail
  (host memory, victim choice, cgroup/global context) retained. Cannot exclude
  external host memory pressure or early boot/state churn.
- **Confidence:** high that these were OOM kills; low on trigger/root cause.
  **Current relevance:** low (no OOM since Nov 19; current worker peak ~2.3 GiB).
- **Safest next step:** no production change; if OOM recurs, retain kernel OOM
  records and host memory context before any service/config adjustment.

### C. Oct 31 / Nov 5 / Nov 19 high-memory OOM kills — **confirmed kernel OOM; long-audio correlation likely, mechanism unproven**

- **Confirmed:** 8 kernel-matched `Out of memory` kills of `lt` with 24.6–27.3
  GiB anon-rss, ~61–63 GiB total-vm, `oom_score_adj:200`, systemd 24.7–26.8 GiB
  peak + 4.7–6.6 GiB swap. Every cluster retried one job 3 times: jobs of
  ~9.4–9.9h audio (`70c91746`, `8116b2f4`, `c7f04e45`) then failed max attempts.
  `strata` began Oct 30 19:51:44, immediately before this series.
- **Supporting:** high worker anonymous memory is real (not merely victim score);
  long-duration jobs correlate across all three clusters; same job repeated
  attempts reproduced the memory pattern.
- **Contradictory/missing:** no per-job RSS/memory profile or allocation stack;
  exact allocator/component causing 25 GiB host anon growth is unknown (candidate
  areas include long-audio decoding/feature extraction/model handling in
  faster-whisper/PyAV/CTranslate2, not GPU VRAM alone); `strata` host/GPU pressure
  may worsen OOM selection, but cannot solely explain a 25 GiB `lt` RSS.
- **Confidence:** high on facts; moderate on long-audio trigger; low on exact
  code/allocator mechanism. **Current relevance:** medium (last Nov 19; current
  worker healthy, but long-duration audio may still trigger).
- **Safest next step:** keep concurrency at one worker and avoid bundling other
  changes; after approval, measure per-job worker memory across input durations
  in an isolated disposable queue, then consider one guardrail (e.g., long-media
  admission/size limit) only after confirmation.

### D. ROCm/HIP `core-dump` incidents — **confirmed proximate native fault; underlying trigger open**

- **Confirmed:** 36 unique SIGABRT core-dumps in CTranslate2 ROCm/HIP Thrust
  `__fill` kernel with `Memory Fault Error`; 36 matched kernel page-fault
  clusters with `Process lt pid`; 23 `CUDA failed with error an illegal memory
  access` + 13 `device free failed: hipErrorIllegalAddress`; systemd `code=dumped`;
  zero GPU reset/timeout lines; no retained cores. Occurred Oct 28–Dec 14 across
  v0.7/0.9 era before and after `strata`, under single-worker operation, and
  persisted to the eve of v0.10.0 cutover.
- **Supporting:** stack/error explicitly inside ROCm/CTranslate2 Thrust kernel;
  the 36 clusters share the same observed signature and are tightly PID/time
  matched (repeat observation, not controlled reproduction); current libraries
  include pipx ROCm `7.13.0a20260515` plus mapped system `/opt/rocm-7.2.0`
  `librocm-core`; idle unload frees model by refcount, and 32/36 process blocks
  contain at least one recorded unload line before the crash; `strata` shares
  GPU resources from Oct 30 onward (VRAM allocation measured; per-process GPU
  utilization not measured).
- **Contradictory/missing:** first crashes predate `strata`; 4 crashing process
  lifetimes contain no recorded idle-unload line (not proof no unload occurred),
  and recorded yt-dlp starts occurred throughout the blocks; no coredump/backtrace
  beyond journal dump; no failure reproduction permitted; recent v0.10.0 run
  has been clean for ~11h, consistent with intermittent rather than deterministic
  behavior. These observations do not establish or exclude an idle-unload
  association and do not identify a single cause for all events.
- **Confidence:** high in proximate fault/component attribution; medium that ROCm
  SDK/CTranslate2/gfx1151 interaction is root cause; low on specific trigger.
  **Current relevance:** high (last event Dec 14 22:24:34, ~40h before baseline capture;
  code path unchanged in v0.10.0).
- **Safest next step:** with coordinator approval, make one non-invasive
  diagnostic change first: retain/collect a coredump on next incidental fault
  (or equivalent read-only provenance check of mix of pipx ROCm 7.13 SDK and
  `/opt/rocm-7.2.0` mapping). Do not simultaneously change ROCm libraries,
  CTranslate2 version, idle-unload behavior, `strata`, or concurrency.

### E. Cross-cutting worker recovery/restart behavior

- **Confirmed:** systemd `Restart=on-failure` with 10s restart restores service;
  queue recovery moved 35/36 core-dump jobs to retry (one max-attempt failure);
  no lost or duplicate execution seen; worker holds shared legacy lock + exclusive
  slot and releases claims/locks in `finally`; Python exception handler does not
  catch SIGABRT/SIGKILL/OOM. No custom worker SIGTERM/SIGINT handler found.
- **Confidence:** high. **Current relevance:** operational mitigation only; it
  does not prevent GPU faults or OOM, and should not be treated as a root-cause
  fix.

## 7. Risks and proposed next steps

1. **Immediate (already true):** keep production worker/service/config/ROCm
   libraries/strata unchanged; maintain current single-worker operation; avoid
   synthetic or competing GPU workloads. Preserve all raw evidence outside Git.
2. **Preserve diagnostic capability for the next ROCm fault (single variable):**
   after approval, enable coredump retention for the worker service (or otherwise
   capture one native core on incident) without changing runtime libraries or
   model behavior. Current evidence lacks any retained core file, limiting deeper
   stack analysis.
3. **Read-only provenance review:** verify why the worker maps both pipx ROCm
   7.13 SDK libraries and `/opt/rocm-7.2.0/lib/librocm-core.so.1.0.70200`; check
   CTranslate2 ROCm wheel/ROCm SDK compatibility and gfx1151 release notes
   without modifying Aether runtime. Treat any library change as a separate
   controlled experiment with rollback artifacts.
4. **Long-audio memory characterization (isolated, approved later):** measure
   worker RSS/VmHWM across audio durations in a disposable queue, one variable at
   a time; if long-duration input is confirmed as the memory amplifier, add one
   admission/guardrail change rather than bundling with GPU fixes.
5. **Concurrency recommendation:** maintain **effective active concurrency = 1**
   on Aether (current 1/2 active slot is appropriate). Do not add a second worker
   while `strata` holds ~67 GB VRAM and `rocm-smi` reports device-wide GPU use
   100% (per-process GPU utilization not measured) and ROCm/HIP faults plus
   long-audio OOM risk remain. No incident is attributable to multi-worker
   concurrency (all observed crashes occurred with a single active worker), but
   allowing a second worker multiplies worst-case host anon memory and GPU
   contention. If the coordinator wants a hard configuration guardrail, change
   `max_workers` from 2 to 1 alone in a separately approved change; do not
   combine it with ROCm, CTranslate2, model-lifecycle, or `strata` changes.

## 8. Bottom line for coordinator review

The evidence supports four distinct historical incidents, not one ROCm
instability label. The configuration failure is resolved; early OOM kills lack
kernel evidence; high-memory OOM kills are confirmed and correlated with
long-duration jobs; ROCm core-dumps show a recurring observed CTranslate2/HIP
Thrust illegal-address signature through Dec 14 (repeat observation, not a
controlled reproduction) that v0.10.0 did not behaviorally change. At the last
persisted observation (`2026-12-16T15:27:04Z`) production was healthy and
config/preserved artifacts were unchanged; no observation after that time is
claimed. Recommend review before any remediation, with concurrency kept at one
active worker and diagnostic changes staged one at a time.
