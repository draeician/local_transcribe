# Task 048 — Aether ROCm worker stability investigation

| Field | Value |
|-------|-------|
| **Task ID** | `ROCM-STABILITY-048` (Task 048) |
| **Status** | `done` — coordinator approved documentation-only final closure, normal merge, and cleanup; no production changes |
| **Branch** | `investigate/rocm-worker-stability` (merged into `main` and cleaned up) |
| **Base / Expected main** | `f431c04d2df5ff9ec9db661c6662ad1c1137ce97` |
| **Approved feature HEAD** | `0225d192947fec48255724d99b46d05ea7f07d5c` |
| **Approved commits ahead of main** | `763bd94adc5421a3c55a13add10195bb446d564b` (initial investigation report) and `0225d192947fec48255724d99b46d05ea7f07d5c` (coordinator review corrections) |
| **Type** | `chore` (read-only stability investigation / sanitized report only) |
| **Owner** | Minion OpenCode — ArliAI DeepSeek |
| **Target host** | Aether (read-only; SSH BatchMode only) |
| **Coordinator host** | `minion-26` |
| **Claimed** | 2026-12-16T14:10:00Z |
| **Completed** | 2026-12-16T15:27Z |
| **Review corrections** | 2026-12-16T16:33Z — documentation/evidence-quality corrections; Task 048 remains `review/` |
| **Authorization** | Drae authorized a read-only investigation of historical Aether local_transcribe worker instability. |
| **Artifact staging root** | `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0` |

## Scope

Investigate historical Aether `local_transcribe` worker instability from
2026-10-19 through the present, correlating retained journal, kernel, GPU,
coredump, job, package, and configuration evidence. Establish the current
production baseline, deduplicate incidents where evidence permits, inspect
current and historical application source for relevant lifecycle/backend/
shutdown/recovery behavior, assess plausible causes with evidence and
confidence, and produce a sanitized investigation report with recommended
next diagnostic/remediation steps and a worker concurrency recommendation.

Evidence treating Aether logs as historical includes the previously identified
December 7, 11, and 14 incidents; production worker remains running throughout
the investigation. Raw logs and sensitive host evidence stay outside Git under
the artifact staging root; only sanitized summaries are committed.

## Production safety constraints

- Read-only production investigation only: do not stop, restart, reconfigure,
  or replace the production worker/service or any other service.
- Do not run competing GPU inference, stress tests, synthetic workloads, or
  intentional fault reproduction; do not run GPU transcription.
- Do not change packages, ROCm libraries, kernel, firmware, NFS mounts,
  environment variables, service definitions, queue records, or worker
  concurrency.
- Do not interfere with other Aether GPU workloads.
- Verify the production worker remains healthy throughout the investigation.
- Account for the documented NFS timestamp discrepancy; do not modify clocks.
- No implementation, remediation, merge, release, or branch cleanup. Preserve
  all deployment, rollback, incident, and acceptance evidence.

## Investigation record

### Baseline and final health

Baseline/supplemental captures were read-only on Aether `2026-12-16T14:15:18Z`–
`14:32:08Z`; an interim interactive read-only observation occurred
`15:06:33Z`–`15:06:47Z` (not saved as standalone evidence); the persisted final
snapshot `analysis/final-health-snapshot.txt` was captured
`2026-12-16T15:27:04Z`.

- Host: Ubuntu 25.10, kernel `6.17.0-41-generic`, GMKtec `NucBox_EVO-X2`,
  BIOS `EVO-X2 1.05`, AMD Ryzen AI MAX+ 395 / Radeon 8060S `gfx1151`,
  VRAM `103,079,215,104` B, cmdline `amd_iommu=off
  ttm.pages_limit=33554432 ttm.page_pool_size=33554432
  amdgpu.gttsize=81920`.
- Runtime: `local-transcribe 0.10.0`, Python `3.13.7`, `faster-whisper 1.2.1`,
  `ctranslate2 4.8.3`, `rocm-sdk-core 7.13.0a20260515`; loaded ROCm libraries
  from pipx `_rocm_sdk_core/lib` and `_rocm_sdk_libraries_gfx1151/lib`, plus
  mapped `/opt/rocm-7.2.0/lib/librocm-core.so.1.0.70200`; no
  `LD_LIBRARY_PATH`; backend `amd-rocm` (CTranslate2 internal device `cuda`).
