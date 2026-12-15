# v0.10.0 production upgrade and rollback runbook (PREFLIGHT APPROVED — PRODUCTION EXECUTION NOT AUTHORIZED)

**Status: Preflight approved — production execution not authorized.** This
document records the procedure proven by isolated preflight rehearsals for
Task 046 (`DEPLOY-PREFLIGHT-0100`). Coordinator approval covers the preflight
merge and task closure only; it is **not** authorization to change production.
Drae supplied the operator-verified **Nomnom** inventory: Nomnom is a 0.9.0
manual producer only with `local-transcribe-worker.service` disabled. The
former discovery blocker is cleared for planning, and the required Nomnom-local
artifact verification/backup/isolated rehearsal (§8) was executed locally on
Nomnom on 2026-12-15 and **PASSED**. Task 046 was reviewed, approved for merge,
and closed. A separate, explicitly authorized production change window is still
required. Do not execute any production step until the coordinator has opened
that separate change window.

- Candidate: `local_transcribe 0.10.0` from
  `910937e75fbe68ba6e8b638d983d7da1f931d001`
- Staging root on Minion:
  `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/`
- Runbook owner: coordinator-approved operator only
- No source change, version bump, merge, tag, publish, install, service change,
  queue write, config change, or SSH configuration change is part of this
  preflight.

## 1. Inputs and evidence (outside Git)

Verify these hashes before any authorized execution:

| Input | SHA256 / record |
|-------|-----------------|
| `BASE/dist/local_transcribe-0.10.0-py3-none-any.whl` | `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6` |
| `BASE/dist/local_transcribe-0.10.0.tar.gz` | `07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82` |
| `BASE/dist/SHA256SUMS` | `33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a` |
| Minion rollback tree `BASE/rollback-minion-26/local_transcribe-0.8.1-installed-tree.tar.gz` | `d4ef974bbe7952c41007f8a25a1db6343d32ea2149a38aac77c88d597a533aaf`; verify `baseline-sha256.txt` after restore |
| Minion baseline config copy / original config hash | `bc415d3a99e39e42254aa942be1a857ae7e6e80a202a2c98ab0bca96daa22ab0` |
| Aether rollback tree `aether:BASE/rollback-aether/local_transcribe-0.9.0-installed-tree.tar.gz` | `00b715efe3a72a06c09b11e5301ea7bf9552dce531bc7b300266973d995f5b70`; verify `baseline-sha256.txt` after restore |
| Aether baseline config copy / original config hash | `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299` |
| Aether ROCm trees (host-local on Aether) `rocm-sdk-installed-trees-7.13.0a20260515.tar.zst` | `a250a5b881a203a0792f402ad7fc907fd78f144bba524946e1aed2045723d621`; keep production injected packages unchanged |
| Aether libhsa runtime | `_rocm_sdk_core/lib/libhsa-runtime64.so.1` sha256 `97fbbeda0548d6b15b15956056a1fc4b3593acc5d3cbe15874225b0520aff2a5` |
| Existing production `batch_status.json` | 3,740,814 bytes; sha256 `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`; mtime `2026-12-11 10:37:44.690834657 +0000` |
| Nomnom 0.9.0 rollback baseline | Captured locally on Nomnom 2026-12-15 (§8): `nomnom:BASE/rollback-nomnom/local_transcribe-0.9.0-installed-tree.tar.gz` sha256 `a131dd5e23f49a4133682190dd0493faa7a998ceab42bf892d8a867e955b06bc`; `baseline-sha256.txt` 96 entries verified OK; pipx metadata; protected config copy mode 0600 with sha256 `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87`. Host-local; do not substitute Minion/Aether baselines. |
| Aether restart-history evidence | `BASE/evidence/aether-worker-restarts.txt` sha256 `c71b3b9c...`; summary `0f49564a...`; components `76a43960...` (read-only, mirrored from Aether) |

Evidence in `BASE/`: `dist/`, `gate/`, `nfs-lab/`, `rehearsal-minion/`,
`rehearsal-aether/`, `rollback-minion-26/`, `rollback-aether/`,
`rollback-compat-aether/`, `rollback-compat-minion/`, `rollback-nomnom/`
(host-local on Nomnom), `evidence/` including `evidence/nomnom-rehearsal/`
(host-local on Nomnom). Raw protected config copies, large ROCm tarball, and raw
strace remain outside Git.

`BASE` means the staging root above. On Aether use the mirrored subset at the
same path; the 848 MiB ROCm tarball is host-local on Aether. Nomnom has a
captured host-local `BASE` baseline and sanitized §8 evidence created locally
on Nomnom on 2026-12-15 (Task 046 approved and closed); its raw protected config
copy and baseline tarball remain outside Git. All deployment and rollback
artifacts remain retained for the separately authorized production window.

## 2. Topology and hard constraints

| Host | Current install | Role | Queue mount | Constraints |
|------|-----------------|------|-------------|-------------|
| `minion-26` | `lt 0.8.1` from `b3cf22ee5da337fab9dcd37fb97506f5beab012b`, Python 3.14.4 | Producer only (`ref-api.service` invokes external `~/.local/bin/lt queue add`); no local-transcribe worker unit | `/opt/md2` = `depot.draeician.com:/mnt/tank/md2` **NFSv4.2** (`vers=4.2,local_lock=none,hard,tcp`); config `expected_nfs_version: 3` | Producer commands work on NFSv4.2; `queue path`/worker/doctor mount validation report the expected NFS version mismatch. Do **not** start a worker on Minion, do not change mounts or `expected_nfs_version`. |
| `aether` | `lt 0.9.0` from `42d12b251db1f5aea004d3208dc6b9adabbf5713`, Python 3.13.7, injected ROCm | Worker; `local-transcribe-worker.service` (`lt worker run --standby`), slot 0, PID 4159715 at preflight | `/opt/md2` = `depot.draeician.com:/mnt/tank/md2` **NFSv3** (`vers=3,local_lock=none,hard,tcp`); config `max_workers: 2`, `expected_server`/`expected_export` set, `watch_legacy_pending: false` | Worker requires validated NFSv3. Preserve injected packages `ctranslate2 4.8.3`, `rocm-sdk-core 7.13.0a20260515`, `rocm-sdk-libraries-gfx1151 7.13.0a20260515`. |
| `nomnom` | `lt 0.9.0` under pipx, Python 3.12.3, pipx 1.4.3; ref-cli installed; operator inventory verified locally and §8 rehearsal **PASS** 2026-12-15 | **Manual producer only**: no running worker; `local-transcribe-worker.service` **disabled**; no active ref-api/refwatch; no transcription timer/cron | `/opt/md2` **NFSv3 hard/TCP**; production queue path/UUID correct | `queue.max_workers: 2`; **never start/enable worker**; worker stays disabled across upgrade/rollback; §8 local baseline and isolated rehearsal captured/passed; local manual producer must be quiesced during the window |

