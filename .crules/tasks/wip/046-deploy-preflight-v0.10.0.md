# Task 046 — Production upgrade preflight for local_transcribe 0.10.0

| Field | Value |
|-------|-------|
| **Task ID** | `DEPLOY-PREFLIGHT-0100` |
| **Status** | `wip` — **BLOCKED** (Nomnom state unverified; cutover not approved) |
| **Branch** | `chore/preflight-v0.10.0` |
| **Base** | `origin/main` @ `910937e75fbe68ba6e8b638d983d7da1f931d001` |
| **Candidate** | `0.10.0` from `910937e75fbe68ba6e8b638d983d7da1f931d001` |
| **Type** | `chore` (deployment preflight / sanitized evidence / runbooks only) |
| **Owner** | OpenCode — ArliAI DeepSeek |
| **Coordinator host** | `minion-26` |
| **Claimed** | 2026-12-15 |
| **Authorization** | Preflight, artifact staging, read-only production inspection, and isolated upgrade/rollback rehearsals only |
| **Artifact staging root** | `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0` (Minion; mirrored subset on Aether) |
| **Runbook** | `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` (proposed; **not authorized for execution while blocked**) |
| **Decision Journal** | `docs/QUEUE_DESIGN_DECISIONS.md` §28 |

## Verdict

**Preflight is BLOCKED for production cutover.** All executable technical gates
that could be run without touching production passed, but the required
three-host discovery cannot verify **Nomnom** because SSH authentication is
denied from both Minion and Aether. Nomnom's current `lt` installation, worker,
queue-producer status, configuration, lock state, and compatibility consumers
are unknown. The stale production `slot-1.lock` metadata claims a Nomnom PID
from 2026-11-20, so Nomnom cannot be assumed inactive. Per the authorization,
the task stays in `wip/` with the local-only WIP marker; no production change,
merge, tag, release, publish, worker restart, or production pipx replacement
was performed.

A separate explicit production window is required even after the Nomnom
blocker is resolved. The proposed cutover and rollback procedures, checkpoints,
and abort conditions are in
`docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` and are **not authorized for execution
by this preflight**.

## Scope and non-actions

In scope: read-only production discovery on Minion-26 and Aether (Nomnom
attempted; blocked); version-transition review 0.8.1/0.9.0 -> 0.10.0;
compatibility-consumer discovery; candidate build and staging from exact commit
`910937e75fbe68ba6e8b638d983d7da1f931d001`; fresh host-specific rollback
baselines; isolated Minion upgrade/rollback/re-upgrade rehearsal; isolated
Aether ROCm upgrade/rollback/re-upgrade rehearsal; real NFSv3 and cross-host
queue-transition laboratory; Minion NFSv4.2 producer laboratory; candidate
0.10 default `lt status` production-queue read-only timing; full isolated
verification gate; cutover/rollback runbooks; sanitized evidence and
documentation audit.

Non-actions performed: no application source change, version bump, merge to
`main`, tag, publish, release, deployment, service stop/start/restart, worker
creation, concurrency increase, production pipx install/config change, NFS or
ROCm/system change, production queue enqueue/cancel/retry/repair/purge, lock
file deletion, `batch_status.json` regeneration, reboot, or Deno/system package
installation. No installed 0.8.1 `lt status` was run against the production
queue (it auto-writes `batch_status.json`).

## Blocker — Nomnom cannot be verified

Exact observed blocker (2026-12-15, read-only):

- Minion DNS: `nomnom` -> `192.168.22.50` (`nomnom.draeician.com`); Tailscale
  status lists `100.69.237.110 nomnom draeician@ linux`.
- From Minion:
  - `ssh -o BatchMode=yes -o ConnectTimeout=5 nomnom 'hostname; id'`
    -> `draeician@nomnom: Permission denied (publickey,password).` exit 255.
  - Same result for `draeician@nomnom`, explicit `~/.ssh/id_ed25519`, and
    explicit `~/.ssh/ref-aether-ed25519` with `IdentitiesOnly=yes`.