- Service: `local-transcribe-worker.service` active/running/enabled PID `18380`
  started `2026-12-16T04:06:01Z`, `NRestarts=0`, `Result=success`,
  `Restart=on-failure`, `RestartUSec=10s`, no drop-ins,
  `MemoryMax/High/SwapMax=infinity`, `CPUQuota=infinity`, `TasksMax=37209`,
  ExecStart `/home/draeician/.local/bin/lt worker run --standby` (bare `lt`
  absent from non-interactive PATH).
- Worker baseline: RSS `894460 kB`, VmHWM `2356392 kB`, cgroup memory
  `492396544` B, swap 0; local flock, shared POSIX READ `worker/worker.lock`,
  exclusive WRITE `slot-0.lock`; `/dev/kfd` + `/dev/dri/renderD128` open;
  339 ROCm/HIP maps.
- Config/flags: sha256
  `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`,
  `max_workers: 2`, `expected_nfs_version: 3`, queue path/UUID unchanged; NFSv3
  hard/TCP `local_lock=none`; NFS server clock ~6h07m behind client; clocks not
  modified.
- Other GPU consumer: `strata` PID `104831`, started Oct 30 19:51:44, KFD
  per-process VRAM allocation ~66.95 GB (`66,947,043,328` B); also opens
  `/dev/kfd` and render node. `rocm-smi` reported device-wide GPU use 100%;
  KFD CU occupancy is `UNKNOWN`, so per-process GPU utilization attributable to
  `strata` was not measured. Worker KFD VRAM ~255.7 MB (`255,729,664` B); no
  interference performed.
- Queue baseline: pending 0, processing 0, retry 0, completed 9678, failed 260,
  cancelled 1816; cap 2, active 1/2, slot 0 `aether-18380`; 32,650-file manifest
  sha `c506115e...`, state sha `20913077...`, compatibility `batch_status.json`
  `c67329e0...`.
- Interim `15:06:33Z`–`15:06:47Z` observation: active/running PID 18380,
  `NRestarts=0`, `Result=success`, `MemoryCurrent=653,737,984` B,
  `MemoryPeak=2,298,322,944` B, swap 0; queue first read pending 76, processing
  1, retry 0, completed 9684, failed 260, cancelled 1816 (second read pending 85
  with others unchanged), active job `4bd5ecf7-...`, 1/2 active workers; one
  normal idle unload `14:55:31Z`; no new systemd failure/ROCm fault/kernel GPU
  error/OOM match in 14:15–15:06; preserved failed record (sha `e30a56f8...`),
  reservation (`a703b4cf...`), config, and compatibility export unchanged.
- Persisted final snapshot `15:27:04Z`: active/running PID 18380,
  `NRestarts=0`, `Result=success`, `MemoryCurrent=675,065,856` B,
  `MemoryPeak=2,298,322,944` B, swap 0; queue pending 351, processing 1,
  retry 1, completed 9691, failed 262, cancelled 1816; cap 2, active 1/2,
  slot 0 PID 18380 job `87eebbe0-a3dd-49cc-8ac2-a23ca1aae25e`; state hash
  `0cbf7854...`; preserved failed record `e30a56f8...`, reservation
  `a703b4cf...`, config `e4d37bcd...`, compatibility `c67329e0...` unchanged.
  Its filtered since-14:15 user/kernel journal queries emitted no systemd worker
  failure, ROCm fault, kernel OOM, GPU reset, or page-fault lines. The two
  additional failed records and one retry count are queue-level changes; exact
  cause was not captured. No production observation is claimed after
  `15:27:04Z`.

### Evidence, coverage, deduplication, and reproducibility

Raw evidence remains outside Git under
`/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z/`
(baseline, logs, coredump inventory, `analysis/crash-recovery-mapping.tsv`,
`analysis/final-health-snapshot.txt`, plus the added methodology/script/output
and `evidence-sha256-manifest.txt`). Only sanitized report/docs are committed.

- Worker systemd journal: captured `2026-12-16T14:24:44Z`; 19,708 lines;
  content `2026-10-19T22:04:01Z`–`2026-12-16T12:53:10Z`; 159 starts, 147 unique
  failure timestamps, 146 scheduled restarts; sha `85c43fb3...`.
- Kernel journal: captured `2026-12-16T14:24:44Z`; 5,897 lines; content
  `2026-10-25T15:27:57Z`–`2026-12-16T04:27:49Z`; sha `ed59953e...`.
