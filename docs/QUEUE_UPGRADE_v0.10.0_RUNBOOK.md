# v0.10.0 production upgrade and rollback runbook (PROPOSED — NOT AUTHORIZED)

**Status: BLOCKED / NOT APPROVED FOR EXECUTION.** This document records the
procedure proven by isolated preflight rehearsals for Task 046
(`DEPLOY-PREFLIGHT-0100`). It is **not** authorization to change production.
The preflight is blocked on unverified host **Nomnom**; do not execute any
production step until the coordinator has cleared that blocker and opened a
separate, explicitly authorized change window.

- Candidate: `local_transcribe 0.10.0` from
  `910937e75fbe68ba6e8b638d983d7da1f931d001`
- Staging root on Minion:
  `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/`
- Runbook owner: coordinator-approved operator only
- No source change, version bump, merge, tag, publish, install, service change,
  queue write, or config change is part of this preflight.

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

Evidence in `BASE/`: `dist/`, `gate/`, `nfs-lab/`, `rehearsal-minion/`,
`rehearsal-aether/`, `rollback-minion-26/`, `rollback-aether/`, `evidence/`.
Raw protected config copies, large ROCm tarball, and raw strace remain outside
Git.

`BASE` means the staging root above. On Aether use the mirrored subset at the
same path; the 848 MiB ROCm tarball is host-local on Aether.

## 2. Topology and hard constraints

| Host | Current install | Role | Queue mount | Constraints |
|------|-----------------|------|-------------|-------------|
| `minion-26` | `lt 0.8.1` from `b3cf22ee5da337fab9dcd37fb97506f5beab012b`, Python 3.14.4 | Producer only (`ref-api.service` invokes external `~/.local/bin/lt queue add`); no local-transcribe worker unit | `/opt/md2` = `depot.draeician.com:/mnt/tank/md2` **NFSv4.2** (`vers=4.2,local_lock=none,hard,tcp`); config `expected_nfs_version: 3` | Producer commands work on NFSv4.2; `queue path`/worker/doctor mount validation report the expected NFS version mismatch. Do **not** start a worker on Minion, do not change mounts or `expected_nfs_version`. |
| `aether` | `lt 0.9.0` from `42d12b251db1f5aea004d3208dc6b9adabbf5713`, Python 3.13.7, injected ROCm | Worker; `local-transcribe-worker.service` (`lt worker run --standby`), slot 0, PID 4159715 at preflight | `/opt/md2` = `depot.draeician.com:/mnt/tank/md2` **NFSv3** (`vers=3,local_lock=none,hard,tcp`); config `max_workers: 2`, `expected_server`/`expected_export` set, `watch_legacy_pending: false` | Worker requires validated NFSv3. Preserve injected packages `ctranslate2 4.8.3`, `rocm-sdk-core 7.13.0a20260515`, `rocm-sdk-libraries-gfx1151 7.13.0a20260515`. |
| `nomnom` | **UNKNOWN** | **UNKNOWN — BLOCKED** | Not inspected | Must be verified read-only or explicitly cleared by coordinator before cutover. Stale `worker/slots/slot-1.lock` metadata names Nomnom PID 1434777 from 2026-11-20; lock is not held, but stale metadata is not proof of inactivity. |

Queue: `/opt/md2/music/youtube/transcripts/transcription-queue`, UUID
`8c6fc098-8cbe-41ae-9689-dd759797a582`. Queue `created_by: nomnom`. Never delete
lock files (`worker/worker.lock`, `worker/slots/*.lock`, `worker/claims/*.lock`);
they persist across release and are not deleted manually.

### Verified version constraints

- **No mixed-version producer writers.** Do not let an old and new `lt`
  producer write concurrently. Quiesce Minion producers before replacing `lt`
  and keep them quiesced through verification. Admin writes (`queue repair`,
  `import`, `force`) are forbidden during the window.
- **0.8.1 ↔ 0.9/0.10 worker exclusivity.** A 0.8.1 worker takes exclusive
  `worker/worker.lock`; 0.9/0.10 workers take a shared lock on that file plus
  exclusive per-slot locks. They cannot coexist. No 0.8.1 worker exists on
  Minion; Aether is already 0.9.0, so the worker upgrade is 0.9.0 -> 0.10.0
  (shared/slot compatible in isolated lab), but the worker still must be
  stopped and replaced under the change window rather than hot-reloaded.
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
  consumer was found on Minion or Aether; Nomnom is unknown. Do not regenerate
  `batch_status.json` unless a coordinator-approved consumer requires it, and
  then do so explicitly via `lt report` or `lt status --write-compat` after
  recording the prior sha256. Never run 0.8.1 `lt status`.
- **Configuration mismatch to decide, not silently fix:** Minion config lacks
  `queue.max_workers` (status there reports cap 1); Aether has `max_workers: 2`.
  Minion is producer-only so this is informational, but any config edit needs
  separate authorization and a fresh protected backup. Do not edit config
  during this procedure unless the approved change ticket explicitly includes
  it.

