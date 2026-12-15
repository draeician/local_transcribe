# Task 046 — Production upgrade preflight for local_transcribe 0.10.0

| Field | Value |
|-------|-------|
| **Task ID** | `DEPLOY-PREFLIGHT-0100` |
| **Status** | `done` — coordinator approved preflight for merge on 2026-12-15; merged into `main`; production execution not authorized |
| **Branch** | `chore/preflight-v0.10.0` |
| **Base** | `origin/main` @ `910937e75fbe68ba6e8b638d983d7da1f931d001` |
| **Candidate** | `0.10.0` from `910937e75fbe68ba6e8b638d983d7da1f931d001` |
| **Type** | `chore` (deployment preflight / sanitized evidence / runbooks only) |
| **Owner** | OpenCode — ArliAI DeepSeek |
| **Coordinator host** | `minion-26` |
| **Claimed** | 2026-12-15 |
| **Authorization** | Preflight, artifact staging, read-only production inspection, and isolated upgrade/rollback rehearsals only |
| **Artifact staging root** | `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0` (Minion; mirrored subset on Aether and Nomnom) |
| **Runbook** | `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` (preflight approved; **production execution not authorized**) |
| **Decision Journal** | `docs/QUEUE_DESIGN_DECISIONS.md` §28 (historical blocker), §29 (inventory/rollback follow-up), §30 (Nomnom rehearsal PASS) |

## Verdict

**Preflight is complete, coordinator-approved, and closed; production cutover
is not approved or authorized.** Drae supplied the operator-verified Nomnom
inventory on 2026-12-15:
Nomnom is a **0.9.0 manual producer only**, Python 3.12.3/pipx, ref-cli
installed, **no running worker**, `local-transcribe-worker.service`
**disabled**, no active ref-api/refwatch, no transcription timer/cron, NFSv3
hard/TCP, correct production queue path/UUID, and `queue.max_workers: 2`;
Aether is the sole active production transcription worker. Nomnom is included
in the proposed 0.10.0 upgrade as a **manual producer only** with its worker
kept disabled.

All executable technical gates on Minion/Aether and in disposable queues passed,
including the rollback-compatibility rehearsal, and Aether's restart history has
been investigated. On 2026-12-15 the delegated Nomnom-local runbook §8 rehearsal
also passed locally on Nomnom: artifacts verified, read-only precheck matched all
invariants, the 0.9.0 baseline tree/config was captured mode 0600 outside Git,
the isolated disposable-queue 0.9.0 -> 0.10.0 -> 0.9.0 -> 0.10.0 pipx rehearsal
passed with hash/metadata/dependency/status/compat checks, and final production
invariants were unchanged. Task 046 therefore moves from `wip/` to `review/` for
coordinator verification. Production cutover still requires a separate explicit
authorized change window. No production change, merge, tag, release, publish,
worker restart, configuration edit, or production pipx replacement was
performed.

## Scope and non-actions

In scope: read-only production discovery on Minion-26 and Aether; acceptance of
operator-supplied Nomnom read-only inventory (no SSH/config changes);
version-transition review 0.8.1/0.9.0 -> 0.10.0; compatibility-consumer
discovery; candidate build and staging from exact commit
`910937e75fbe68ba6e8b638d983d7da1f931d001`; fresh host-specific rollback
baselines; isolated Minion upgrade/rollback/re-upgrade rehearsal; isolated
Aether ROCm upgrade/rollback/re-upgrade rehearsal; real NFSv3 and cross-host
queue-transition laboratory; Minion NFSv4.2 producer laboratory; candidate
0.10 default `lt status` production-queue read-only timing; rollback
compatibility rehearsal with 0.10-created records, restored 0.9.0 worker, and
0.8.1/0.9.0 producers; read-only Aether service restart investigation; full
isolated verification gate; cutover/rollback runbooks including the
Nomnom-local procedure; sanitized evidence and documentation audit.

Non-actions performed: no application source change, version bump, merge to
`main`, tag, publish, release, deployment, service stop/start/restart, worker
creation, concurrency increase, production pipx install/config change, NFS or
ROCm/system change, production queue enqueue/cancel/retry/repair/purge, lock
file deletion, `batch_status.json` regeneration, reboot, or Deno/system package
installation. No installed 0.8.1 `lt status` was run against the production
queue (it auto-writes `batch_status.json`).

## Nomnom discovery resolution and local procedure

**Historical blocker (2026-12-15, preserved as evidence).** Direct SSH from
both Minion and Aether returned
`draeician@nomnom: Permission denied (publickey,password).` (exit 255). Minion
DNS resolved `nomnom` -> `192.168.22.50` (`nomnom.draeician.com`) and Tailscale
listed `100.69.237.110 nomnom draeician@ linux`; `~/.ssh/config` on Minion had
only an `aether` alias. No SSH configuration, keys, or host services were
changed. The stale production `slot-1.lock` metadata named Nomnom PID 1434777
from 2026-11-20 but was not lock-held.

**Operator-supplied inventory accepted (Drae, 2026-12-15).** Nomnom was
inspected locally by the operator:

- `local-transcribe` **0.9.0** under pipx; Python **3.12.3**; pipx; ref-cli
  installed.
- **Manual producer only**: no running transcription worker;
  `local-transcribe-worker.service` **disabled**; no active ref-api/refwatch;
  no transcription timer/cron.