- Worker application log: captured `2026-12-16T14:24:44Z`; 7,754 lines; content
  ends `2026-12-16T12:53:10Z`; 156 starts, 257 idle unloads
  (`2026-10-24 21:28:01`–`2026-12-16 12:53:10`), 343 job-failed lines (mixed
  categories), 33 CPU-fallback messages all Oct 19 22:17–23:31, 7
  duplicate-recovery warnings; sha `0e85d5cf...`.
- Coredump stores: inventory captured `2026-12-16T14:24:43Z`; `coredumpctl`
  absent; `/var/crash`, `/var/lib/systemd/coredump`, `/var/lib/apport/coredump`
  empty/readable; apport enabled; `kernel.core_pattern` points to apport; no
  retained cores.
- Post-12:53 coverage: raw worker journal/log content ends
  `2026-12-16T12:53:10Z` and kernel content ends `2026-12-16T04:27:49Z`; there
  is no continuous post-cutoff raw stream. Supplemental evidence is limited to
  `queue/before-snapshot.txt` (`14:15:18Z`),
  `baseline/tool-availability-and-service.txt` (`14:15:18Z`),
  `baseline/host-os-gpu-identity.txt` (`14:16:30Z`),
  `baseline/packages-runtime-process.txt` (`14:16:30Z`),
  `baseline/memory-gpu-consumers-queue.txt` (`14:16:30Z`),
  `baseline/rocm-libraries-and-wrapper.txt` (`14:18:02Z`),
  `logs/retention-and-sizes.txt` (`14:23:34Z`),
  `coredump/coredump-and-apport-inventory.txt` (`14:24:43Z`),
  `baseline/other-gpu-consumer-and-system.txt` (`14:32:08Z`), the unsaved
  interactive `15:06:33Z`–`15:06:47Z` check, and
  `analysis/final-health-snapshot.txt` (`15:27:04Z`). These support
  point-in-time statements at those times only, not complete event coverage
  between 12:53:10Z and 15:27:04Z; no observation after 15:27:04Z is claimed.
- Dedup: unique systemd failure timestamp + failing PID/context = one incident;
  repeated native dump/page-fault lines are not counted as separate crashes.
  Crash-to-recovery destinations were re-derived directly from the next worker
  startup recovery line (35 retry, 1 failed for 36 core-dumps), matching
  `analysis/crash-recovery-mapping.tsv` row-for-row.
- Exact reproducible methodology/commands are retained outside Git at
  `analysis/methodology.md` with executable
  `analysis/reproduce_incident_analysis.py` and output
  `analysis/reconciliation-results.txt`. Reproduce from any directory with:

  ```bash
  python3 /home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z/analysis/reproduce_incident_analysis.py
  ```

  The script reads raw worker/systemd and kernel journals, extracts unique
  `Failed with result '...'` records, builds systemd start-to-failure process
  blocks, checks signatures/page-fault/OOM sets and timing/unload log presence,
  and correlates each core-dump failure with earliest next worker start and
  earliest `Recovered processing job <uuid> -> <dest>/` line within 120s; it
  asserts 147 failure timestamps (74 exit-code, 37 oom-kill, 36 core-dump), 36
  unique core-dump jobs, recovery destinations 35 retry/1 failed, and
  crash-recovery mapping row equality. The original intermediate
  `analysis/incident-events.tsv` and `analysis/incident-dedup.tsv` remain
  preserved outside Git; the raw-log script and
  `analysis/crash-recovery-mapping.tsv` are authoritative.
- Full SHA-256 evidence manifest: `evidence-sha256-manifest.txt` outside Git
  (19 entries, including methodology/script/reconciliation files, excluding
  manifest itself), generated from the evidence root with
  `find . -type f ! -name 'evidence-sha256-manifest.txt' -print0 | sort -z | xargs -0 sha256sum > evidence-sha256-manifest.txt`.
  Manifest sha256 and verification results are recorded in the checks below.

### Findings

**147 unique failures = 74 config exit-code + 37 OOM-kill (29 early + 8
high-memory kernel-confirmed) + 36 ROCm core-dump.**