Queue: `/opt/md2/music/youtube/transcripts/transcription-queue`, UUID
`8c6fc098-8cbe-41ae-9689-dd759797a582`. Queue `created_by: nomnom`. Never delete
lock files (`worker/worker.lock`, `worker/slots/*.lock`, `worker/claims/*.lock`);
they persist across release and are not deleted manually.

### Preflight rollback compatibility evidence

A disposable NFSv3 queue under the shared lab root
(`.../rollback-compat-20261215T063333Z/queue`) exercised 0.10-created records
against restored/older versions with production gates enforcing idle windows:

- 0.10.0 candidate enqueued local-audio jobs and its worker completed `010a`
  (non-empty transcript; record sha256 `397d3d12...`), leaving `010b` pending.
- Restored captured 0.9.0 tree verified against its `baseline-sha256.txt`
  (44 files), `lt version 0.9.0`; 0.9.0 worker processed 0.10-created pending
  `010b` and did **not** alter the 0.10-completed `010a` record (byte-identical
  sha256). 0.9.0 producer enqueued `090c`; 0.9.0 worker processed it.
- Restored captured 0.8.1 tree verified (43 files), `lt version 0.8.1`;
  0.8.1 producer read the 0.10/0.9 completed records (`queue stats/list/show`)
  and enqueued `081d`; 0.9.0 worker processed it.
- Final queue: 4 completed, 0 failed/retry/pending/processing; all transcripts
  non-empty; production config/worker/batch_status hashes unchanged.
  Evidence: `BASE/rollback-compat-aether/`, `BASE/rollback-compat-minion/`.
  Sequential rollback compatibility is proven; **concurrent mixed-version
  producer writers remain forbidden**.

### Verified version constraints

- **No mixed-version producer writers.** Do not let an old and new `lt`
  producer write concurrently. Quiesce **both Minion and Nomnom** producers
  before replacing `lt` and keep them quiesced through verification. Minion is
  quiesced at `ref-api.service`; Nomnom is a manual producer with its worker
  disabled and no active ref-api/refwatch/timer/cron — quiesce any manual
  `lt`/ref-cli writer locally and keep it quiesced. **Rollback to differing
  producer versions requires preventing concurrent mixed-version writes:** a
  rollback from 0.10.0 to Minion 0.8.1 and/or Nomnom 0.9.0 is supported only
  while all producers are quiesced before any version change and remain
  quiesced until every host runs its intended restored version and no
  old-version writer remains. Do not allow 0.8.1/0.9.0 and 0.10.0 producers to
  write concurrently in either direction. Admin writes (`queue repair`,
  `import`, `force`) are forbidden during the window.
- **0.8.1 ↔ 0.9/0.10 worker exclusivity.** A 0.8.1 worker takes exclusive
  `worker/worker.lock`; 0.9/0.10 workers take a shared lock on that file plus
  exclusive per-slot locks. They cannot coexist. No 0.8.1 worker exists on
  Minion; Aether is already 0.9.0, so the worker upgrade is 0.9.0 -> 0.10.0
  (shared/slot compatible in isolated lab), but the worker still must be
  stopped and replaced under the change window rather than hot-reloaded.
  Nomnom is **manual producer only** and its worker service must remain
  disabled/inactive before, during, and after upgrade or rollback.
- **Aether restart history is not stable baseline.** `NRestarts=30` includes
  74 historical exit-code, 37 OOM-kill, and 36 core-dump failures; recent
  pre-restart history includes recurring ROCm/HIP `Memory Fault Error` in
  Thrust `__fill` kernels followed by SIGABRT (Dec 7/11/14). Current PID
  4159715 has been active since `2026-12-14 22:24:44 UTC` without restart
  during preflight, but do not claim historical stability. Record the
  pre-existing `NRestarts`/PID and abort on a new restart loop or GPU error;
  any new ROCm ABRT/OOM is an incident to investigate, not presumed caused or
  fixed by the version change.
- **Per-job claims.** 0.9/0.10 hold per-job NLM claim locks in
  `worker/claims/<execution-id>.lock`. While a claim lock is held, competing
  claims and recovery from another host are blocked even after lease expiry.
  After holder death/release, recovery honors `max_attempts`: remaining
  attempts returns the job to `retry` (`worker_interrupted`, `retryable=true`);
  exhausted attempts moves it to `failed` (`retryable=false`). Do not manually
  edit or delete queue records or locks.
- **0.10 status behavior.** Default `lt status` counts state directories
  without opening execution JSON, does not check transcripts, writes no
  `batch_status.json`, and prints `Transcript validation: not performed`.
  `--validate` is metadata-only; `--write-compat` is opt-in; `--no-write-compat`
  remains accepted. `lt report` is unchanged.
- **0.8.1 status hazard.** Installed 0.8.1 `lt status` auto-writes
  `batch_status.json`. Do not run it on production, including after rollback.
- **Locks inside status probing.** Routine status probes existing lock paths
  with `openat(..., O_RDWR|O_CREAT|O_APPEND, 0666)`; on the production queue
  those lock files already exist. Do not run status on a queue missing expected
  lock files (it can create empty lock files).
- **Compatibility consumers.** No accessible `batch_status.json`/`lt status`
  consumer was found on Minion or Aether. Nomnom operator inventory reports
  ref-cli installed but no active ref-api/refwatch or transcription timer/cron;
  the §8 local procedure records a read-only consumer check and must not run
  0.9.0 `lt status` against the production queue during precheck. Do not
  regenerate `batch_status.json` unless a coordinator-approved consumer
  requires it, and then do so explicitly via `lt report` or `lt status
  --write-compat` after recording the prior sha256. Never run 0.8.1 `lt status`.
- **Aether expected status output (with `max_workers: 2`):** `Worker cap: 2`
  and **`Active workers: 1/2`** with `slot 0 host=aether pid=<pid> job=<id or
  ->`. An earlier isolated Minion-like config lacking `max_workers` reported
  cap 1/1; corrected read-only measurement with `max_workers: 2` confirmed
  `1/2`. Do not treat `1/1` as expected Aether output.
- **Proposed `queue.max_workers: 2` standardization (no config change during
  preflight):** Aether and Nomnom already configure `queue.max_workers: 2`;
  Minion lacks the key and its status reports cap 1. Proposal: standardize
  `max_workers: 2` on all three hosts so reporting matches and future slot
  capacity is consistent. Minion stays producer-only on NFSv4.2; no config edit
  is authorized from preflight. Any config change requires separate
  authorization, a fresh mode-0600 protected backup, before/after sha256
  recording, and only then verification; do not silently edit config during
  this procedure.

## 3. Entry gate (all must be true before any mutation)

1. **Nomnom ready for manual-producer upgrade:** operator-supplied inventory
   verified by the completed §8 local precheck (0.9.0 manual producer only,
   worker disabled/inactive, no active ref-api/refwatch or timer/cron, NFSv3
   hard/TCP, correct queue path/UUID, `max_workers: 2`; §8 PASS 2026-12-15),
   **plus** completed §8 Nomnom-local artifact verification/baseline backup/
   isolated upgrade-rollback-re-upgrade evidence in
   `nomnom:BASE/rollback-nomnom/` and sanitized results in
   `nomnom:BASE/evidence/nomnom-rehearsal/` returned to the coordinator,
   **plus** a local manual-producer quiescence commitment for the window (no
   active `lt`/ref-cli writer). If §8 evidence is missing or any §8 check
   failed: **STOP**.