- From Aether: `ssh -o BatchMode=yes -o ConnectTimeout=5 nomnom ...` returns
  the same `Permission denied (publickey,password).` exit 255. Aether has no
  `nomnom` SSH alias and no Nomnom-authorized key available.
- `~/.ssh/config` on Minion has an alias only for `aether`; no `nomnom` alias
  or changed SSH configuration was created.
- Production queue evidence cannot substitute for host verification: the
  queue's `worker/slots/slot-1.lock` metadata says
  `{"hostname":"nomnom","pid":1434777,"slot":1,"acquired_at":"2026-11-20T05:45:48.109666+00:00"}`.
  The lock is not currently held (`lslocks` on Aether shows only Aether PID
  4159715 holding shared `worker/worker.lock` and exclusive `slot-0.lock`), but
  stale metadata is not proof that Nomnom has no running process or producer.

Blocked facts: Nomnom `lt` version/provenance, `local-transcribe` unit/worker,
config files, producer/ref integration, queue writes, active locks, and
`batch_status.json` consumers. **Fail-closed conclusion:** cannot rule out a
mixed-version producer/worker or an unverified Nomnom dependency. Required next
action is an authorized operator decision/access path to verify Nomnom read-only
(or an explicit attestation/removal decision); do not modify SSH keys/config,
start/stop services, or install anything on Nomnom from this task.

## Host inventory and read-only findings

All times UTC; production queue is live and changes during observation.

| Host | OS / kernel | Python / pipx | Installed `lt` | Role / service | Queue mount | Config facts |
|------|-------------|---------------|----------------|----------------|-------------|--------------|
| `minion-26` | Ubuntu 26.04.1; `7.0.0-48-generic` | 3.14.4 / 1.8.0 | **0.8.1** from VCS `b3cf22ee5da337fab9dcd37fb97506f5beab012b`; 52 frozen packages | `ref-api.service` active PID 2188 (ref 1.6.12b1.dev157+gce7329976; venv has no `local_transcribe`); `refwatch.service` active PID 2176 (not producer); `local-transcribe-worker.service` not-found; no crontab/producer timer | `/opt/md2` = depot.draeician.com:/mnt/tank/md2 **NFSv4.2** (`vers=4.2,local_lock=none,hard,tcp`) | `queue.path` production path, `expected_uuid` `8c6fc098-8cbe-41ae-9689-dd759797a582`, `expected_nfs_version: 3`, no `max_workers` key |
| `aether` | Ubuntu 25.10; `6.17.0-41-generic` | 3.13.7 / 1.7.1 | **0.9.0** from VCS `42d12b251db1f5aea004d3208dc6b9adabbf5713`; 50 frozen packages | `local-transcribe-worker.service` active enabled PID 4159715, `--standby`, `NRestarts=30`; holds FLOCK local runtime + POSIX READ `worker/worker.lock` + POSIX WRITE `worker/slots/slot-0.lock`; no ref services/crontab/producer timer | `/opt/md2` = depot.draeician.com:/mnt/tank/md2 **NFSv3** (`vers=3,local_lock=none,hard,tcp`) | `queue.max_workers: 2`, production path/UUID, `expected_nfs_version: 3`, `expected_server: depot.draeician.com`, `expected_export: /mnt/tank/md2`, `watch_legacy_pending: false` |
| `nomnom` | unknown (unreachable) | unknown | **unknown / blocked** | **unknown / blocked** | Not inspected | Previous 2026-11-08 preflight found no `lt`; current state cannot be verified |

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
  Aether either; Nomnom unknown.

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
| Caveat | Routine status probes lock paths with `O_RDWR\|O_CREAT\|O_APPEND`; on this production queue the expected lock files already exist and metadata was unchanged. Do not run this inspection on a queue missing expected lock files (would create empty lock files). The isolated config (matching Minion production config, which lacks `queue.max_workers`) made status report cap 1 while Aether config has max_workers 2; active slot 0 is still reported. Not changed here. |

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
- Compatibility consumer discovery: no accessible `batch_status.json` or
  `lt status` consumer found on Minion/Aether; production `batch_status.json`
  is stale from 2026-12-11 and was not regenerated. Any consumer discovered
  later must add `--write-compat` or use `lt report`; Nomnom consumers are
  unknown because that host is blocked.