1. **Oct 19 config exit-code burst (74, 22:04:01–22:16:47):** all raised
   `QueuePathError: No queue directory configured` at `cli_worker.py:78` /
   `queue_paths.py:157`; ~10s restart loop; final process PID 1013842 started
   `22:16:58`, recovered job `9e27f869...` -> retry. CPU fallback warnings
   continued to `23:31`; ROCm-enabled restart at `23:32:12` PID 1043071 ended
   them. Confirmed configuration/startup failure, not ROCm crash; resolved.
2. **Early OOM kills (29, Oct 20 22:43:44–Oct 24 16:56:29):** date counts
   Oct20=6, Oct21=12, Oct22=3, Oct23=3, Oct24=5; systemd peaks mostly
   1.6–2.1G; one Oct24 16:56:29 event has no PID/worker log and only 62.1M peak
   (retained uncertainty). Most form 3-attempt job retry loops. Kernel context
   unavailable for Oct 19–24; cause unresolved; not shown to be ROCm.
3. **High-memory kernel-confirmed OOM kills (8, Oct31 3, Nov5 2, Nov19 3):**
   every event matches kernel `Out of memory: Killed process ... (lt)` with
   worker anon-rss 24.6–27.3 GiB, total-vm ~61–63 GiB, `oom_score_adj:200`;
   systemd peaks 24.7–26.8G plus swap 4.7–6.6G. Each cluster is one long-audio
   job (~9.4–9.9h) retried three times then failing max attempts: `70c91746`
   (Oct31), `8116b2f4` (Nov5, plus Nov5 04:51 core-dump on 3rd attempt),
   `c7f04e45` (Nov19). `strata` began Oct30 19:51:44; global OOM invokers
   included strata/tailscaled/lt. Confirmed worker host-memory OOM during long
   jobs; exact component/allocator unproven; long-audio correlation moderate,
   facts high confidence.
4. **ROCm/HIP core-dumps (36, Oct 28 03:18:26–Dec 14 22:24:34):** the 36
   incidents share an observed signature (not a controlled reproduction): ROCm
   `rocdevice.cpp:3576 Memory Fault Error` in CTranslate2 Thrust
   `hip_rocprim::__parallel_for` / `__fill` kernel, then `terminate` with
   `CUDA failed with error an illegal memory access` (23) or `device free
   failed: hipErrorIllegalAddress` (13), SIGABRT `code=dumped`; 36 matched
   kernel amdgpu page-fault clusters (10 records each = 360 page-fault lines,
   matching `Process lt` PIDs), zero GPU reset/timeout lines. Date counts
   include **Dec 7=6, Dec 11=1, Dec 14=3** (also Nov6=3, Dec2=3). Recovery:
   35 retry, 1 failed (`8116b2f4` Nov5 04:51, 3/3; this job also had Nov5 OOMs).
   Each crash followed the last recorded yt-dlp CLI line in its process block by
   about 12s–42min; every block has recorded yt-dlp starts; 32/36 blocks contain
   at least one recorded `Unloading idle model` line and 4 contain none. Absence
   of a recorded unload line is not proof no unload occurred; no control group or
   statistical test was performed, so presence/absence does not establish an
   association or causal exclusion. Crashes pre-date `strata` (Oct28/30) and
   persisted through Dec14 under v0.7/0.9 era; no retained core files.

### Source review and historical comparison

- Current v0.10.0: import-time best-effort ROCm preload via `RTLD_GLOBAL`;
  `gpu_backend()` detects `amd-rocm`; `resolve_device_and_compute()` sets
  `CT2_USE_CUDA=0` on CPU fallback and fails closed for explicit `rocm`;
  `ModelCache.maybe_unload_idle()` only drops `_entry`/refcount, no explicit
  gc/accelerator free; idle maintenance called only on no-claimable-job path;
  `job_runner` marks model used in `finally`; `WhisperModel` constructed by
  `default_model_loader`; worker catches only Python `Exception`, so
  SIGABRT/SIGKILL/OOM rely on systemd restart; no custom worker SIGTERM/SIGINT
  handler (legacy pipeline only); `finally` releases claims/slots/locks; NLM
  claim locks + `recover_processing`/`promote_retries` recover interrupted jobs.