- Filesystem: `/opt/md2` NFSv3 hard/TCP; production queue path
  `/opt/md2/music/youtube/transcripts/transcription-queue`; UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582`; config `queue.max_workers: 2`.
- Aether is the sole active production transcription worker.

**Resolution and current state.** Nomnom is no longer an unresolved discovery
blocker; it is cleared for the proposed 0.10.0 upgrade as a **manual producer
only**, with its worker staying disabled. The delegated local OpenCode agent
executed `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` §8 locally on Nomnom on
2026-12-15 and it **PASSED** (see Nomnom-local §8 rehearsal section below).
Task 046 moves to `review/` with sanitized evidence for coordinator
verification; production cutover remains unapproved and requires a separate
authorized change window. Do not modify SSH keys/config or start/enable the
Nomnom worker from this task.

## Host inventory and read-only findings

All times UTC; production queue is live and changes during observation.

| Host | OS / kernel | Python / pipx | Installed `lt` | Role / service | Queue mount | Config facts |
|------|-------------|---------------|----------------|----------------|-------------|--------------|
| `minion-26` | Ubuntu 26.04.1; `7.0.0-48-generic` | 3.14.4 / 1.8.0 | **0.8.1** from VCS `b3cf22ee5da337fab9dcd37fb97506f5beab012b`; 52 frozen packages | `ref-api.service` active PID 2188 (ref 1.6.12b1.dev157+gce7329976; venv has no `local_transcribe`); `refwatch.service` active PID 2176 (not producer); `local-transcribe-worker.service` not-found; no crontab/producer timer | `/opt/md2` = depot.draeician.com:/mnt/tank/md2 **NFSv4.2** (`vers=4.2,local_lock=none,hard,tcp`) | `queue.path` production path, `expected_uuid` `8c6fc098-8cbe-41ae-9689-dd759797a582`, `expected_nfs_version: 3`, no `max_workers` key |
| `aether` | Ubuntu 25.10; `6.17.0-41-generic` | 3.13.7 / 1.7.1 | **0.9.0** from VCS `42d12b251db1f5aea004d3208dc6b9adabbf5713`; 50 frozen packages | `local-transcribe-worker.service` active enabled PID 4159715, `--standby`, `NRestarts=30`; holds FLOCK local runtime + POSIX READ `worker/worker.lock` + POSIX WRITE `worker/slots/slot-0.lock`; no ref services/crontab/producer timer | `/opt/md2` = depot.draeician.com:/mnt/tank/md2 **NFSv3** (`vers=3,local_lock=none,hard,tcp`) | `queue.max_workers: 2`, production path/UUID, `expected_nfs_version: 3`, `expected_server: depot.draeician.com`, `expected_export: /mnt/tank/md2`, `watch_legacy_pending: false` |
| `nomnom` | operator inventory + local §8 precheck: Python 3.12.3 / pipx 1.4.3 | 3.12.3 / 1.4.3 | **0.9.0** under pipx; ref-cli installed; baseline tree captured locally (`a131dd5e...`, mode-0600 config copy) | **Manual producer only**; no running worker; `local-transcribe-worker.service` **disabled**; no active ref-api/refwatch; no transcription timer/cron | `/opt/md2` **NFSv3 hard/TCP**; correct production queue path/UUID | `queue.max_workers: 2`; operator inventory verified locally; artifact verification/backup/isolated §8 rehearsal **PASS** on local Nomnom 2026-12-15 |

### Minion production/config/consumer facts

- `lt` shim `~/.local/bin/lt` -> `~/.local/share/pipx/venvs/local-transcribe/bin/lt`;
  shebang uses the venv Python 3.14; installed package metadata `0.8.1`;
  provenance verified against installed file hashes: 43/43 `.py` files match
  `b3cf22ee5da337fab9dcd37fb97506f5beab012b`, 0 mismatches.
- Config protected copy captured mode 0600 in the artifact baseline
  (`config.yaml` sha256 `bc415d3a99e39e42254aa942be1a857ae7e6e80a202a2c98ab0bca96daa22ab0`);
  sanitized content is path + UUID + `expected_nfs_version: 3` only.
- `ref-api.env` nonsecret values:
  `REF_YOUTUBE_TRANSCRIPT_MODE=local_only`,
  `REF_LOCAL_TRANSCRIBE_LT=/home/draeician/.local/bin/lt`,
  `REF_LOCAL_TRANSCRIBE_QUEUE_DIR=/opt/md2/music/youtube/transcripts/transcription-queue`,
  `REF_LOCAL_TRANSCRIBE_QUEUE_UUID=8c6fc098-8cbe-41ae-9689-dd759797a582`,
  `REF_TRANSCRIPT_RECONCILE_ENABLED=true`.
- `ref` config `local_transcribe_*` fields are `null`; the ref-api venv cannot
  import `local_transcribe`, so its producer path invokes the external `lt queue
  add --queue-dir ...` fallback.
- Consumer scan found no accessible consumer of `batch_status.json` or
  `lt status` in config, systemd units, shell startup, ref/refwatch, or home
  scripts. `batch_status.json` exists, 3,740,814 bytes, mode 0664, mtime
  `2026-12-11 10:37:44.690834657 +0000`, sha256
  `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`;
  unchanged before/after the candidate status measurement. No consumer found on
  Aether either; Nomnom operator inventory reports ref-cli installed but no
  active ref-api/refwatch or transcription timer/cron; its local §8 procedure
  records a read-only consumer check.

### Aether production/GPU/consumer facts

- GPU: AMD RYZEN AI MAX+ 395 / Radeon 8060S gfx1151; `/opt/rocm-7.2.0`;
  `gpu_runtime_status (True, '')`; `gpu_backend amd-rocm`; auto device
  `('cuda', 'float16')`; `/dev/kfd`, `/dev/dri/renderD128` present.
- Injected packages in production venv: `ctranslate2 4.8.3` (direct URL cache
  wheel sha256 `f4790b7c10e668619f9ba138b6f26cdba5736c8d810628d37d76b567de3b7a2d`),
  `rocm-sdk-core 7.13.0a20260515`, `rocm-sdk-libraries-gfx1151 7.13.0a20260515`;
  `_rocm_sdk_core/lib/libhsa-runtime64.so.1` sha256
  `97fbbeda0548d6b15b15956056a1fc4b3593acc5d3cbe15874225b0520aff2a5`;
  ROCm cache zip sha256
  `132eda022faed55e4d1a7093f15a9dd9d4bcdf26bd72471ec1c984bada9a3d3f`.
- Installed provenance verified: 44/44 `.py` files match commit
  `42d12b251db1f5aea004d3208dc6b9adabbf5713`, 0 mismatches.
- Protected config copy captured mode 0600, sha256
  `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`;
  unchanged after rehearsals. No ref/refwatch services or configs; no crontab
  or producer timer; no accessible `batch_status.json`/`lt status` consumer.

### Production queue snapshot (read-only)

- Path `/opt/md2/music/youtube/transcripts/transcription-queue`, UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582`, `created_by: nomnom`, created
  `2026-07-30T20:54:34-05:00`.
- At initial baseline snapshots: pending 0, processing `*.json` 0 (one hidden
  stale 0-byte `.9e27...tmp.nomnom...` file), retry 0, completed 9632, failed
  258, cancelled 1816, keys 13510. During the observation window the live
  production worker independently processed its pre-existing retry job
  `07514ccb-7693-4713-8141-4a524be172e4` (temporary_forbidden retry later
  completed), bringing completed to 9634; final snapshot keys 13512. No
  preflight test URL/key (`aaaaaaaaaaa`, `bbbbbbbbbbb`, `ccccccccccc`,
  `cross000001/2`, `nfs4Producer1`) was found in production.
- `worker/state.json` at snapshots: `worker_id=aether-4159715`, hostname
  `aether`, pid 4159715, queue UUID matching, `active: true`, `slot: 0`,
  `current_execution_id: null`; heartbeat may lag while idle. `slot-1.lock`
  contains stale Nomnom metadata but is not lock-held.
- Aether worker process commands/state were inspected read-only only; it was
  never stopped/restarted by this task.

### Aether worker restart history — investigated (read-only)

Evidence mirrored to Minion under `BASE/evidence/` (source on Aether outside
Git): `aether-worker-restarts.txt` (sha256 `c71b3b9c...`),
`aether-worker-restarts-summary.txt` (sha256 `0f49564a...`), and
`aether-worker-restarts-components.txt` (sha256 `76a43960...`).

- Current service state: active PID **4159715** since `2026-12-14 22:24:44
  UTC` (`state.json` started `22:24:45`), `ActiveExitTimestamp=2026-12-14
  22:24:34 UTC`, `Result=success`, `Restart=on-failure`, `RestartUSec=10s`,
  `InvocationID=98fa0c3c84db41869495402711a27477`, `NRestarts=30`. No new
  restart occurred during the subsequent ~8 hours of observation.
