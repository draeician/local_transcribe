# Task 048 — Aether ROCm worker stability investigation

| Field | Value |
|-------|-------|
| **Task ID** | `ROCM-STABILITY-048` (Task 048) |
| **Status** | `review` — read-only investigation complete; STOP for coordinator review |
| **Branch** | `investigate/rocm-worker-stability` |
| **Base / Expected main** | `f431c04d2df5ff9ec9db661c6662ad1c1137ce97` |
| **Type** | `chore` (read-only stability investigation / sanitized report only) |
| **Owner** | Minion OpenCode — ArliAI DeepSeek |
| **Target host** | Aether (read-only; SSH BatchMode only) |
| **Coordinator host** | `minion-26` |
| **Claimed** | 2026-12-16T14:10:00Z |
| **Completed** | 2026-12-16T15:27Z |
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

Baseline captured read-only on Aether `2026-12-16T14:15Z–14:18Z`; final
snapshot `2026-12-16T15:27Z` confirmed worker healthy and unchanged.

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
  339 ROCm/HIP maps. Final: `MemoryCurrent=653,737,984` B,
  `MemoryPeak=2,298,322,944` B, swap 0, state heartbeat current, active 1/2.
- Config/flags: sha256
  `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`,
  `max_workers: 2`, `expected_nfs_version: 3`, queue path/UUID unchanged; NFSv3
  hard/TCP `local_lock=none`; NFS server clock ~6h07m behind client; clocks not
  modified. Preserved failed record (`3ae4d3b8-...json`, sha
  `e30a56f8...`) and reservation (sha `a703b4cf...`) unchanged; compatibility
  `batch_status.json` unchanged `c67329e0...`.
- Other GPU consumer: `strata` PID `104831`, started Oct 30 19:51:44,
  ~66.95 GB VRAM, GPU use 100%; also opens `/dev/kfd` and render node.
  Worker uses ~255.7 MB VRAM; no interference performed.
- Queue baseline: pending 0, processing 0, retry 0, completed 9678, failed 260,
  cancelled 1816; cap 2, active 1/2, slot 0 `aether-18380`; 32,650-file manifest
  sha `c506115e...`, state sha `20913077...`. During read-only observation
  normal production activity occurred (producer enqueues plus worker
  completions): final pending 76–85, processing 1, completed 9684 (+6), failed
  260/cancelled 1816 unchanged, active job processed normally, one normal idle
  unload at `14:55:31Z`, no new failures or kernel GPU errors. This was normal
  queue activity, not investigation mutation.

### Evidence and deduplication

Raw evidence remains outside Git under
`.../evidence/task048-rocm-stability-20261216T1410Z/` (baseline, logs,
coredump inventory, `analysis/incident-events.tsv`,
`analysis/incident-dedup.tsv`, `analysis/crash-recovery-mapping.tsv`,
`analysis/final-health-snapshot.txt`). Only sanitized report/docs are committed.

- Worker systemd journal: 19,708 lines, `2026-10-19T22:04:01Z`–`2026-12-16T12:53:10Z`,
  159 starts, 147 unique failure timestamps, 146 scheduled restarts; sha
  `85c43fb3...`.
- Kernel journal: 5,897 lines, earliest retained `2026-10-25T15:27:57Z`;
  sha `ed59953e...`.
- Worker application log: 7,754 lines, 156 starts, 257 idle unloads
  (`2026-10-24 21:28:01`–`2026-12-16 12:53:10`), 343 job-failed lines (mixed
  categories), 33 CPU-fallback messages all Oct 19 22:17–23:31, 7
  duplicate-recovery warnings; sha `0e85d5cf...`.
- Coredump stores: `coredumpctl` absent; `/var/crash`,
  `/var/lib/systemd/coredump`, `/var/lib/apport/coredump` empty/readable;
  apport enabled; `kernel.core_pattern` points to apport; no retained cores.
- Dedup: unique systemd failure timestamp + failing PID/context = one incident;
  repeated native dump/page-fault lines are not counted as separate crashes.
  Crash-to-recovery destinations re-derived from next worker startup recovery
  lines (35 retry, 1 failed for 36 core-dumps).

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
4. **ROCm/HIP core-dumps (36, Oct 28 03:18:26–Dec 14 22:24:34):** every event
   has ROCm `rocdevice.cpp:3576 Memory Fault Error` in CTranslate2 Thrust
   `hip_rocprim::__parallel_for` / `__fill` kernel, then `terminate` with
   `CUDA failed with error an illegal memory access` (23) or `device free
   failed: hipErrorIllegalAddress` (13), SIGABRT `code=dumped`; 36 matched
   kernel amdgpu page-fault clusters (10 records each = 360 page-fault lines,
   matching `Process lt` PIDs), zero GPU reset/timeout lines. Date counts
   include **Dec 7=6, Dec 11=1, Dec 14=3** (also Nov6=3, Dec2=3). Recovery:
   35 retry, 1 failed (`8116b2f4` Nov5 04:51, 3/3; this job also had Nov5 OOMs).
   All crashes occurred 0.2–11.1 min after a yt-dlp CLI start line; all 36 blocks
   had >=1 yt-dlp job after last idle unload; 32/36 blocks logged an idle unload
   (4 did not); runs after last unload 1–hundreds. Idle unload neither necessary
   nor sufficient. Crashes pre-date `strata` (Oct28/30) and persisted through
   Dec14 under v0.7/0.9 era; no retained core files.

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
Do not start a second worker while `strata` holds ~67 GB VRAM/100% GPU and
ROCm/HIP faults plus long-audio OOM risk remain. All observed crashes occurred
with a single active worker, so concurrency is not shown to be a past cause, but
two workers would multiply host-memory and GPU-contention worst cases. If a hard
config guardrail is desired, lower `max_workers` from 2 to 1 as a separate
approved single-variable change; do not combine with ROCm, CTranslate2,
idle-unload, or `strata` changes.

### Deliverables and checks

- Sanitized report: `docs/QUEUE_ROCM_WORKER_STABILITY_048.md`.
- Updated `HANDOFF.md` and Decision Journal §38 in
  `docs/QUEUE_DESIGN_DECISIONS.md`.
- Only docs/task files staged; `.local-transcribe-wip` ignored and never staged;
  raw host evidence remains outside Git.
- Documentation/diff/secret checks: see closure note below; no source, tests,
  dependency, version, ROCm, NFS, queue, service/config, or production changes.

**Checks (2026-12-16).** Documentation consistency check across report, task,
`HANDOFF.md`, and Decision Journal §38: passed. `git diff --check` /
`--cached --check`: clean. Secret scan of all staged files: 0 secret-pattern
hits, 0 forbidden filenames. New files have final newlines and no trailing
whitespace. Staged diff is documentation/task only (4 files); no source, tests,
dependency, version, or production changes. Raw host evidence remains outside
Git; ignored `.local-transcribe-wip` never staged.

**Task state / STOP.** Task 048 updated and moved from `wip/` to `review/` with
internal status `review`; commit pushed on `investigate/rocm-worker-stability`.
**STOP for coordinator review.** No implementation, remediation, merge, release,
or branch cleanup.