## 3. Entry gate (all must be true before any mutation)

1. **Nomnom cleared:** coordinator supplies read-only verification showing
   Nomnom has no active/queued worker, no producer, no mixed-version `lt`
   writer, and no unaccounted `batch_status.json` consumer (or an explicit
   attested scope decision). If this is not available: **STOP**.
2. **Separate change-window authorization** recorded for production pipx
   changes, `ref-api` quiesce, and Aether worker stop/start. No merge/tag/deploy
   is implied.
3. **Artifact hashes verified** in `BASE/dist/SHA256SUMS` and rollback baseline
   hashes/sizes match the table above; protected config baseline copies exist
   mode 0600.
4. **Host read-only prechecks** captured fresh in `BASE/evidence/cutover-<utc>/`:
   - Minion: `lt version` = 0.8.1 (never run status on production with 0.8.1);
     installed tree hashes match baseline; `ref-api.service` and
     `refwatch.service` states; config sha256 = `bc415d3a...`; mount facts;
     queue counts/state listing; `batch_status.json` sha256; no worker unit;
     no unknown `lt` writers.
   - Aether: `lt version` = 0.9.0; installed tree hashes match baseline; worker
     service state/PID/restarts; `lslocks`/holder evidence for
     `worker.lock` and `slot-0.lock`; injected ROCm package metadata and
     libhsa hash; config sha256 = `e4d37bcd...`; NFS mount fact (`vers=3` hard
     TCP local_lock=none); queue counts/state listing; `batch_status.json`
     sha256.
   - Queue is drained: pending 0, processing 0, retry 0, `worker/state.json`
     `current_execution_id: null`. If a retry becomes due, wait until the
     production worker completes it or the approved window explicitly
     accounts for it. Do not cancel/retry/purge production jobs.
   - No undiscovered producer process on Minion/Aether; Nomnom verified above.
5. **Abort immediately** if any precheck differs from expected, any NLM lock is
   held by an unexpected/mixed-version process, any unknown producer exists,
   or Nomnom remains unverified.

## 4. Cutover procedure (proposed; execute only after entry gate)

All commands are illustrative for the authorized operator. Use an isolated
`HOME` only where specified; never point rehearsal/disposable commands at the
production queue. Record before/after hashes and outputs under
`BASE/evidence/cutover-<utc>/` (outside Git). Keep existing lock files.

### Phase 0 — Reconfirm gate and capture baselines (read-only)

- Verify Nomnom clearance and change-window authorization.
- Re-run the read-only prechecks in §3; confirm queue idle and production
  worker holds only expected shared + slot-0 locks.
- Snapshot `batch_status.json` stat/sha256, queue directory counts/listing
  hash, worker state JSON, config sha256, installed file hashes, ROCm package
  metadata/libhsa hash.
- Check service states/restarts on Minion (`ref-api`, `refwatch`) and Aether
  (`local-transcribe-worker`). Abort on any unexpected state.

### Phase 1 — Quiesce producers (Minion)

- Stop new admissions at the approved service boundary (normally
  `ref-api.service`; do not touch `refwatch` unless the approved ticket says
  it also writes queue state — preflight found it is not a producer).
- Wait/confirm no running `lt queue add`/`lt transcribe`/`lt batch` writer and
  producer process; check open handles/lock-free waiting as applicable.
- Confirm queue remains pending 0/processing 0/retry 0 and worker current job
  becomes null. Do not enqueue/cancel/retry/repair/purge production jobs.
- Keep Minion producers stopped until Phase 4.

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

### Phase 3 — Upgrade Aether worker `lt` 0.9.0 -> 0.10.0

- Confirm Aether installed tree matches captured 0.9.0 baseline and injected
  ROCm metadata/libhsa hashes match the table.
- Stop `local-transcribe-worker.service` (only after Phase 1 and queue idle).
  Wait until inactive and verify the worker process exited and no NLM holder
  remains for `worker.lock`/`slot-0.lock` (locks released; lock files stay).
  If a job is processing, abort or wait for completion before stopping; never
  kill an active job absent approved incident handling.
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
  - Default status against production queue reports no compat write and
    `batch_status.json` sha unchanged.
- **Abort checkpoint A1:** if any verification fails, do not start the 0.10
  worker; roll back Aether tree (§5) while queue idle and worker stopped.
- Start `local-transcribe-worker.service` (authorized operator). Verify:
  - service active; PID recorded; no crash loop spike beyond baseline
    observation (`NRestarts=30` existed before; abort on new restart loop);
  - worker holds shared NLM lock on `worker/worker.lock` and exclusive lock on
    `worker/slots/slot-0.lock` (stale Nomnom slot-1 metadata remains; do not
    manually delete lock files);
  - `worker/state.json` consistent (aether, slot 0, active, queue UUID);
    status reports `Active workers: 1/1` with slot 0 host=aether;
  - monitor startup logs and first existing/pending job; do not create an
    unauthorized production test job.