- Journal covers `2026-10-19T22:04:01Z` through `2026-12-15T01:06:00Z`
  (19,425 lines). Full-history failure counts: **74 exit-code**, **37 oom-kill**
  (`status=9/KILL`), **36 core-dump** (`status=6/ABRT`). Restart counter events
  include older manager stretches/reset counters and current manager PID 2659
  counters 1..14 (Oct 28-Nov 10), then reset and counters 1..30 ending at
  `2026-12-14T22:24:44Z`; `NRestarts=30` matches the last counter.
- Current period since Dec 14 22:24:44 has 91 journal lines and 3 yt-dlp 403
  job failures (not service restarts). Recent pre-restart history includes
  recurring ROCm/HIP **Memory Fault Error** in `thrust::...__parallel_for`
  `__fill` kernels followed by `CUDA failed with error an illegal memory access
  was encountered` or `hipErrorIllegalAddress` and SIGABRT (core-dumps Dec 7,
  Dec 11, and Dec 14 at 17:09/20:20/22:24); older failures include OOM kills
  with ~25-26 GiB memory/swap peaks and exit-code failures.
- **Do not claim historical stability.** `NRestarts=30` is a historical count
  including ROCm ABRT/OOM/exit failures, not evidence of long-term stability.
  The proposed cutover records the pre-existing baseline and monitors for new
  restarts/crash loops; any new ROCm ABRT/OOM after upgrade is an incident, not
  presumed upgrade-caused or upgrade-fixed. No service restart/change was made
  by this preflight.

## Candidate artifact — PASS

Built from a clean `git archive` of
`910937e75fbe68ba6e8b638d983d7da1f931d001` on Minion using offline existing
tools (`uv 0.13.5`, no network installs), staged in `BASE/dist/` and verified
on Aether.

| Item | Value |
|------|-------|
| Wheel | `local_transcribe-0.10.0-py3-none-any.whl` |
| Wheel SHA256 | `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6` |
| Sdist | `local_transcribe-0.10.0.tar.gz` |
| Sdist SHA256 | `07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82` |
| Manifest | `BASE/dist/MANIFEST.txt` sha256 `e42ffd847c9cbfbd631d626a0f7dbe79d7199ff8266670e28057e6e5fb1469a5` |
| Checksums | `BASE/dist/SHA256SUMS` sha256 `33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a` |
| Contents | 49 wheel entries; all 44 wheel `.py` files match commit `910937e` byte-for-byte; entry point `lt = local_transcribe.cli:main`; metadata Version `0.10.0` |
| Dependencies | Unchanged between `pyproject.toml` at 0.8.1/0.9.0 and 0.10.0 (only version changes); `--no-deps --no-index` rehearsals preserve existing dependency sets |

## Fresh rollback baselines — captured

Stored outside Git under `BASE/rollback-minion-26/` and
`BASE/rollback-aether/`; protected config copies are mode 0600. Small baseline
files are mirrored to Minion; the 848 MiB Aether ROCm tree tarball is host-local
on Aether only.

| Host / artifact | SHA256 / facts |
|-----------------|----------------|
| Minion captured 0.8.1 installed tree `local_transcribe-0.8.1-installed-tree.tar.gz` | `d4ef974bbe7952c41007f8a25a1db6343d32ea2149a38aac77c88d597a533aaf`; source hash manifest 43 files; dist-info manifest; `baseline-sha256.txt` verification passed in rehearsal |
| Minion config snapshot/raw `config.yaml` | sha256 `bc415d3a99e39e42254aa942be1a857ae7e6e80a202a2c98ab0bca96daa22ab0`, mode 0600 copy |
| Minion baseline records | host/disk/mount, config summary/sha/mode, install metadata/direct_url/entry points, pipx metadata, freeze/list, interpreter, perms/shim/shebang, package+dist-info hashes, ref integration, services/timers/crontab, queue read-only snapshot, consumer scan |
| Aether captured 0.9.0 installed tree `local_transcribe-0.9.0-installed-tree.tar.gz` | `00b715efe3a72a06c09b11e5301ea7bf9552dce531bc7b300266973d995f5b70`; source hash manifest 44 files; dist-info manifest; `baseline-sha256.txt` verification passed in rehearsal |
| Aether ROCm installed trees `rocm-sdk-installed-trees-7.13.0a20260515.tar.zst` | `a250a5b881a203a0792f402ad7fc907fd78f144bba524946e1aed2045723d621`; ~848 MiB, host-local only; full file list/sha256 captured |
| Aether config snapshot/raw `config.yaml` | sha256 `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`, mode 0600 copy |
| Aether injected package evidence | `ctranslate2 4.8.3` metadata/direct_url/wheel hashes; `rocm-sdk-core`/`libraries` metadata/wheel hashes; `_rocm_sdk_*` file list+hashes; libhsa/runtime library hashes; ROCm cache list+hashes; GPU/service/queue/consumer baseline |

## Isolated verification gate — PASS

Clean `git archive 910937e` tree `/tmp/opencode/task046/gate-src`; isolated
`HOME`/`XDG_*`/`TMPDIR`; Python 3.14.4; pytest 9.2.0; canonical Ruff 0.17.6
(cached binary `~/.cache/uv/archive-v0/AgNpVTucKUYG49sv/bin/ruff`; the repo
`.venv/bin/ruff` 0.15.16 is older and spuriously reports 4 E402 checks);
`uv 0.13.5`; `NO_COLOR=1` for full pytest.

| Gate | Command | Result |
|------|---------|--------|
| Targeted status tests | `pytest -q tests/test_status_fast.py tests/test_cli_batch_queue.py` | **34 passed** (exit 0) |
| Full suite | `pytest -q` | **413 passed, 12 skipped** (exit 0) |
| Ruff canonical | `ruff check --config pyproject.toml src tests` | **All checks passed!** (exit 0) |
| Syntax | `python -m compileall -q src tests` | exit 0 |
| Build | `uv build --offline` | wheel + sdist 0.10.0 (exit 0) |
| Evidence | `BASE/gate/{environment.txt,targeted-status.log,full-pytest.log,ruff.log,compileall.log,build.log,build/}` | retained outside Git |

## Real NFSv3 / cross-host transition laboratory — PASS

Both hosts mount the same disposable root
`/opt/md1/git/tmp/local-transcribe-queue-lab/task046-20261215T005142Z-7a175420`
via `media.draeician.com:/mnt/tank/md1` NFSv3 (`vers=3,local_lock=none,hard,tcp`);
mount validation (`validate_queue_mount(validate_nfs=True, require_statd=True)`)
passed on both hosts with candidate 0.10. Query paths were never production.

### Minion pytest NFS lab

`pytest -q -m nfs tests/test_nfs_integration.py` with `LT_NFS_QUEUE_DIR` set to
the disposable lab root: **11 passed** (exit 0). Evidence:
`BASE/nfs-lab/{environment.txt,pytest-minion.log}`.