- History: idle unload `fe71870`/`16cf38c` (Oct 7) predated ROCm enablement;
  ROCm backend/preload `601b7f8` merged Oct 19 ~23:06/23:36 (first ROCm worker
  on Aether ~23:32; first idle unload Oct 24; first core-dump Oct 28).
  v0.9.0 multi-worker/recovery `ceb869c`/`42d12b2` Nov 14 introduced concurrency
  and slots/leases; core-dumps existed before and after; Aether 0.9.0 recorded
  by Task 047 preflight, service restart Nov 14 20:41:51/config mtime.
  v0.10.0 `910937e` Dec 14 diff from v0.9.0 only version/reporting/status/slot
  inspection/transcript filename helper; no worker loop/model cache/transcriber/
  job_runner/hardware behavioral changes. Dec 14 core-dumps predate Dec 16
  v0.10.0 cutover; no source-based reason v0.10.0 alone fixes ROCm fault.
- Root-cause confidence: high in the four class classifications and proximate
  ROCm/HIP component attribution; moderate in long-audio OOM correlation; low in
  exact allocator trigger and missing early-OOM cause. Safer next diagnostic
  steps (after approval, one variable at a time): preserve a core on next
  incidental ROCm fault; read-only provenance check of pipx ROCm 7.13 vs mapped
  `/opt/rocm-7.2.0` libraries; isolated long-audio RSS characterization later.
  Do not bundle library, model-lifecycle, strata, and concurrency changes.

### Concurrency recommendation

Keep effective Aether worker concurrency at **one active worker** (slot 0).
Do not start a second worker while `strata` holds ~67 GB VRAM and `rocm-smi`
reports device-wide GPU use 100% (per-process GPU utilization not measured) and
ROCm/HIP faults plus long-audio OOM risk remain. All observed crashes occurred
with a single active worker, so concurrency is not shown to be a past cause, but
two workers would multiply host-memory and GPU-contention worst cases. If a hard
config guardrail is desired, lower `max_workers` from 2 to 1 as a separate
approved single-variable change; do not combine with ROCm, CTranslate2,
idle-unload, or `strata` changes.

### Deliverables and checks

- Sanitized report: `docs/QUEUE_ROCM_WORKER_STABILITY_048.md`.
- Updated `HANDOFF.md`; Decision Journal §38 preserved and append-only §39
  correction added in `docs/QUEUE_DESIGN_DECISIONS.md`.
- Outside Git: `analysis/methodology.md`,
  `analysis/reproduce_incident_analysis.py`,
  `analysis/reconciliation-results.txt`, and full 19-entry
  `evidence-sha256-manifest.txt` (manifest sha256 `ad1949c4...`) under the Task
  048 evidence root; raw/sensitive host evidence not committed.
- Only authorized docs/task files staged; `.local-transcribe-wip` ignored and
  never staged.
- No source, tests, dependency, version, ROCm, NFS, queue, service/config, or
  production changes.

**Verification (coordinator review corrections, 2026-12-16).** Commands and
results:

1. Reproducible extraction/dedup/recovery:
   `python3 /home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z/analysis/reproduce_incident_analysis.py`
   -> `RECONCILIATION_OK`; 147 unique failures (`exit-code=74`, `oom-kill=37`,
   `core-dump=36`), 36 unique core-dump jobs, recovery destinations `retry=35`/
   `failed=1` matching `crash-recovery-mapping.tsv` row-for-row, 360 page-fault
   lines/36 PID clusters, 8 kernel OOM matches, 32/4 core blocks with/without
   recorded idle-unload lines, worker log 7,754 lines/257 idle unloads/33
   CPU-fallback messages, raw bounds verified.
2. Manifest:
   `(cd /home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z && sha256sum -c evidence-sha256-manifest.txt)`
   -> 19/19 OK;
   `sha256sum /home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z/evidence-sha256-manifest.txt`
   -> `ad1949c47fddf11532bbba767d6bd33e17815324cfd46677bf5e2555c227dbce`.
3. Documentation consistency check across report, task, `HANDOFF.md`, and
   Decision Journal §38/§39 (counts/destinations, 15:06 vs 15:27 reconciliation,
   post-12:53 coverage, idle-unload/GPU-use/signature qualifications,
   methodology/manifest references): passed.
4. `git diff --check` and `git diff --cached --check`: clean.
5. Staged diff `git diff --cached --name-only`: exactly 4 authorized docs/task
   files (`docs/QUEUE_ROCM_WORKER_STABILITY_048.md`,
   `.crules/tasks/review/048-rocm-worker-stability.md`, `HANDOFF.md`,
   `docs/QUEUE_DESIGN_DECISIONS.md`); no source/tests/dependency/version files.