- **Abort checkpoint A2:** on failed startup, lock anomaly, GPU error, or
  unexpected job failures, stop worker and execute rollback (§5).

### Phase 4 — Resume producers and verify end-to-end

- Restart/resume the Minion producer service only after Aether 0.10 worker is
  verified healthy and queue idle constraints are satisfied.
- Verify `ref-api.service` active with unchanged environment/config; ref-api
  venv still has no `local_transcribe` import (uses external `lt`); no
  stale/mixed-version `lt` process running from an old path.
- Verify queue counts are sane, worker state updates, and `batch_status.json`
  remains unchanged unless explicitly updated under approval. If a consumer
  requires an update, use the newly installed 0.10 `lt status --write-compat`
  or `lt report` with before/after hash recorded; never run 0.8.1 status.
- Do not enqueue a production test URL unless the change ticket separately
  authorizes it and records the expected cleanup.
- Capture final host snapshots/hashes into `BASE/evidence/cutover-<utc>/`.
  Keep raw protected config copies and large files outside Git.

## 5. Rollback procedure

Rollback triggers include: any abort checkpoint failure, Aether worker/GPU
failure under 0.10, unexpected lock/mixed-version state, queue corruption
symptoms, or coordinator decision. Rollback restores the **captured installed
trees**, not rebuilt same-version wheels. Never delete lock files or manually
edit queue records.

### Rollback order

1. **Re-quiesce Minion producers** (stop/keep stopped `ref-api.service`; verify
   no new `lt` writer). Confirm queue processing/pending/retry state and current
   worker behavior; do not purge/cancel jobs.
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
   runtime healthy via isolated smoke or startup logs. Confirm 0.9.0 handles
   any pending/retry records left by 0.10 (0.9.0 understands slot/claim/lease
   fields per preflight review); monitor recovery behavior.
5. **Restore Minion 0.8.1 tree** while producers are still stopped: remove
   0.10 package/dist-info, extract captured
   `BASE/rollback-minion-26/local_transcribe-0.8.1-installed-tree.tar.gz`,
   restore metadata/shim; verify `sha256sum -c baseline-sha256.txt`,
   `lt version` -> 0.8.1, pip metadata 0.8.1, config sha256 `bc415d3a...`.
   Do not run 0.8.1 `lt status` on production (it writes `batch_status.json`).
6. **Resume Minion producers** only after worker 0.9.0 and producer 0.8.1 are
   verified; confirm `ref-api.service` active and no mixed-version processes.
7. Verify `batch_status.json` still matches its recorded baseline unless an
   approved rollback action explicitly changes it; record final counts,
   hashes, and any interrupted/retry jobs in `BASE/evidence/rollback-<utc>/`.
   Notify coordinator; do not retry/repair/purge production records without
   separate authorization.

### Rollback of partial/failed cutover states

- If cutover aborts before Minion producer change (Phase 1/2), only resume
  producers once any partial install is verified unchanged/rolled back.
- If Aether install succeeded but worker never started, rollback step 3 is
  still required if aborting 0.10.
- If rollback itself is blocked by unknown locks/producers (for example Nomnom
  reappears), stop and escalate with hosts in the safest documented state; do
  not delete locks or force-kill unless an explicit incident procedure
  authorizes it.

## 6. Post-cutover / post-rollback verification and handoff

Record in `BASE/evidence/cutover-<utc>/` or `rollback-<utc>/` (sanitized
summaries only in Git if needed):

- Nomnom clearance evidence and authorization reference.
- Before/after `lt version` + installed metadata/package hashes on both hosts.
- Config hashes, mount facts, NFS validation result, lock holder evidence.
- Aether ROCm package metadata/libhsa hash and isolated GPU smoke result.
- Queue counts/listing hashes; worker state; `batch_status.json` stat/sha256.
- Service states/PIDs/restarts; any jobs recovered/retried and outcomes.
- Confirmation that no lock files were deleted, no production records were
  manually edited, no mixed-version writers ran, and no unapproved
  config/mount/NFS/ROCm/package changes occurred.

## 7. Residual constraints and coordinator decisions

- **Nomnom blocker:** remains unverified until coordinator provides read-only
  verification or an explicit scope decision. Keep task `wip/` and local-only
  WIP marker; do not move to `review/` or execute this runbook.
- **Minion NFSv4.2 producer-only:** accepted in principle from prior task 043;
  keep `expected_nfs_version: 3` as worker-role guard; producer commands work
  on NFSv4.2 lab queue; do not start worker there or alter mounts/config.
  `queue path` shows NFS version mismatch by design on Minion.
- **Config `max_workers` mismatch:** Minion config lacks `max_workers`; Aether
  config has 2. Status on Minion (using its config) reports cap 1; no change
  proposed during cutover without separate authorization.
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