### Cross-host NFSv3 lock, slot, claim, lease and recovery lab

Executed with Minion installed 0.8.1, Minion candidate 0.10.0, Aether installed
0.9.0, Aether candidate 0.10.0 against fresh disposable queues under the lab
root. Evidence: `BASE/nfs-lab/cross-host-transitions.txt` (sha256
`84d6c58977024660df47cb1d53914123f9f77eaf519fcc0485468ab3e4177d7e`).

| Scenario | Observed proof |
|----------|----------------|
| 0.8.1 exclusive vs 0.9/0.10 shared | Minion 0.8.1 exclusive on `worker/worker.lock` made Aether 0.10 exclusive/shared and Aether 0.9 shared/exclusive all `BUSY`; after release Aether 0.10 shared and exclusive succeeded. Error for shared: `Pre-upgrade worker holds worker/worker.lock exclusively...` |
| Shared multi-worker compatibility | Aether 0.10 shared + Minion 0.10 shared held concurrently; Aether 0.9 shared also succeeded; Minion 0.8.1 exclusive and Aether 0.9 exclusive were `BUSY`; after release Minion 0.8.1 exclusive succeeded. Aether 0.9 shared alone also blocked Minion 0.8.1 exclusive. |
| Multi-slot 0.9/0.10 | Aether 0.9 held slot 0 and Aether 0.10 held slot 1 on the same queue; Minion 0.10 `slot-try` 0 and 1 were `BUSY`, slot 2 free; inspect on both hosts reported `legacy_lock: shared`, `Active workers: 2/2`, slot 0 aether pid 4177537 (0.9), slot 1 aether pid 4177624 (0.10); additional Aether 0.10 worker slot-0 attempt `BUSY_SLOT`; after release inspect reported `free`/active none while lock files remained. |
| Claim contention/abandoned claim | Minion 0.10 claimed e1 with `lease_seconds=0.001`, holding per-job NLM claim lock; Aether 0.10 `try-claim` was `BUSY`, `abandoned-try` `BUSY`, `recover_processing` returned 0 both before and after lease expiry while holder alive and left processing record intact. After SIGKILL of holder, Aether recovery returned 1 and moved e1 to `retry` with `worker_interrupted`, `retryable=true`, attempts 1/max 3, `claim_token=null`, `lease_expires_at=null`; `promote_retries` moved it to `pending` (fresh read confirmed). |
| Max-attempts recovery | Aether 0.10 claimed e2 (`max_attempts=1`) on slot 1; Minion `try-claim` `BUSY`; Minion recovery 0 while held; after Aether holder SIGKILL, Minion recovery returned 1 -> `failed`, error `worker_interrupted` / "max attempts exceeded (1/1)", `retryable=false`, attempts 1/max 1, token/lease null; promote returned 0. Claim lock files for e1/e2 remained present and were never manually deleted. |

## Minion isolated peer upgrade/rollback rehearsal — PASS

Disposable `PIPX_HOME`/`PIPX_BIN_DIR`/`HOME`/`XDG_*`/`TMPDIR`; disposable
queue; offline dependency seed from existing host venv (no network); no
production pipx/config/queue touched. Evidence:
`BASE/rehearsal-minion/` (`rehearsal.log`, per-stage versions/pipshow/freeze,
hash verification files, CLI outputs, `ref-cli-producer-010.txt`).

| Stage | Observed |
|-------|----------|
| 1. Captured 0.8.1 baseline | Restored captured installed tree into fresh isolated venv; `sha256sum -c baseline-sha256.txt` passed (`baseline_hash_exit=0`); `lt version` 0.8.1; `pip show` Version 0.8.1; `queue init`, `queue add`, `queue list`, `queue stats`, `queue path` exit 0. |
| 2. Upgrade to 0.10.0 | `pipx install --force --pip-args="--no-deps --no-index" wheel` exit 0 into existing isolated venv; `lt version` 0.10.0; `pip show` Version 0.10.0; `queue add/list/stats` exit 0; default `lt status` exit 0 and wrote **no** `batch_status.json`; `--validate` exit 0; `--write-compat` wrote `batch_status.json`; `--no-write-compat` exit 0. |
| 2b. ref-cli producer integration | Real `ref-api` venv Python with isolated HOME/config and `REF_LOCAL_TRANSCRIBE_LT` pointing at the isolated 0.10 `lt`: `add_url_to_pending_file("https://youtu.be/ccccccccccc")` returned `action="enqueued"`, `source_key="youtube:ccccccccccc"`, execution `f91bfe35-5240-47e0-900b-c3d782b20bd3`; disposable pending/key records contained the source. |
| 3. Rollback to captured 0.8.1 | Removed 0.10 package/dist-info, extracted captured 0.8.1 tree, restored `pipx_metadata.json` and shim; `sha256sum -c baseline-sha256.txt` passed (`rollback_hash_exit=0`); `lt version` 0.8.1; `pip show` Version 0.8.1; `queue stats/list` exit 0. |
| 4. Re-upgrade to 0.10.0 | `pipx install --force` wheel exit 0; `lt version` 0.10.0; `pip show` Version 0.10.0; `queue stats` and default `status` exit 0. |

## Aether isolated ROCm upgrade/rollback rehearsal — PASS

Disposable `PIPX_HOME`/`PIPX_BIN_DIR`/`HOME`/`XDG_*`/`TMPDIR`; isolated venv
seeded by read-only copy of production site-packages (preserving injected ROCm
packages and existing dependency set), then captured 0.9.0 baseline tree
restored; flat local `faster-whisper-tiny` model copied from HF snapshot
(`cp -L` to avoid Xet symlink issue); `speech.wav` 7.062 s copied from prior
rehearsal evidence; offline; no production queue/config/pipx/worker touched.
Evidence: `BASE/rehearsal-aether/`.