6. Repository documentation/secret/filename scan on staged added lines: 0 real
   secret-pattern hits, 0 forbidden filenames; no raw logs/credentials staged.
7. `.local-transcribe-wip` present locally/ignored with UTC start
   `2026-12-16T16:07:19Z`, never staged; raw evidence remains outside Git.

Limitations retained: raw worker stream ends `2026-12-16T12:53:10Z` (kernel
`04:27:49Z`), so post-cutoff evidence is supplemental point-in-time only; kernel
retention starts `2026-10-25T15:27:57Z`; no retained cores/`coredumpctl`; NFS
clock offset ~6h07m; no per-process GPU utilization or per-job memory profiling;
no controlled reproduction or statistical test.

**Task state / STOP (pre-closure, superseded by approved final closure below).**
At review completion Task 048 was in `.crules/tasks/review/` with internal status
`review`; coordinator-review corrections were committed as
`docs: address ROCm stability investigation review findings` and pushed on
`investigate/rocm-worker-stability`. No implementation, remediation, merge,
release, or branch cleanup was performed during the investigation.

### Approved final closure (`ROCM-STABILITY-048`, 2026-12-16)

**Coordinator approval: APPROVED — Task 048 documentation-only closure, normal
merge, and cleanup.** Coordinator independently reviewed the pushed correction
commit, Task 048, investigation report, `HANDOFF.md`, and Decision Journal.
Approved feature branch/head: `investigate/rocm-worker-stability` at
`0225d192947fec48255724d99b46d05ea7f07d5c`; expected `main`
`f431c04d2df5ff9ec9db661c6662ad1c1137ce97`.

- **Preflight verified:** fetched `origin`; branch HEAD/origin branch exactly
  `0225d192947fec48255724d99b46d05ea7f07d5c`; `main`/origin main exactly
  `f431c04d2df5ff9ec9db661c6662ad1c1137ce97`; working tree/index clean except
  ignored local-only `.local-transcribe-wip`; exactly two approved commits
  ahead of `main` (`763bd94adc5421a3c55a13add10195bb446d564b`,
  `0225d192947fec48255724d99b46d05ea7f07d5c`); read `AGENTS.md`,
  `project_spec.md`, `HANDOFF.md`, and this task.
- **Closure scope:** documentation/task state only. Task moved from
  `.crules/tasks/review/048-rocm-worker-stability.md` to
  `.crules/tasks/done/048-rocm-worker-stability.md`; internal status changed to
  `done`; coordinator approval and closure recorded; Decision Journal closure
  entry appended preserving §38/§39; `HANDOFF.md` updated with approval,
  completion state, verification, and final cleanup requirements; closure
  commit created with a focused Conventional Commit and pushed to the existing
  approved feature branch; normal non-squash `--no-ff` merge performed into
  `main` preserving original investigation/correction commits; `main` pushed;
  remote ancestry verified; merged remote and local feature branches and
  task-specific ignored local WIP marker removed after verified remote-main
  state; final tree clean and task present in `done/`, absent from `review/`.
- **Commit references:** original investigation commit
  `763bd94adc5421a3c55a13add10195bb446d564b`; review-correction commit
  `0225d192947fec48255724d99b46d05ea7f07d5c`; closure commit created on the
  approved branch and merged into `main` with both original commits retained in
  ancestry (exact closure/merge SHAs reported in the closure completion record).
- **No production or remediation changes:** no application code, tests,
  dependencies, versions, worker concurrency, ROCm/libraries, NFS, queue data,
  services, coredump capture, package rebuild, release tags, publication,
  Task 049, or ROCm remediation changes. All host-local investigation,
  production deployment, and rollback evidence preserved outside Git.
- **Retained investigation limitations:** raw worker journal/application log
  content ends `2026-12-16T12:53:10Z` and kernel content ends
  `2026-12-16T04:27:49Z` (post-cutoff evidence is supplemental point-in-time
  only); kernel retention starts `2026-10-25T15:27:57Z`; no retained cores /
  `coredumpctl` absent; NFS server clock offset ~6h07m; no per-process GPU
  utilization or per-job memory profiling; 36 native crashes share an observed
  signature, not a controlled reproduction; no statistical association or
  causal exclusion established for idle unload. Findings and recommendations in
  the report/§38–§40 are preserved unchanged for future approved remediation
  planning.

**Task 048 CLOSED. STOP after verified closure; do not begin Task 049 or ROCm
remediation.**