2. **Separate change-window authorization** recorded for production pipx
   changes on Minion/Aether/Nomnom, Minion `ref-api` quiesce, Nomnom manual
   producer quiesce, and Aether worker stop/start. No merge/tag/deploy is
   implied.
3. **Artifact hashes verified** in `BASE/dist/SHA256SUMS` and rollback baseline
   hashes/sizes match the table above; protected config baseline copies exist
   mode 0600 (including `nomnom:BASE/rollback-nomnom/config.yaml` created by
   §8).
4. **Host read-only prechecks** captured fresh in `BASE/evidence/cutover-<utc>/`:
   - Minion: `lt version` = 0.8.1 (never run status on production with 0.8.1);
     installed tree hashes match baseline; `ref-api.service` and
     `refwatch.service` states; config sha256 = `bc415d3a...`; mount facts;
     queue counts/state listing; `batch_status.json` sha256; no worker unit;
     no unknown `lt` writers.
   - Aether: `lt version` = 0.9.0; installed tree hashes match baseline; worker
     service state/PID/restarts (record baseline `NRestarts=30` and current PID
     4159715 if still active); `lslocks`/holder evidence for `worker.lock` and
     `slot-0.lock`; injected ROCm package metadata and libhsa hash; config
     sha256 = `e4d37bcd...`; NFS mount fact (`vers=3` hard TCP
     local_lock=none); queue counts/state listing; `batch_status.json` sha256;
     check recent journal for ROCm/ABRT/OOM context.
   - Nomnom (locally via Drae/local agent, read-only): `lt version` = 0.9.0;
     installed tree hashes match its captured §8 baseline; Python/pipx/ref-cli
     recorded; `local-transcribe-worker.service` disabled and inactive;
     no worker process; no active ref-api/refwatch; no transcription
     timer/cron; no manual `lt` writer; config sha256 matches §8 baseline and
     still has `queue.max_workers: 2`; NFSv3 hard/TCP; production queue
     path/UUID correct; queue counts/state listing and `batch_status.json`
     sha256; do **not** run 0.9.0 `lt status` on production.
   - Queue is drained: pending 0, processing 0, retry 0, `worker/state.json`
     `current_execution_id: null`. If a retry becomes due, wait until the
     production worker completes it or the approved window explicitly
     accounts for it. Do not cancel/retry/purge production jobs.
   - No undiscovered producer process on Minion/Aether; Nomnom manual
     producers confirmed quiesced/ready above.
5. **Abort immediately** if any precheck differs from expected, any NLM lock is
   held by an unexpected/mixed-version process, any unknown producer exists,
   Nomnom's worker is not disabled, or §8 evidence is absent/failed.

## 4. Cutover procedure (proposed; execute only after entry gate)

All commands are illustrative for the authorized operator. Use an isolated
`HOME` only where specified; never point rehearsal/disposable commands at the
production queue. Record before/after hashes and outputs under
`BASE/evidence/cutover-<utc>/` (outside Git). Keep existing lock files.

### Phase 0 — Reconfirm gate and capture baselines (read-only)

- Verify §8 Nomnom-local baseline/rehearsal evidence, Nomnom manual-producer
  quiescence plan, and change-window authorization.
- Re-run the read-only prechecks in §3 on Minion/Aether and locally on Nomnom;
  confirm queue idle and production worker holds only expected shared + slot-0
  locks.
- Snapshot `batch_status.json` stat/sha256, queue directory counts/listing
  hash, worker state JSON, config sha256, installed file hashes, ROCm package
  metadata/libhsa hash. Record baseline service state/PID/`NRestarts` on
  Aether and disabled/inactive worker plus no active ref/timer/cron on Nomnom.
- Check service states/restarts on Minion (`ref-api`, `refwatch`) and Aether
  (`local-transcribe-worker`). Abort on any unexpected state.

### Phase 1 — Quiesce producers (Minion and Nomnom)

- **Minion:** stop new admissions at the approved service boundary (normally
  `ref-api.service`; do not touch `refwatch` unless the approved ticket says
  it also writes queue state — preflight found it is not a producer).
- **Nomnom (manual producer):** coordinate a local manual-producer freeze
  with Drae/local agent — confirm no running `lt`/ref-cli queue writer, no
  active ref-api/refwatch, no transcription timer/cron, and
  `local-transcribe-worker.service` disabled/inactive. Do not start or enable
  the worker; do not stop/disable unrelated services beyond the approved local
  instruction. Keep manual producers quiesced until Phase 4.
- Wait/confirm no running `lt queue add`/`lt transcribe`/`lt batch` writer and
  producer process on either producer host; check open handles/lock-free
  waiting as applicable.
- Confirm queue remains pending 0/processing 0/retry 0 and worker current job
  becomes null. Do not enqueue/cancel/retry/repair/purge production jobs.
- Keep Minion and Nomnom producers stopped/quiesced until Phase 4.

### Phase 2 — Upgrade Minion producer `lt` 0.8.1 -> 0.10.0