| Stage | Observed |
|-------|----------|
| 1. Captured 0.9.0 baseline | `sha256sum -c baseline-sha256.txt` passed (`baseline_hash_exit=0`); `lt version` 0.9.0; pip freeze retained all production deps; `pip show` local-transcribe 0.9.0, ctranslate2 4.8.3, rocm-sdk-core/gfx1151 7.13.0a20260515; `_rocm_sdk_core/lib/libhsa-runtime64.so.1` sha256 `97fbbeda...`; `queue init/add` exit 0; GPU verify exit 0: `gpu_runtime_ok=true`, `gpu_backend=amd-rocm`, `gpu_backend_after_inference=amd-rocm`, `cuda_device_count=1`, transcript non-empty (`This is a local transcription rehearsal on AF or using the ROC M build-up CTRA and SLA-T2.`), audio 7.062 s. |
| 2. Upgrade to 0.10.0 | `pipx install --force --pip-args="--no-deps --no-index" wheel` exit 0; `lt version` 0.10.0; freeze unchanged; ROCm packages/libhsa hash unchanged; `queue add/stats/status` exit 0 and default status wrote no compat file; GPU verify exit 0 with identical backend/transcript result. |
| 3. Rollback to captured 0.9.0 | Removed 0.10 package/dist-info, extracted captured 0.9.0 tree, restored metadata/shim; `sha256sum -c baseline-sha256.txt` passed (`rollback_hash_exit=0`); version 0.9.0; ROCm packages/libhsa hash unchanged; GPU verify exit 0 with `amd-rocm` and non-empty transcript. |
| 4. Re-upgrade to 0.10.0 | `pipx install --force` wheel exit 0; version 0.10.0; ROCm packages/libhsa hash unchanged; GPU verify exit 0 with `amd-rocm` and non-empty transcript. |
| Production safety gates | Before each GPU verify, a read-only gate waited until pending=0, processing=0, worker `current_execution_id=null`, and no retry due within 20 s (or waited past due retry). During the first observation the pre-existing production retry `07514ccb...` was picked up and completed by Aether PID 4159715; verify stages ran only after safe windows. After rehearsal Aether still reports installed `lt 0.9.0`, config hash `e4d37bcd...`, worker active PID 4159715, production `ctranslate2 4.8.3`, `libhsa` hash `97fbbeda...`; test keys/sources absent from production queue. |

## Minion NFSv4.2 producer laboratory — PASS with documented constraint

Disposable queue
`/opt/md2/git/tmp/local-transcribe-queue-lab/task046-nfsv42-20261215T010218Z-b829f039`
on Minion's NFSv4.2 mount; never production; isolated HOME/XDG. Candidate 0.10
from clean tree. Evidence: `BASE/nfs-lab/nfsv42-producer.txt` (sha256
`77edd799c4df089a8bdeb06b2ace735c4f8d25400256578584591a4be70598a9`).

Observed: `queue init`, `queue add`, `queue stats`, `queue list`, default
`status` (no `batch_status.json` written), `--validate --write-compat`
(compat written into disposable output) all exited 0; `queue path` displayed
`Mount error: NFS version mismatch ... found 4, expected 3 (SPEC requires NFSv3
for NLM)` while still exiting 0. No worker/start was run. This matches the
prior task-043 decision: Minion is producer-only on NFSv4.2; keep
`expected_nfs_version: 3` as a worker-role guard; do not start a worker there
and do not change mounts. No production queue write was made.

## Candidate 0.10 default status on production queue — PASS (read-only)

Candidate source from `910937e` run through dev Python 3.14.4 with isolated
HOME/XDG/config pointing at production queue path/UUID; `--output-dir` pointed
to a disposable temp directory; no `--write-compat`. Evidence:
`BASE/evidence/prod-status-candidate-010.txt` (sha256
`4d7c3f95dfa8690840a648135b047494818a11f05cba3f70c442a6b4ab3fb654`) and raw
strace outside Git `BASE/evidence/prod-status-default.strace` (~508 KB).

| Check | Result |
|-------|--------|
| 5 timed default runs | 0.703, 0.719, 0.725, 0.701, 0.680 s; **median 0.703 s, worst 0.725 s (<2 s)**; all exit 0, stderr empty |
| Output | Total 11,708; pending 0, processing 0, retry 0, completed 9,634, failed 258, cancelled 1,816; `Transcript validation: not performed`; `Worker NLM lock: held_elsewhere`; `Worker cap: 1`; `Legacy worker.lock: shared (0.9 workers)`; `Active workers: 1/1`; `slot 0 host=aether pid=4159715 job=-` |
| Compatibility / temp output | No `batch_status.json` in temp output dir; production `batch_status.json` size/mtime/mode/sha256 unchanged (`d9151de1...`, 3,740,814 bytes, mtime `2026-12-11 10:37:44.690834657 +0000`) |
| Queue / worker state | Production counts and state-listing hash `48a62ff3...` identical before/after the 5 runs; worker state unchanged; no writes/renames under production paths in strace |
| Strace audit (additional run) | Exactly one directory `openat` per state dir (6 total: pending/processing/retry/completed/failed/cancelled); **0** execution JSON opens; **0** execution JSON stats; `batch_status.json` not accessed; only queue paths opened were `worker/worker.lock` and `worker/slots/slot-0.lock` for lock probing (`O_RDWR|O_CREAT|O_APPEND`, no bytes written; inode size/mtime/ctime unchanged) |
| Caveat | Routine status probes lock paths with `O_RDWR\|O_CREAT\|O_APPEND`; on this production queue the expected lock files already exist and metadata was unchanged. Do not run this inspection on a queue missing expected lock files (would create empty lock files). The isolated diagnostic config matched Minion's production config and lacked `queue.max_workers`, so that run reported cap 1/1 even though Aether has `max_workers: 2`; this was a config-fixture artifact, not Aether's expected output. |

### Corrected Aether `max_workers: 2` status check — PASS (read-only)

Re-ran candidate 0.10 default status read-only against the production queue with
an isolated config containing `queue.max_workers: 2` and Aether's production
queue path/UUID/expected NFSv3. Evidence:
`BASE/evidence/prod-status-max2.txt` (sha256 `bdd4edadd38bdb52d9cc919e4c0c3c5316c35fed89602150d29c110c2d7afb4f`).

- Output: Total 11,708; pending 0, processing 0, retry 0, completed 9,634,
  failed 258, cancelled 1,816; `Transcript validation: not performed (use
  --validate ...)`; `Worker NLM lock: held_elsewhere`; **`Worker cap: 2`**;
  `Legacy worker.lock: shared (0.9 workers)`; **`Active workers: 1/2`**;
  `slot 0 host=aether pid=4159715 job=-`.
- `batch_status.json` sha256 stayed
  `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`;
  no compatibility file in the disposable `--output-dir`; exit 0.
- The cutover runbook and expected Aether verification output now require
  `Worker cap: 2` / `Active workers: 1/2`, not `1/1`. Proposal only: standardize
  `queue.max_workers: 2` across Minion, Aether, and Nomnom; no config was
  changed during preflight (Minion still lacks the key and is producer-only).

## Rollback compatibility rehearsal — PASS

Fresh disposable NFSv3 queue under the shared lab root
`/opt/md1/git/tmp/local-transcribe-queue-lab/task046-20261215T005142Z-7a175420/rollback-compat-20261215T063333Z/queue`
(UUID `e6ebdaf4-90df-48c7-8fa7-d0882ebf9edb`); production queue and pipx/config
untouched. Isolated `PIPX_HOME`/`HOME`/`XDG_*`/`TMPDIR`; Aether env seeded from
read-only copy of production site-packages preserving injected ROCm packages;
Minion env seeded from host deps. Evidence:
`BASE/rollback-compat-aether/` and `BASE/rollback-compat-minion/`
(checksum manifest `BASE/evidence/rollback-compat-checksums.txt`).
Production read-only gates/snapshots before, during, and after confirmed Aether
worker PID 4159715 active/`NRestarts=30`, config hash `e4d37bcd...` unchanged,
`batch_status.json` hash `d9151de1...` unchanged, production
pending/processing/retry 0, Minion config hash `bc415d3a...` unchanged; isolated
envs were removed afterward.