## Documentation inconsistency audit (reported; app docs not changed)

| File / location | Inconsistency |
|-----------------|---------------|
| `SPEC-queue.md` lines ~21, 57, 257/275, 639-653, 692-713, 897, 1003, 1500, 1536-1541, 1608, 1655-1695 | Still describes a single exclusive NLM holder/one worker/no multi-active workers and lacks 0.9 shared `worker.lock`, per-slot locks, `queue.max_workers`, claim locks, and lease/claim-token semantics. Status section §15.5 lines ~1188-1191 is updated for the 0.10 split. |
| `project_spec.md` line ~58 | Non-goals says "no multi-active workers", contradicted by 0.9/0.10 `queue.max_workers` shared slots (current Aether config `max_workers: 2`). |
| `AGENTS.md` lines 4, 64, 84 | Says one NLM-locked worker/only lock holder/sole NLM lock holder and `worker_lock` "NLM exclusive ownership"; 0.9+ uses shared lock on `worker.lock` plus exclusive slot locks. |
| `docs/QUEUE_OPERATOR.md` lines ~105-111, 137-159 | "Several workers" section still says Aether and Nomnom can each run one worker and describes processing metadata as only `worker_host`/`worker_pid` (omits slot/claim/lease fields); upgrade section assumes upgrading Nomnom as a worker host and only covers 0.8.x->0.9, not the actual 0.8.1->0.10.0 Minion/Aether path or the 0.10 status default/no-compat change. |
| `docs/QUEUE_DESIGN_DECISIONS.md` early sections (~37, 46, 121, 134, 167, 216, 401-426) | Historical single-lock-holder/single-worker assumptions and old 0.7 topology/Nomnom statements have no explicit supersession pointers; later §23-§27 contain 0.8/0.10 facts. Decision Journal §28 appended for this preflight. |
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
  - `evidence/`: production status evidence, raw strace (outside Git), evidence sha256 manifest
- Raw large binaries, protected config copies, and raw strace remain outside Git;
  only sanitized summaries and proposed runbooks/docs are committed.

## Unperformed / unknown

| Item | State |
|------|-------|
| Nomnom current host/lt/worker/config/producer/consumer state | **BLOCKED — unverified (SSH auth denied)** |
| Production cutover/rollback execution on Minion/Aether | **not authorized; not performed** |
| Production test URL enqueue through Minion `ref-api`/production NFSv4.2 | **not performed** (read-only phase) |
| Production Aether worker stop/start or live pipx replacement | **not performed** (isolated rehearsal only) |
| Production `batch_status.json` regeneration / consumer validation on Nomnom | **not performed**; Nomnom unknown |
| Full provider/network YouTube download in rehearsal | not performed (no network dependency; queue/CLI/ROCm local transcription exercised) |
| Separate missing-transcript completed execution investigation | not performed / out of scope (observed only; not repaired) |

## Next action

1. Provide an authorized read-only way to verify Nomnom (SSH/operator evidence
   or an explicit attestation/decision), or decide Nomnom is out of scope; do
   not modify SSH keys/config or services from this task.
2. After the Nomnom blocker is cleared, coordinator reviews this preflight and
   decides whether to accept residual constraints (Minion NFSv4.2 producer-only,
   local config `max_workers` reporting mismatch, mixed-version writer rule,
   0.8.1 `lt status` compatibility write hazard, rollback semantics).
3. Only after explicit authorization for a production change window, execute
   the checkpoints in `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md`.