- Verify Minion installed tree matches captured 0.8.1 baseline before replace.
- Run the proven offline upgrade in the production pipx environment (existing
  deps preserved, no network):
  `pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`
  (use the host's existing pipx/python paths; do not install missing tooling).
- Verify:
  - `~/.local/bin/lt version` -> `0.10.0`; `pipx runpip local-transcribe show
    local-transcribe` -> Version `0.10.0`; installed metadata matches.
  - Config sha256 unchanged (`bc415d3a...`); config file untouched.
  - Default `lt status` (read-only used in preflight; expected ~0.7 s, no
    `batch_status.json` write, `Transcript validation: not performed`) reports
    queue counts; `batch_status.json` size/mtime/sha256 unchanged; queue
    listing hash unchanged. If lock files are missing on the queue (not the
    expected current state), do not run status.
  - `lt queue stats` works; `lt queue path` may report the expected NFS
    version mismatch (found 4, expected 3) — this is the accepted
    producer-only NFSv4.2 constraint. Do not attempt worker/doctor mount
    validation or start a worker on Minion.
- **Abort checkpoint M1:** if version/metadata is wrong, config changed,
  `batch_status.json` changed, queue records changed unexpectedly, or status
  reports unexpected errors -> roll back Minion tree (§5) while producers are
  still quiesced and stop.

### Phase 2b — Upgrade Nomnom manual producer `lt` 0.9.0 -> 0.10.0 (local operator)

- This phase runs locally on Nomnom by Drae/a local OpenCode agent; Minion/
  Aether have no authorized Nomnom SSH access and SSH config must not be
  changed. Keep `local-transcribe-worker.service` disabled/inactive throughout.
- Verify `nomnom:BASE/rollback-nomnom/` baseline tarball, `baseline-sha256.txt`,
  pipx metadata, and protected mode-0600 config copy exist from §8; verify
  installed tree hashes still match that baseline and `lt version` is 0.9.0.
- Verify candidate wheel SHA256 `b0d6fd78...` and run the same offline upgrade
  with existing deps preserved and no network:
  `pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`
- Verify:
  - `~/.local/bin/lt version` -> `0.10.0`; pip metadata Version `0.10.0`;
    dependency freeze unchanged except local-transcribe.
  - Config sha256 unchanged from §8 baseline; still `queue.max_workers: 2`,
    correct production queue path/UUID, NFSv3 hard/TCP mount unchanged.
  - `systemctl --user is-enabled/is-active local-transcribe-worker.service`
    remain disabled/inactive; no worker process; no active ref-api/refwatch;
    no transcription timer/cron.
  - `lt queue stats` works read-only on production queue; if lock files exist
    as expected, default 0.10 `lt status` reports queue counts and writes no
    `batch_status.json` (record before/after sha256; never run 0.9.0/0.8.1
    status on production). If expected lock files are missing, do not run
    status.
  - Isolated §8 disposable-queue producer smoke already verified 0.10.0 writes
    and no-compat default status; do not enqueue a production test job.
- **Abort checkpoint N1:** on version/metadata/config/service/queue anomaly,
  restore Nomnom's captured 0.9.0 tree per §5 while producers remain quiesced
  and stop.

### Phase 3 — Upgrade Aether worker `lt` 0.9.0 -> 0.10.0

- Confirm Aether installed tree matches captured 0.9.0 baseline and injected
  ROCm metadata/libhsa hashes match the table. Record pre-restart
  `NRestarts=30` and current PID/history context (ROCm ABRT/OOM history, do
  not assume stability).
- Stop `local-transcribe-worker.service` (only after Phase 1/2b and queue
  idle). Wait until inactive and verify the worker process exited and no NLM
  holder remains for `worker.lock`/`slot-0.lock` (locks released; lock files
  stay). If a job is processing, abort or wait for completion before
  stopping; never kill an active job absent approved incident handling.
- Run the proven offline upgrade while preserving injected ROCm packages and
  existing dependency set:
  `pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`
- Verify before restarting the worker:
  - `lt version` -> `0.10.0`; pip metadata Version `0.10.0`; freeze/dependency
    set unchanged; injected `ctranslate2 4.8.3`, `rocm-sdk-core` and
    `rocm-sdk-libraries-gfx1151 7.13.0a20260515` metadata unchanged; libhsa
    sha256 `97fbbeda...` unchanged; config sha256 `e4d37bcd...` unchanged.
  - Run an isolated disposable-queue GPU smoke using the installed executable
    and local flat tiny model (same shape as rehearsal): expect
    `gpu_runtime_status (True, '')`, `gpu_backend amd-rocm`, one CUDA/device,
    non-empty transcript; default status writes no compat file in isolated
    output. Do not point the smoke at production queue.
  - Default status against production queue reports `Worker cap: 2`, no
    compat write, and `batch_status.json` sha unchanged.
- **Abort checkpoint A1:** if any verification fails, do not start the 0.10
  worker; roll back Aether tree (§5) while queue idle and worker stopped.
- Start `local-transcribe-worker.service` (authorized operator). Verify:
  - service active; PID recorded; no crash loop spike beyond baseline
    observation (`NRestarts=30` existed before; abort on any new restart loop,
    ROCm ABRT/OOM/core-dump, or GPU error);
  - worker holds shared NLM lock on `worker/worker.lock` and exclusive lock on
    `worker/slots/slot-0.lock` (stale Nomnom slot-1 metadata remains; do not
    manually delete lock files);
  - `worker/state.json` consistent (aether, slot 0, active, queue UUID);
    status reports **`Worker cap: 2`** and **`Active workers: 1/2`** with slot 0
    host=aether (not `1/1`; Aether has `max_workers: 2`);
  - monitor startup logs and first existing/pending job; do not create an
    unauthorized production test job.
- **Abort checkpoint A2:** on failed startup, lock anomaly, GPU error, new
  ROCm/OOM restart, or unexpected job failures, stop worker and execute
  rollback (§5).

### Phase 4 — Resume producers and verify end-to-end

- Restart/resume the Minion producer service and lift the Nomnom manual
  producer freeze only after Aether 0.10 worker is verified healthy and queue
  idle constraints are satisfied.
- Verify `ref-api.service` active on Minion with unchanged environment/config;
  ref-api venv still has no `local_transcribe` import (uses external `lt`); no
  stale/mixed-version `lt` process running from an old path.
- Verify Nomnom `lt version` 0.10.0, config hash unchanged, NFSv3 mount
  unchanged, no test jobs in production, and `local-transcribe-worker.service`
  remains **disabled/inactive**; no active ref-api/refwatch/timer/cron.
- Verify queue counts are sane, worker state updates, and `batch_status.json`
  remains unchanged unless explicitly updated under approval. If a consumer
  requires an update, use the newly installed 0.10 `lt status --write-compat`
  or `lt report` with before/after hash recorded; never run 0.8.1 status.
- Do not enqueue a production test URL unless the change ticket separately
  authorizes it and records the expected cleanup.
- Capture final host snapshots/hashes into `BASE/evidence/cutover-<utc>/`
  (including Nomnom-local evidence returned by the local operator).
  Keep raw protected config copies and large files outside Git.

## 5. Rollback procedure

Rollback triggers include: any abort checkpoint failure, Aether worker/GPU
failure under 0.10, unexpected lock/mixed-version state, queue corruption
symptoms, or coordinator decision. Rollback restores the **captured installed
trees**, not rebuilt same-version wheels. Never delete lock files or manually
edit queue records.

### Rollback order

**Differing-version rollback requires prevention of concurrent mixed-version
writes.** Quiesce all Minion and Nomnom producers before changing any producer
version, keep them quiesced through the rollback and verification, and resume
only after every host runs its intended restored version with no old-version
`lt`/ref-cli writers remaining. Never run 0.8.1/0.9.0 and 0.10.0 producers
concurrently.

1. **Re-quiesce Minion and Nomnom producers.** Minion: stop/keep stopped
   `ref-api.service`; verify no new `lt` writer. Nomnom manual producer:
   coordinate local freeze with Drae/local agent; confirm no active `lt`/
   ref-cli writer, no active ref-api/refwatch, no transcription timer/cron, and
   `local-transcribe-worker.service` remains disabled/inactive. Confirm queue
   processing/pending/retry state and current worker behavior; do not
   purge/cancel jobs.
2. **Stop Aether worker** `local-transcribe-worker.service`; wait inactive and
   verify no worker process/NLM holder remains on `worker.lock`/`slot-0.lock`.
   If an active job is running, prefer waiting for completion; if the worker
   died leaving an abandoned claim, collection is automatic after NLM release
   and recovery honors `max_attempts` (do not edit records or delete claim lock
   files). Record any processing/retry state for handoff.
3. **Restore Aether 0.9.0 tree** from
   `BASE/rollback-aether/local_transcribe-0.9.0-installed-tree.tar.gz` into the
   production venv as proven in rehearsal: remove 0.10 package/dist-info,
   extract captured 0.9.0 tree, restore captured metadata/shim; preserve
   injected ROCm packages and existing dependencies. Verify
   `sha256sum -c baseline-sha256.txt`, `lt version` -> 0.9.0, pip metadata
   0.9.0, `ctranslate2 4.8.3`, ROCm package versions, libhsa sha256
   `97fbbeda...`, config sha256 `e4d37bcd...`.
   - **Abort rollback checkpoint R1:** on hash/version/ROCm failure, do not
     start any worker; escalate with the host stopped and intact evidence.
4. **Start Aether 0.9.0 worker** and verify service active, slot 0 active,
   shared `worker.lock`/exclusive `slot-0.lock`, state JSON consistent, GPU
   runtime healthy via isolated smoke or startup logs. Status must report
   `Worker cap: 2` and `Active workers: 1/2` with slot 0 host=aether (Aether
   `max_workers: 2`). Confirm 0.9.0 handles any pending/retry records left by
   0.10 (0.9.0 understands slot/claim/lease fields per preflight review);
   monitor recovery behavior. Rollback compatibility was rehearsed: restored
   0.9.0 worker processed a 0.10-created pending local-audio record and left a
   0.10-completed record byte-identical; sequential 0.8.1/0.9.0 producers also
   worked against 0.10/0.9 records.
5. **Restore Minion 0.8.1 tree** while producers are still stopped: remove
   0.10 package/dist-info, extract captured
   `BASE/rollback-minion-26/local_transcribe-0.8.1-installed-tree.tar.gz`,
   restore metadata/shim; verify `sha256sum -c baseline-sha256.txt`,
   `lt version` -> 0.8.1, pip metadata 0.8.1, config sha256 `bc415d3a...`.
   Do not run 0.8.1 `lt status` on production (it writes `batch_status.json`).
6. **Restore Nomnom 0.9.0 tree locally** while Nomnom manual producers are
   still quiesced (if Nomnom was upgraded in Phase 2b): remove 0.10
   package/dist-info, extract captured
   `nomnom:BASE/rollback-nomnom/local_transcribe-0.9.0-installed-tree.tar.gz`,
   restore captured pipx metadata/shim; verify `sha256sum -c
   baseline-sha256.txt`, `lt version` -> 0.9.0, pip metadata 0.9.0, config
   sha256 matches §8 baseline (`queue.max_workers: 2`), NFSv3 hard/TCP,
   `local-transcribe-worker.service` disabled/inactive, no active
   ref-api/refwatch/timer/cron, and `batch_status.json` unchanged. Do not run
   0.9.0 status on production during rollback.
   - **Abort rollback checkpoint N2:** on hash/version/config/service anomaly,
     keep Nomnom manual producers quiesced, leave worker disabled, and
     escalate with local evidence.
7. **Resume Minion and Nomnom producers** only after worker 0.9.0 and both
   producer versions (Minion 0.8.1, Nomnom 0.9.0) are verified; confirm Minion
   `ref-api.service` active, Nomnom manual producer freeze lifted, worker still
   disabled, and no mixed-version processes.
8. Verify `batch_status.json` still matches its recorded baseline unless an
   approved rollback action explicitly changes it; record final counts,
   hashes, and any interrupted/retry jobs in `BASE/evidence/rollback-<utc>/`.
   Notify coordinator; do not retry/repair/purge production records without
   separate authorization.

### Rollback of partial/failed cutover states

- If cutover aborts before Minion producer change (Phase 1/2), only resume
  producers once any partial install is verified unchanged/rolled back.
- If cutover aborts after Nomnom Phase 2b, restore Nomnom's captured 0.9.0
  tree locally while manual producers are quiesced and worker remains disabled.
- If Aether install succeeded but worker never started, rollback step 3 is
  still required if aborting 0.10.
- If rollback itself is blocked by unknown locks/producers, stop and escalate
  with hosts in the safest documented state; do not delete locks or force-kill
  unless an explicit incident procedure authorizes it.

## 6. Post-cutover / post-rollback verification and handoff

Record in `BASE/evidence/cutover-<utc>/` or `rollback-<utc>/` (sanitized
summaries only in Git if needed):

- Nomnom operator inventory, §8 local baseline/rehearsal evidence, and
  authorization reference; confirmation worker stayed disabled/inactive.
- Before/after `lt version` + installed metadata/package hashes on all three
  hosts (`minion-26`, `aether`, `nomnom`).
- Config hashes, mount facts, NFS validation result, lock holder evidence.
- Aether ROCm package metadata/libhsa hash, pre-existing `NRestarts`/PID/ABRT
  history, and isolated GPU smoke result.
- Queue counts/listing hashes; worker state; `batch_status.json` stat/sha256.
- Service states/PIDs/restarts; any jobs recovered/retried and outcomes.
- Confirmation that no lock files were deleted, no production records were
  manually edited, no mixed-version writers ran, Nomnom worker stayed
  disabled, and no unapproved config/mount/NFS/ROCm/package/SSH changes
  occurred.

## 7. Residual constraints and coordinator decisions

- **Nomnom status:** operator inventory verified locally by §8 (0.9.0 manual
  producer only, Python 3.12.3/pipx 1.4.3, ref-cli installed, no running
  worker, worker service disabled/inactive, no active ref-api/refwatch or
  timer/cron, NFSv3 hard/TCP, correct queue path/UUID, `max_workers: 2`); no
  longer an unresolved discovery blocker. The §8 local baseline/rehearsal was
  executed locally on Nomnom on 2026-12-15 and **PASSED**; Task 046 was
  reviewed, approved for merge, and closed, while production cutover still
  requires a separate authorized change window. Nomnom is **manual producer
  only**; never enable/start its worker.
- **Minion NFSv4.2 producer-only:** accepted in principle from prior task 043;
  keep `expected_nfs_version: 3` as worker-role guard; producer commands work
  on NFSv4.2 lab queue; do not start worker there or alter mounts/config.
  `queue path` shows NFS version mismatch by design on Minion.
- **Standardize `queue.max_workers: 2` proposal:** Aether and Nomnom already
  have 2; Minion lacks the key and reports cap 1. Proposal is documentation
  only during preflight; no config edit is authorized. Aether cutover/rollback
  status must report `Worker cap: 2` / `Active workers: 1/2`. Any future config
  change requires separate authorization and a fresh protected backup.
- **Aether restart risk:** `NRestarts=30` is historical including ROCm/HIP
  memory-fault SIGABRT core-dumps (Dec 7/11/14), OOM kills, and exit-code
  failures; current PID active since Dec 14 22:24:44 UTC does not prove
  stability. Monitor for new restarts/GPU faults during any window.
- **Rollback compatibility:** disposable-queue rehearsal passed restored 0.9.0
  worker consuming 0.10-created records, and sequential 0.8.1/0.9.0 producer
  compatibility. **Rollback to a differing producer version requires
  preventing concurrent mixed-version writes:** quiesce all Minion and Nomnom
  producers before replacing versions, keep them quiesced through verification,
  and resume only after all hosts run their intended restored versions with no
  old-version writers remaining; concurrent mixed-version producer writers
  remain forbidden.
- **Status lock-probe caveat preserved:** routine status probes lock paths with
  `openat(..., O_RDWR|O_CREAT|O_APPEND, 0666)`; existing production lock files
  were unchanged, but running status on a queue missing expected lock files can
  create empty lock files. Do not run status on such a queue; never delete
  lock files.
- **Stale artifacts in queue:** hidden 0-byte `.9e27...tmp.nomnom...` file in
  `processing/` and stale Nomnom slot-1 metadata remain observed; do not
  delete or repair during preflight/cutover absent explicit authorization.
- **Documentation inconsistencies:** `SPEC-queue.md`, `project_spec.md`,
  `AGENTS.md`, `docs/QUEUE_OPERATOR.md`, and early
  `docs/QUEUE_DESIGN_DECISIONS.md` still contain single-exclusive-worker or
  Nomnom-worker-host assumptions; recorded in Task 046 evidence, not edited by
  this preflight. Coordinate a separate docs update.
- **No production test job** is authorized by this runbook; any post-cutover
  producer verification must be separately scoped.

## 8. Nomnom-local procedure — artifact verification, backup, isolated upgrade/rollback/re-upgrade (executed PASS 2026-12-15)

**Executed locally on Nomnom on 2026-12-15 — PASS.** The delegated local
OpenCode agent ran §§8.1–8.4 on Nomnom (`nomnom`) using the procedure below;
sanitized evidence is in `nomnom:BASE/evidence/nomnom-rehearsal/` and the
host-local baseline in `nomnom:BASE/rollback-nomnom/`. Task 046 was approved
and closed; the procedure is retained for reproducibility, and production
cutover is still **not authorized**. Minion/Aether have no authorized Nomnom SSH
access, so any re-run must happen locally on Nomnom. Do **not** modify SSH
configuration/keys, enable/start `local-transcribe-worker.service`, write to
the production queue, install from network/indexes, or edit production config
with this procedure. Expected invariants: Nomnom is a 0.9.0 manual producer
only, Python 3.12.3/pipx, ref-cli installed, worker service disabled/inactive,
no active ref-api/refwatch or transcription timer/cron, NFSv3 hard/TCP, correct
production queue path/UUID, `queue.max_workers: 2`, Aether sole active worker.
Stop and report if any invariant differs.

### 8.0 Execution result (2026-12-15, PASS)

- Precheck start `2026-12-15T13:07:55Z`; final `RESULT.txt` **PASS** at
  `2026-12-15T13:08:17Z`; `commands.tsv` 270 logged commands, only nonzero
  exits are expected `systemctl is-enabled` (1) / `is-active` (3) assertions;
  `failure.txt` empty.
- Staged artifacts verified on Nomnom: wheel
  `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`, sdist
  `07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82`,
  `SHA256SUMS` `33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a`;
  `sha256sum -c SHA256SUMS` OK.
- Precheck confirmed 0.9.0 (`lt version`/`--version`/metadata/`pip show`),
  pipx 1.4.3, Python 3.12.3, worker service disabled/inactive, no active
  local-transcribe/ref-api/refwatch processes, no transcription timer/cron,
  NFSv3 hard/TCP, production config sha256
  `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87` with
  correct path/UUID/`max_workers: 2`, `batch_status.json` sha256
  `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`
  unchanged, queue counts pending 0/processing 0/retry 0/completed 9634/
  failed 258/cancelled 1816, expected test reservation keys absent,
  compatibility consumer scan `none`; 0.9.0 `lt status` was not run on
  production.
- Baseline captured mode 0600 host-local: config copy sha256
  `f5823f6c...`; installed tree tarball sha256
  `a131dd5e23f49a4133682190dd0493faa7a998ceab42bf892d8a867e955b06bc`;
  `baseline-sha256.txt` 96 entries verified OK exit 0; pipx metadata/shim/
  shebang/freeze/pipshow captured.
- Isolated disposable-queue rehearsal passed 0.9.0 -> 0.10.0 -> 0.9.0 ->
  0.10.0: CLI/metadata/pip-show versions matched at every stage; captured-tree
  hash checks passed at both 0.9.0 stages; non-`local-transcribe` dependency
  inventories identical at all stages; 0.9.0/0.10.0/0.9.0 enqueued
  `ccccccccccc`/`ddddddddddd`/`eeeeeeeeeee` and all 3 pending records were
  readable by final 0.10.0; default 0.10.0 status wrote no
  `batch_status.json` and reported `Transcript validation: not performed`
  (0.31 s / 0.30 s); explicit `--validate --write-compat` wrote non-empty JSON
  (`dict 2` then `dict 3`, sha256 `d8f72732...` / `a80bf56e...`); isolated env
  removed after explicit path guards.
- Final production invariants unchanged: 0.9.0 CLI/metadata/`pip show`;
  installed tree matches `baseline-sha256.txt`; `pipx_metadata.json` identical;
  config sha256/stat unchanged; NFS unchanged; worker service disabled/inactive;
  no active processes; queue counts unchanged; `batch_status.json` sha256/stat
  unchanged; shim/shebang unchanged; expected test reservation keys absent.
- Two earlier fail-fast harness attempts failed in local runner logic (ANSI
  color grep; dependency-filter regex) before the passing run; production was
  re-verified unchanged and failed isolated envs were removed after path guards.
  Their logs remain outside Git under
  `nomnom:BASE/evidence/nomnom-rehearsal-attempt{1,2}-failed-*`.

Set paths locally on Nomnom (record actual values):

Run §8.1–§8.4 in one Nomnom shell session so these variables remain set:

```bash
STAGE="${STAGE:-/tmp/opencode/nomnom-task046}"
NOMNOM_BASE="${NOMNOM_BASE:-$HOME/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0}"
OUT="$NOMNOM_BASE/evidence/nomnom-rehearsal"
BASE_DIR="$NOMNOM_BASE/rollback-nomnom"
PROD_REAL_HOME="$HOME"
PROD_VENV="$PROD_REAL_HOME/.local/share/pipx/venvs/local-transcribe"
PYDIR="$(find "$PROD_VENV/lib" -maxdepth 1 -mindepth 1 -type d -name 'python*' | head -1)"
PYVER="$(basename "$PYDIR")"
PROD_SITE="$PROD_VENV/lib/$PYVER/site-packages"
mkdir -p "$STAGE" "$BASE_DIR" "$OUT"
# Out-of-band copy (by operator, not production queue): put artifact files in $STAGE:
#   local_transcribe-0.10.0-py3-none-any.whl  sha256 b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6
#   local_transcribe-0.10.0.tar.gz           sha256 07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82
#   SHA256SUMS                               sha256 33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a
```

### 8.1 Verify artifacts and capture read-only precheck

```bash
cd "$STAGE"
test "$(sha256sum local_transcribe-0.10.0-py3-none-any.whl | awk '{print $1}')" = b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6
test "$(sha256sum local_transcribe-0.10.0.tar.gz | awk '{print $1}')" = 07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82
test "$(sha256sum SHA256SUMS | awk '{print $1}')" = 33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a
sha256sum -c SHA256SUMS
```

Capture read-only facts (do **not** run 0.9.0 `lt status` against the
production queue; it is a compatibility-write hazard in older versions):

```bash
{
  date -u +%Y-%m-%dT%H:%M:%SZ; hostname
  ~/.local/bin/lt version; pipx --version; python3 --version
  systemctl --user is-enabled local-transcribe-worker.service || true
  systemctl --user is-active local-transcribe-worker.service || true
  ps -eo pid,ppid,stat,cmd | grep -E 'local-transcribe|/lt |ref-api|refwatch' | grep -v grep || true
  systemctl --user list-timers --all --no-pager || true
  crontab -l || true
  findmnt -no TARGET,FSTYPE,OPTIONS /opt/md2 || true
  sha256sum ~/.config/local-transcribe/config.yaml
  "$PROD_VENV/bin/python" - <<'PY'
from pathlib import Path
import yaml
cfg = yaml.safe_load((Path.home() / '.config/local-transcribe/config.yaml').read_text()) or {}
q = cfg.get('queue', {}) or {}
print({'queue_path': q.get('path'), 'expected_uuid': q.get('expected_uuid'),
       'expected_nfs_version': q.get('expected_nfs_version'),
       'max_workers': q.get('max_workers')})
PY
  sha256sum /opt/md2/music/youtube/transcripts/batch_status.json 2>/dev/null || true
  for d in pending processing retry completed failed cancelled; do
    printf '%s=%s\n' "$d" "$(find "/opt/md2/music/youtube/transcripts/transcription-queue/$d" -maxdepth 1 -type f -name '*.json' 2>/dev/null | wc -l)"
  done
} > "$OUT/precheck.txt" 2>&1
```

Acceptance: `lt version` = 0.9.0; worker service `disabled` and `inactive`;
no active worker/ref-api/refwatch/timer/cron or manual producer writer; NFSv3
hard/TCP; config matches production path/UUID and `max_workers: 2`. Record a
read-only check for any `batch_status.json`/`lt status` consumer in Nomnom
config/scripts/units without running producer status commands. If any invariant
is wrong, STOP.

### 8.2 Capture 0.9.0 baseline and backup (mode-0600 config copy)

```bash
install -m 0600 "$PROD_REAL_HOME/.config/local-transcribe/config.yaml" "$BASE_DIR/config.yaml"
sha256sum "$BASE_DIR/config.yaml" > "$BASE_DIR/config.sha256"
tar -C "$PROD_SITE" -czf "$BASE_DIR/local_transcribe-0.9.0-installed-tree.tar.gz" \
  local_transcribe local_transcribe-0.9.0.dist-info
sha256sum "$BASE_DIR/local_transcribe-0.9.0-installed-tree.tar.gz" > "$BASE_DIR/installed-tree.sha256"
( cd "$PROD_SITE" && find local_transcribe local_transcribe-0.9.0.dist-info -type f -print0 \
  | sort -z | xargs -0 sha256sum ) > "$BASE_DIR/baseline-sha256.txt"
cp -a "$PROD_VENV/pipx_metadata.json" "$BASE_DIR/pipx_metadata.json"
readlink -f "$PROD_REAL_HOME/.local/bin/lt" > "$BASE_DIR/lt-shim-target.txt"
head -1 "$PROD_VENV/bin/lt" > "$BASE_DIR/lt-shebang.txt"
"$PROD_VENV/bin/python" -m pip freeze > "$BASE_DIR/freeze-0.9.0.txt"
"$PROD_VENV/bin/python" -m pip show local-transcribe > "$BASE_DIR/pipshow-0.9.0.txt"
( cd "$PROD_SITE" && sha256sum -c "$BASE_DIR/baseline-sha256.txt" ) > "$BASE_DIR/baseline-verify.txt"
```

Acceptance: backup tarball and `baseline-sha256.txt` exist under
`nomnom:BASE/rollback-nomnom/`; baseline verification passes; recorded
installed version is 0.9.0, Python 3.12.3/pipx; config copy is mode 0600 and
hash recorded; no production pipx/config/service/queue changed. This Nomnom
baseline is host-local and must not be copied from Aether/Minion.

### 8.3 Isolated upgrade 0.9.0 -> 0.10.0 -> 0.9.0 -> 0.10.0

Run entirely in an isolated environment and disposable local queue; do not
point `HOME`/`PIPX_HOME` or `--queue-dir` at production. Keep worker disabled:
do not invoke `lt worker`.

```bash
ISO="$(mktemp -d "${TMPDIR:-/tmp}/nomnom-task046-iso.XXXXXX")"
mkdir -p "$ISO"/{home,xdg-config,xdg-state,xdg-cache,tmp,runtime,pipx,bin,man}
chmod 700 "$ISO/runtime"
export REAL_HOME="$PROD_REAL_HOME"
export HOME="$ISO/home" XDG_CONFIG_HOME="$ISO/xdg-config" XDG_STATE_HOME="$ISO/xdg-state" \
  XDG_CACHE_HOME="$ISO/xdg-cache" TMPDIR="$ISO/tmp" XDG_RUNTIME_DIR="$ISO/runtime" \
  PIPX_HOME="$ISO/pipx" PIPX_BIN_DIR="$ISO/bin" PIPX_MAN_DIR="$ISO/man" \
  PIP_NO_INDEX=1 HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 NO_COLOR=1
VENV="$ISO/pipx/venvs/local-transcribe"
SITE="$VENV/lib/$PYVER/site-packages"
LT="$ISO/bin/lt"
cp -a "$REAL_HOME/.local/share/pipx/shared" "$ISO/pipx/shared"
python3 -m venv --without-pip "$VENV"
mkdir -p "$SITE"
cp -a "$PROD_SITE/." "$SITE/"
printf '%s\n' "$ISO/pipx/shared/lib/$PYVER/site-packages" > "$SITE/pipx_shared.pth"
rm -rf "$SITE/local_transcribe" "$SITE"/local_transcribe-*.dist-info
tar -xzf "$BASE_DIR/local_transcribe-0.9.0-installed-tree.tar.gz" -C "$SITE"
cat > "$VENV/bin/lt" <<EOF
#!$VENV/bin/python
import sys
from local_transcribe.cli import main
if __name__ == "__main__":
    sys.argv[0] = sys.argv[0].removesuffix(".exe")
    sys.exit(main())
EOF
chmod 0775 "$VENV/bin/lt"
cp -a "$BASE_DIR/pipx_metadata.json" "$VENV/pipx_metadata.json"
ln -sf "$VENV/bin/lt" "$LT"
( cd "$SITE" && sha256sum -c "$BASE_DIR/baseline-sha256.txt" )
"$LT" version  # expect 0.9.0
"$LT" queue init --queue-dir "$ISO/queue" > "$OUT/iso-090-init.txt" 2>&1
"$LT" queue add "https://youtu.be/ccccccccccc" --origin nomnom-local-rehearsal --queue-dir "$ISO/queue" > "$OUT/iso-090-add.txt" 2>&1
"$LT" queue stats --queue-dir "$ISO/queue" > "$OUT/iso-090-stats.txt" 2>&1
"$LT" queue list --queue-dir "$ISO/queue" > "$OUT/iso-090-list.txt" 2>&1
"$VENV/bin/python" -m pip freeze > "$OUT/iso-090-freeze.txt"
```

Upgrade isolated env to 0.10.0:

```bash
PIPX_HOME="$ISO/pipx" PIPX_BIN_DIR="$ISO/bin" pipx install --force \
  --pip-args="--no-deps --no-index" "$STAGE/local_transcribe-0.10.0-py3-none-any.whl" \
  > "$OUT/iso-upgrade-010.log" 2>&1
"$LT" version  # expect 0.10.0
"$LT" queue add "https://youtu.be/ddddddddddd" --origin nomnom-local-rehearsal --queue-dir "$ISO/queue" > "$OUT/iso-010-add.txt" 2>&1
"$LT" queue stats --queue-dir "$ISO/queue" > "$OUT/iso-010-stats.txt" 2>&1
"$LT" queue list --queue-dir "$ISO/queue" > "$OUT/iso-010-list.txt" 2>&1
"$LT" status --queue-dir "$ISO/queue" --output-dir "$ISO/out-010" > "$OUT/iso-010-status.txt" 2>&1
test ! -e "$ISO/out-010/batch_status.json"
"$VENV/bin/python" -m pip freeze > "$OUT/iso-010-freeze.txt"
```

Rollback isolated env to captured 0.9.0 tree (do not touch production env):

```bash
rm -rf "$SITE/local_transcribe" "$SITE"/local_transcribe-0.10.0.dist-info
tar -xzf "$BASE_DIR/local_transcribe-0.9.0-installed-tree.tar.gz" -C "$SITE"
cp -a "$BASE_DIR/pipx_metadata.json" "$VENV/pipx_metadata.json"
cat > "$VENV/bin/lt" <<EOF
#!$VENV/bin/python
import sys
from local_transcribe.cli import main
if __name__ == "__main__":
    sys.argv[0] = sys.argv[0].removesuffix(".exe")
    sys.exit(main())
EOF
chmod 0775 "$VENV/bin/lt"; ln -sf "$VENV/bin/lt" "$LT"
( cd "$SITE" && sha256sum -c "$BASE_DIR/baseline-sha256.txt" )
"$LT" version  # expect 0.9.0
"$LT" queue stats --queue-dir "$ISO/queue" > "$OUT/iso-090-rollback-stats.txt" 2>&1
"$LT" queue list --queue-dir "$ISO/queue" > "$OUT/iso-090-rollback-list.txt" 2>&1
"$LT" queue add "https://youtu.be/eeeeeeeeeee" --origin nomnom-local-rehearsal --queue-dir "$ISO/queue" > "$OUT/iso-090-rollback-add.txt" 2>&1
```

Re-upgrade isolated env to 0.10.0 and verify all test records readable:

```bash
PIPX_HOME="$ISO/pipx" PIPX_BIN_DIR="$ISO/bin" pipx install --force \
  --pip-args="--no-deps --no-index" "$STAGE/local_transcribe-0.10.0-py3-none-any.whl" \
  > "$OUT/iso-reupgrade-010.log" 2>&1
"$LT" version  # expect 0.10.0
"$LT" queue stats --queue-dir "$ISO/queue" > "$OUT/iso-010-final-stats.txt" 2>&1
"$LT" queue list --queue-dir "$ISO/queue" > "$OUT/iso-010-final-list.txt" 2>&1
"$LT" status --queue-dir "$ISO/queue" --output-dir "$ISO/out-010-final" > "$OUT/iso-010-final-status.txt" 2>&1
test ! -e "$ISO/out-010-final/batch_status.json"
```

Acceptance: isolated 0.9.0 -> 0.10.0 -> 0.9.0 -> 0.10.0 all exit 0;
captured-tree hash verification passes at both 0.9.0 stages; 0.10.0 reads
queue records created by 0.9.0 and 0.10.0, and rolled-back 0.9.0 reads 0.10.0
records; default 0.10.0 status writes no `batch_status.json`; dependencies
other than `local-transcribe` remain unchanged; no production worker/queue/
config touched.

### 8.4 Final production invariants and handoff

```bash
# Check production read-only with the real HOME/XDG paths, not the isolated ones:
env -u XDG_CONFIG_HOME -u XDG_STATE_HOME -u XDG_CACHE_HOME -u TMPDIR -u XDG_RUNTIME_DIR \
  -u PIPX_HOME -u PIPX_BIN_DIR -u PIPX_MAN_DIR \
  HOME="$REAL_HOME" XDG_RUNTIME_DIR="/run/user/$(id -u)" \
  DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" bash -c '
  "$0/.local/bin/lt" version
  sha256sum "$0/.config/local-transcribe/config.yaml"
  systemctl --user is-enabled local-transcribe-worker.service || true
  systemctl --user is-active local-transcribe-worker.service || true
  sha256sum /opt/md2/music/youtube/transcripts/batch_status.json 2>/dev/null || true
  grep -RIl -E "ccccccccccc|ddddddddddd|eeeeeeeeeee" \
    /opt/md2/music/youtube/transcripts/transcription-queue/{pending,processing,retry,completed,failed,cancelled} 2>/dev/null || true
' "$REAL_HOME"
( cd "$PROD_SITE" && sha256sum -c "$BASE_DIR/baseline-sha256.txt" ) > "$OUT/prod-baseline-final-verify.txt"
echo removed_iso="$ISO"
rm -rf "$ISO"
```

Acceptance/handoff to coordinator:

- Production `lt version` remains 0.9.0; pip metadata 0.9.0; installed tree
  still matches `baseline-sha256.txt`; config sha256 and `queue.max_workers: 2`
  unchanged; NFSv3 hard/TCP unchanged; worker service remains
  disabled/inactive; no active ref-api/refwatch/timer/cron; no rehearsal test
  keys/URLs in production queue.
- `nomnom:BASE/rollback-nomnom/` contains baseline tarball, `baseline-sha256.txt`,
  pipx metadata, mode-0600 config copy/hash, and `nomnom:BASE/evidence/nomnom-rehearsal/`
  contains sanitized precheck/versions/hashes/queue outputs.
- No production pipx/config/queue/service/mount/SSH changes were made, and no
  network packages were installed. Copy only sanitized summaries/hashes to the
  coordinator; raw host baseline copies stay outside Git (0600 config). If any
  step fails, stop with production unchanged and report the exact failure.