| Stage | Observed proof |
|-------|----------------|
| 0.10.0 candidate creates/processes records | Wheel sha256 `b0d6fd78...`; isolated upgrade from captured 0.9.0 env exit 0; `lt version` 0.10.0; `pipshow`/freeze retained `ctranslate2 4.8.3` and ROCm SDK `7.13.0a20260515`; queue init exit 0; enqueued local `010a.wav` (`9f390747-...`, source_key `local:b84fafd52a6d9252`) and `010b.wav` (`9ac45c9e-...`); 0.10 worker `--once` processed 1 job (`010a` -> completed, non-empty transcript `local_b84f...json`, record sha256 `397d3d12...`); `010b` left pending. Default 0.10 status on disposable queue wrote no `batch_status.json` (`compat_after_010_default=no`). |
| Restored 0.9.0 worker consumes 0.10-created pending record | Removed 0.10 package/dist-info, restored captured 0.9.0 tree; `sha256sum -c baseline-sha256.txt` 44 files OK (`hash_verify_rollback-090_exit=0`); `lt version` 0.9.0; pip metadata 0.9.0 with ROCm packages unchanged; 0.9.0 `queue stats/list` read the 0.10 completed + pending records; 0.9 worker `--once` processed pending `010b` -> completed non-empty transcript (worker `aether:4183559` slot 0); **0.10-completed `010a` record byte-for-byte unchanged** (`010a_completed_record_unchanged=True`, sha256 `397d3d12...`). |
| 0.9.0 producer writes into 0.10-record queue | 0.9.0 `lt transcribe 090c.wav --no-wait` enqueued `904ad6b6-...` (`local:b75e8d...`); 0.9 worker `--once` processed it -> completed non-empty transcript. |
| 0.8.1 producer reads/writes 0.10/0.9-record queue | Minion restored captured 0.8.1 tree; `sha256sum -c baseline-sha256.txt` 43 files OK; `lt version` 0.8.1; `queue stats/list/show` succeeded on queue containing 0.10/0.9 completed records; 0.8.1 `lt transcribe 081d.wav --no-wait` enqueued `d97bbfdd-...` (`local:7d164b...`) with expected fields; 0.9.0 worker `--once` processed it -> completed non-empty transcript (worker `aether:4184306` slot 0). |
| Final state | 4 completed (`010a`, `010b`, `090c`, `081d`), 0 pending/processing/retry/failed/cancelled; all transcripts non-empty; `010a` record unchanged (`hash-stability-final.txt`); restored 0.9.0 final ROCm diagnostic passed `ctranslate2=4.8.3`, `rocm-sdk-* 7.13.0a20260515`, `gpu_runtime_status=(True,'')`, `gpu_backend=amd-rocm`, libhsa `97fbbeda...`. Note: `rocm-check-010.txt` traceback was an ad-hoc diagnostic ordering issue (imported `ctranslate2` before `prepare_gpu_runtime()`); the 0.10 worker path succeeded and the earlier full Aether rehearsal verified 0.10 GPU; see `rocm-check-010-note.txt`. |

This proves 0.9.0 worker rollback compatibility against 0.10-created records and
sequential older producer compatibility; it does **not** authorize concurrent
mixed-version producer writers (still forbidden).

## Version-transition and compatibility review

- 0.8.1 -> 0.10.0 adds 0.9 multi-worker slots/shared `worker/worker.lock` NLM
  lock, per-job claim locks/claim tokens, lease metadata, recovery honoring
  `max_attempts`, and 0.10 fast default status/opt-in compatibility export.
  Producer/queue core diff 0.8.1..0.10 touches `queue_models.py` (new
  processing metadata fields), `worker.py`, `worker_lock.py`, and new
  `worker_slots.py`; producer enqueue/reservation paths remain compatible;
  dependencies unchanged.
- Cross-host lab proved 0.8.1 exclusive lock is mutually exclusive with 0.9/
  0.10 shared lock in both directions; 0.9/0.10 shared locks and slot locks
  interoperate.
- 0.10 processing records add `worker_host`, `worker_pid`, `worker_slot`,
  `lease_expires_at`, `claim_token`; 0.8.1 `Execution.from_dict` ignores extra
  fields when reading but rewrites drop them and it lacks shared-lock/slot/
  claim-lock recovery (source inspection). 0.9.0 baseline on Aether already
  understands these fields. Rollback from 0.10 on Aether should restore the
  captured 0.9.0 tree; Minion rollback restores 0.8.1 producer-only.
- Mixed-version producer writers remain an unresolved deployment constraint
  from task 044: do not run 0.8.1 and 0.10 producers concurrently; quiesce
  Minion producers before replacing its `lt` and avoid admin writes
  (`repair`/`import`/`force`) during the window.
- Rollback compatibility: restored 0.9.0 tree verified and consumed a
  0.10-created pending job without altering a 0.10-completed record; 0.9.0 and
  0.8.1 producers sequentially read/enqueued records against the same
  0.10/0.9 record queue; 0.9.0 worker processed jobs from both older producers.
  This supports the proposed 0.9.0 Aether rollback and 0.8.1/0.9.0 producer
  restore paths; mixed-version concurrent producer writers remain forbidden.
- Compatibility consumer discovery: no accessible `batch_status.json` or
  `lt status` consumer found on Minion/Aether; production `batch_status.json`
  is stale from 2026-12-11 and was not regenerated. Nomnom operator inventory
  reports ref-cli installed but no active ref-api/refwatch or transcription
  timer/cron; its local §8 procedure records a read-only consumer check and
  must not run 0.9.0 `lt status` against the production queue during precheck.
  Any consumer discovered later must add `--write-compat` or use `lt report`.

## Nomnom-local §8 rehearsal — PASS (2026-12-15)

Executed locally on **Nomnom** by OpenCode — ArliAI DeepSeek (delegated
Nomnom-local rehearsal only) per `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` §8.
Start precheck `2026-12-15T13:07:55Z`; final `RESULT.txt` **PASS** at
`2026-12-15T13:08:17Z`. Production stayed at 0.9.0 and was not mutated. Two
earlier harness attempts failed fast without touching production (attempt 1:
ANSI color codes broke a version grep; attempt 2: dependency-filter regex
missed `local_transcribe` without `==`); production was confirmed unchanged
and failed isolated envs removed after explicit path guards. Logs are preserved
outside Git under `BASE/evidence/nomnom-rehearsal-attempt{1,2}-failed-*`; the
authoritative passing run is `BASE/evidence/nomnom-rehearsal/`.

- **Artifacts verified on Nomnom:** wheel sha256
  `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`, sdist
  `07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82`,
  `SHA256SUMS` `33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a`;
  `sha256sum -c SHA256SUMS` both OK (`artifact-sha256-verification.log`).
- **Read-only precheck:** `lt version`/`lt --version`/`importlib.metadata`/
  `pip show` all 0.9.0; pipx 1.4.3; Python 3.12.3; worker service `disabled`
  (exit 1) and `inactive` (exit 3); no active local-transcribe/ref-api/refwatch
  processes; no transcription timer/cron (only unrelated dubwatch,
  launchpadlib-cache-clean, tripwire-recon); `/opt/md2` NFSv3
  `hard,tcp,local_lock=none`; config sha256
  `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87`
  (`mode=664`, `size=325`, mtime unchanged) with production queue path, UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582`, `expected_nfs_version: 3`,
  `max_workers: 2`; `queue.id` matches UUID/created_by `nomnom`;
  `batch_status.json` sha256
  `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`
  (`mode=664`, `size=3740814`, mtime `2026-12-11 04:37:44.690834657 -0600`);
  queue counts pending 0, processing 0, retry 0, completed 9634, failed 258,
  cancelled 1816; direct expected test source-reservation key files absent;
  compatibility consumer scan `none`; 0.9.0 `lt status` was **not** run against
  production.
- **Captured 0.9.0 baseline/backup (host-local, outside Git, mode 0600 config):**
  `nomnom:BASE/rollback-nomnom/config.yaml` sha256
  `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87`;
  `local_transcribe-0.9.0-installed-tree.tar.gz` sha256
  `a131dd5e23f49a4133682190dd0493faa7a998ceab42bf892d8a867e955b06bc`;
  `baseline-sha256.txt` has 96 file entries and `sha256sum -c` passed (exit 0);
  `pipx_metadata.json`, shim target, shebang, `freeze-0.9.0.txt`, and
  `pipshow-0.9.0.txt` captured; no production pipx/config/service/queue change.
- **Isolated environment rehearsal (disposable `PIPX_HOME`/`HOME`/`XDG_*`/
  `TMPDIR`, disposable queue, `--no-deps --no-index`, staged from a read-only
  copy):** explicit path guards verified every isolated path before each
  removal/replacement. CLI `lt version`, `lt --version`, `pip show`, and
  `importlib.metadata` matched at every stage: 0.9.0 -> 0.10.0 -> 0.9.0 ->
  0.10.0; captured-tree hash verification passed at both 0.9.0 stages; non-
  `local-transcribe` dependency inventories were identical across baseline,
  0.10 upgrade, 0.9 rollback, and final 0.10. Queue records: 0.9.0 enqueued
  `ccccccccccc` (`ba11d0d4...`), 0.10.0 enqueued `ddddddddddd`
  (`8a3b55e9...`), rolled-back 0.9.0 read 0.10 records and enqueued
  `eeeeeeeeeee` (`baf7b0db...`), final 0.10.0 listed all 3 pending records
  (`queue stats/list` exit 0). Default 0.10.0 `lt status` exited 0, printed
  `Transcript validation: not performed`, wrote **no** `batch_status.json`, and
  took 0.31 s / 0.30 s; explicit `--validate --write-compat` wrote non-empty
  JSON (dict 2 then dict 3; sha256 `d8f72732...` / `a80bf56e...`). Isolated env
  removed after explicit guards; production never referenced by queue paths.
- **Final production invariants (read-only, real HOME/XDG):** `lt version`,
  `lt --version`, metadata, `pip show` all 0.9.0; installed tree matches
  `baseline-sha256.txt`; production `pipx_metadata.json` byte-identical to
  baseline; config sha256/stat and parsed `max_workers: 2` unchanged; NFS
  mount unchanged; worker service `disabled`/`inactive`; no active
  local-transcribe/ref-api/refwatch processes; queue counts unchanged; shim
  target and shebang unchanged; `batch_status.json` sha256/stat unchanged;
  direct expected test source-reservation key files absent. `commands.tsv`
  contains 270 logged commands; the only nonzero exits are the expected
  `systemctl is-enabled` (1) and `is-active` (3) checks, each explicitly
  asserted. `failure.txt` empty; `RESULT.txt` PASS. No SSH/config/node change;
  no network package install.
- **Evidence (outside Git):** sanitized logs/versions/hashes/queue outputs under
  `nomnom:BASE/evidence/nomnom-rehearsal/` and host-local baseline under
  `nomnom:BASE/rollback-nomnom/`. Raw protected config copy and binary tarball
  remain outside Git (config mode 0600); only this sanitized summary is
  committed.

## Documentation inconsistency audit (reported; app docs not changed)

| File / location | Inconsistency |
|-----------------|---------------|
| `SPEC-queue.md` lines ~21, 57, 257/275, 639-653, 692-713, 897, 1003, 1500, 1536-1541, 1608, 1655-1695 | Still describes a single exclusive NLM holder/one worker/no multi-active workers and lacks 0.9 shared `worker.lock`, per-slot locks, `queue.max_workers`, claim locks, and lease/claim-token semantics. Status section §15.5 lines ~1188-1191 is updated for the 0.10 split. |
| `project_spec.md` line ~58 | Non-goals says "no multi-active workers", contradicted by 0.9/0.10 `queue.max_workers` shared slots (current Aether config `max_workers: 2`). |
| `AGENTS.md` lines 4, 64, 84 | Says one NLM-locked worker/only lock holder/sole NLM lock holder and `worker_lock` "NLM exclusive ownership"; 0.9+ uses shared lock on `worker.lock` plus exclusive slot locks. |
| `docs/QUEUE_OPERATOR.md` lines ~105-111, 137-159 | "Several workers" section still says Aether and Nomnom can each run one worker and describes processing metadata as only `worker_host`/`worker_pid` (omits slot/claim/lease fields); upgrade section assumes upgrading Nomnom as a worker host and only covers 0.8.x->0.9, not the actual 0.8.1->0.10.0 Minion/Aether path or the 0.10 status default/no-compat change. |
| `docs/QUEUE_DESIGN_DECISIONS.md` early sections (~37, 46, 121, 134, 167, 216, 401-426) | Historical single-lock-holder/single-worker assumptions and old 0.7 topology/Nomnom statements have no explicit supersession pointers; later §23-§30 contain 0.8/0.10/Nomnom facts. |
| `README.md`, `QUICK_REFERENCE.md` | Status flag documentation is consistent with 0.10 (`--validate`, `--write-compat`, `--no-write-compat`); no change needed for this audit. |

## Artifact/evidence staging paths (outside Git)

- Base: `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/`
  - `dist/`: wheel, sdist, `MANIFEST.txt`, `SHA256SUMS`, `build.log`
  - `gate/`: clean-tree gate logs and environment
  - `nfs-lab/`: Minion pytest, NFSv4.2 producer log, cross-host transitions log
  - `rehearsal-minion/`: isolated pipx rehearsal logs/outputs
  - `rehearsal-aether/`: isolated Aether ROCm rehearsal logs/outputs/verify JSON
  - `rollback-minion-26/`: captured 0.8.1 baseline, installed tree tarball, protected config copy, hashes
  - `rollback-aether/`: captured 0.9.0 baseline, installed tree tarball, protected config copy, ROCm hashes/lists/tarball on Aether
  - `rollback-compat-aether/`: isolated 0.10/0.9 rollback-compat logs, record snapshots, hash stabilities, production read-only gates, ROCm check note
  - `rollback-compat-minion/`: isolated 0.8.1 producer logs, baseline hash verification, record snapshot, production read-only check
  - `rollback-nomnom/` (host-local on Nomnom): captured 0.9.0 baseline, installed tree tarball, mode-0600 config copy, pipx metadata, baseline hashes
  - `evidence/nomnom-rehearsal/` (host-local on Nomnom): sanitized precheck, artifact verification, per-stage versions/deps, queue outputs, status/compat exports/hashes, production invariant logs, `commands.tsv`, `RESULT.txt`
  - `evidence/nomnom-rehearsal-attempt{1,2}-failed-*` (host-local on Nomnom): preserved fail-fast logs of two corrected harness attempts before the passing run
  - `evidence/`: production status evidence (including corrected max_workers 2 check `prod-status-max2.txt`), Aether restart investigation (`aether-worker-restarts*.txt` mirrored from Aether), raw strace (outside Git), `sha256sums.txt`, `rollback-compat-checksums.txt`
- Raw large binaries, protected config copies, and raw strace remain outside Git;
  only sanitized summaries and proposed runbooks/docs are committed. Nomnom's
  host-local baseline and evidence now exist under its own `BASE/`; do not
  fabricate or copy another host's baseline for Nomnom.

## Unperformed / unknown

| Item | State |
|------|-------|
| Nomnom host/lt/worker/config/producer inventory | **accepted** from operator (0.9.0 manual producer only; worker disabled; Python 3.12.3/pipx; ref-cli installed; no active ref-api/refwatch; no timer/cron; NFSv3 hard/TCP; correct queue path/UUID; max_workers 2) |
| Nomnom-local artifact verification, baseline backup, isolated upgrade/rollback/re-upgrade, production invariants | **PASS on Nomnom 2026-12-15**; sanitized evidence under `nomnom:BASE/evidence/nomnom-rehearsal/`, baseline under `nomnom:BASE/rollback-nomnom/` |
| Nomnom baseline tree tarball/hash and consumer scan | **captured/PASS**: tree sha256 `a131dd5e23f49a4133682190dd0493faa7a998ceab42bf892d8a867e955b06bc`; 96-file `baseline-sha256.txt` verified OK; consumer scan `none`; expected test key reservations absent; do not assume Aether baseline applies |
| Production cutover/rollback execution on Minion/Aether/Nomnom | **not authorized; not performed** |
| Production test URL enqueue through Minion `ref-api`/production NFSv4.2 | **not performed** (read-only phase) |
| Production Aether worker stop/start or live pipx replacement | **not performed** (isolated rehearsal only) |
| Production `batch_status.json` regeneration / consumer validation on Nomnom | **consumer scan completed (`none`); regeneration not performed** |
| Full provider/network YouTube download in rehearsal | not performed (no network dependency; queue/CLI/ROCm local transcription exercised) |
| Separate missing-transcript completed execution investigation | not performed / out of scope (observed only; not repaired) |
| Aether worker restart root cause fix (ROCm/HIP kernel fault/OOM) | not performed / out of scope; read-only history analyzed and documented |

## Coordinator approval and closure (2026-12-15)

**Decision: APPROVED FOR MERGE.** Coordinator approved feature HEAD
`d97a130fed8990ce9b45cf86bcbf41eb6f5c3d9c` on branch
`chore/preflight-v0.10.0`, expected `main`
`910937e75fbe68ba6e8b638d983d7da1f931d001`, with all three host rehearsals and
required technical preflight gates accepted. Approval covers only preflight
closure, documentation updates, merging into `main`, remote verification, and
cleanup. **Production execution remains unauthorized** and requires a separate
explicitly authorized change window.

Closure actions:

- Fetched `origin`; verified approved branch HEAD and expected `main` before
  closure edits; local ownership and working tree verified clean apart from
  the ignored local `.local-transcribe-wip` marker (never tracked/staged).
- Confirmed the branch contains documentation and sanitized preflight evidence
  only: `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md`, `docs/QUEUE_DESIGN_DECISIONS.md`,
  `HANDOFF.md`, and this task record; no `src/`, `tests/`, dependency, or
  version file changed relative to `main` (`0.10.0` unchanged).
- Ran documentation consistency, diff hygiene (`git diff --check`), version
  consistency, and secret checks.
- Confirmed candidate wheel/sdist/SHA256SUMS, Minion/Aether/Nomnom rollback
  baselines/evidence, rollback-compatibility evidence, and other deployment
  artifacts remain retained (Nomnom baseline/evidence host-local on Nomnom;
  no SSH configuration/keys changed).
- Updated `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` status to **"Preflight
  approved — production execution not authorized."** and clarified that
  rollback to differing producer versions requires preventing concurrent
  mixed-version writes (quiesce all Minion and Nomnom producers before any
  version change and through verification).
- Moved this task record from `.crules/tasks/review/` to `.crules/tasks/done/`
  with internal status `done`; appended approval/closure evidence to
  `HANDOFF.md`.
- Committed and pushed with `chore(deploy): close v0.10.0 production preflight`;
  merged into updated `main` with a normal non-squash `--no-ff` merge; verified
  remote ancestry, task closure, and unchanged application source; then
  removed the feature branch locally/remotely and the task WIP marker. Nomnom
  host-local checkout cleanup coordination remains without changing SSH access.

## Next action

1. Production cutover is **not authorized** by this closure. Only after a
   separate explicit production change-window authorization, execute the
   checkpoints in `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` while preserving all
   retained deployment/rollback artifacts and the residual constraints
   (Nomnom manual-producer quiescence, `queue.max_workers: 2` proposal, Minion
   NFSv4.2 producer-only, Aether historical ROCm/OOM restart risk, 0.8.1 `lt
   status` compatibility write hazard, mixed-version writer prohibition, stale
   queue metadata).
2. Do not tag, publish, upgrade production packages, modify configuration,
   restart services, enable workers, or enqueue production jobs from this
   task.

## Coder Notes (2026-12-15 Nomnom-local rehearsal)

No application source, version, dependency, or production configuration was
changed. The only changes are documentation/task/handoff/runbook/decision-journal
evidence for the Nomnom-local §8 rehearsal; raw Nomnom baseline tarball,
mode-0600 config copy, and full evidence logs remain host-local outside Git.
Two fail-fast harness attempts preceded the passing run (CLI color stripping and
dependency-filter regex issues in the local rehearsal runner only); production
was re-verified unchanged after each failure and only the final passing run is
authoritative. The delegated Nomnom rehearsal used its own WIP ownership marker
and made no SSH/config/service/queue changes. Documentation/task gates passed:
scope only this task move + HANDOFF/Decision Journal/runbook; `git diff --check`
clean; forbidden raw artifact names 0; secret scan 4 files with one pre-existing
non-secret false positive (task line 289 evidence text is the existing null
claim-token value) and 0 real secrets; task/HANDOFF/Decision Journal §30/runbook
§8 consistency checks passed; no application source, tests, or version files
changed.
