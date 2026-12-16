# Task 047 — Production deployment of local_transcribe 0.10.0

| Field | Value |
|-------|-------|
| **Task ID** | `DEPLOY-0100` |
| **Status** | `done` — coordinator approved production deployment attempt 2 as successful on 2026-12-16 and authorized final closure/merge; Minion, Aether, and Nomnom verified at `0.10.0` (Nomnom local evidence with Drae-accepted cold-cache timing exception preserved); controlled acceptance for `youtube:B-zN3MbwFTg` passed and final verification completed; Drae may resume normal Nomnom manual submissions; merged into `main`; all deployment, rollback, incident, and acceptance evidence retained |
| **Branch** | `chore/deploy-v0.10.0` |
| **Base / Expected main** | `06a6f8786ec2326b5b00261f853d16848d64c82c` |
| **Candidate source** | `910937e75fbe68ba6e8b638d983d7da1f931d001` |
| **Candidate version** | `0.10.0` |
| **Type** | `chore` (production deployment / sanitized evidence only) |
| **Owner** | OpenCode — ArliAI DeepSeek |
| **Coordinator host** | `minion-26` |
| **Claimed** | 2026-12-15T15:26:38Z |
| **Authorization** | Drae explicitly authorized production cutover on all three hosts, including Minion's worker-cap configuration change, necessary service stop/start operations, and one controlled end-to-end transcription test. |
| **Runbook** | `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` |
| **Artifact staging root** | `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0` |

## Scope

Execute the approved v0.10.0 production deployment runbook with the mandatory
stop boundaries: preparation and fresh entry gates; quiesce production writers;
upgrade and verify Minion; record the verified Minion checkpoint in HANDOFF.md
and this task; commit/push the sanitized checkpoint; verify remote SHA; then
STOP and report readiness for Nomnom's local production upgrade.

**Updated checkpoint (Nomnom, 2026-12-15):** the delegated Nomnom-local
upgrade and verification also completed (see Nomnom section below). Minion and
Nomnom are verified at `0.10.0`; Aether has not been upgraded; task 047 remains
in `wip/`.

**Rollback update (Nomnom, 2026-12-15):** after the failed Aether acceptance
test, Nomnom local rollback restored the captured 0.9.0 tree and pipx metadata
(see Nomnom rollback section below). All three hosts are restored to their
original versions; task 047 remains in `wip/`.

**Recovery update (Minion, 2026-12-15):** after coordinator acceptance of the
Nomnom rollback checkpoint, Minion `ref-api.service` was started at
`2026-12-15T18:44:47Z` and production availability was verified restored on the
original versions (`MINION 0.8.1`, `AETHER 0.9.0`, Nomnom `0.9.0` per accepted
checkpoint). This is a **successful rollback and recovery**, not a successful
v0.10.0 deployment: the v0.10.0 cutover remains aborted after its acceptance
test failed (see recovery section below). Task 047 remains in `wip/`.

**Attempt 2 Nomnom update (2026-12-16):** delegated Nomnom-local upgrade to
`0.10.0` completed after re-verifying entry gates; Minion and Nomnom are now
verified at `0.10.0` while Aether remains at `0.9.0`. Nomnom manual submissions
remain suspended and its worker service remains disabled/inactive. Evidence:
`nomnom:BASE/evidence/attempt2-nomnom-cutover-20261216T0253Z/`. Task 047
remains in `wip/`; STOP before Aether Phase 3.

Non-actions until explicitly instructed at the stop boundary: no Nomnom remote
upgrade or SSH access/config change; no Aether upgrade yet; no worker activation
beyond authorized cutover steps; no system ROCm, NFS mount, unrelated config,
or dependency changes; no queue repair/purge/retry/manual record edits; no
release tag/publication; no merge into `main`.

## Ownership and authorization

Claimed at `2026-12-15T15:26:38Z` on `minion-26` with local-only ignored
`.local-transcribe-wip` marker (never tracked). Branch `chore/deploy-v0.10.0`
created from verified `origin/main` `06a6f8786ec2326b5b00261f853d16848d64c82c`.

## Entry gates — PASS (2026-12-15, before any production mutation)

Evidence outside Git under
`BASE/evidence/cutover-20261215T1526Z/` (`minion-gate-before.txt`,
`minion-gate-before-artifacts.txt`, `aether-gate-before.txt`,
`aether-queue-locks.txt`, `evidence-checksum-reconciliation.txt`).

- **Minion:** installed `lt`/metadata `0.8.1`; Python 3.14.4, pipx 1.8.0;
  installed tree verified against captured `rollback-minion-26/baseline-sha256.txt`
  (exit 0); config sha256
  `bc415d3a99e39e42254aa942be1a857ae7e6e80a202a2c98ab0bca96daa22ab0`;
  `/opt/md2` NFSv4.2 `vers=4.2,hard,tcp,local_lock=none`; 4.4T available
  (95% used) and 952G available on `/home`; `ref-api.service` active/enabled
  PID 2188; `refwatch.service` active/enabled PID 2176; no
  `local-transcribe-worker.service` (inactive/not-found). Queue UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582` matched; counts pending 0, processing
  0, retry 0, completed 9634, failed 258, cancelled 1816; `batch_status.json`
  sha256 `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`
  unchanged (3,740,814 bytes, mtime `2026-12-11 10:37:44.690834657 +0000`).
- **Aether (read-only):** installed `lt`/metadata `0.9.0`; Python 3.13.7, pipx
  1.7.1; installed tree verified against captured
  `rollback-aether/baseline-sha256.txt` (exit 0); config sha256
  `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`;
  `local-transcribe-worker.service` active/enabled PID **4159715**,
  `NRestarts=30`, slot 0, `worker/state.json` `current_execution_id: null`;
  `/opt/md2` NFSv3 `vers=3,hard,tcp,local_lock=none`; queue counts matched
  Minion (pending/processing/retry 0) and `batch_status.json` hash unchanged;
  locks held only by PID 4159715 on `worker/worker.lock` (POSIX READ) and
  `worker/slots/slot-0.lock` (POSIX WRITE); stale slot-1 metadata untouched.
  Injected `ctranslate2 4.8.3`, `rocm-sdk-core`/`rocm-sdk-libraries-gfx1151`
  `7.13.0a20260515`, libhsa sha256
  `97fbbeda0548d6b15b15956056a1fc4b3593acc5d3cbe15874225b0520aff2a5`
  match baseline. Recent journal since `2026-12-14 22:24:44 UTC` contains only
  3 yt-dlp HTTP 403 job failures and idle model unloads; no ROCm/HIP memory
  fault, illegal address, SIGABRT/core-dump, OOM, or new restart.
- **Nomnom:** Task 046 §8 baseline/rehearsal PASS evidence remains host-local on
  Nomnom; no remote access/SSH change attempted. Drae's production
  authorization and explicit confirmation that Nomnom manual submissions were
  suspended were received in-session before any package replacement.
- **Artifacts/rollback retained:** wheel sha256
  `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`, sdist
  `07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82`,
  `SHA256SUMS` `33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a`
  (`sha256sum -c` OK); Minion tree
  `d4ef974bbe7952c41007f8a25a1db6343d32ea2149a38aac77c88d597a533aaf`;
  Aether tree `00b715efe3a72a06c09b11e5301ea7bf9552dce531bc7b300266973d995f5b70`;
  protected config copies present (mode 0600).
- **Checksum reconciliation (read-only):** preserved original
  `BASE/evidence/sha256sums.txt` (sha256
  `f75fedd12c4b6fbf9134ed9321b2fc1f91f4a86eb941fbcc6f0067e2fc2c394b`)
  records historical stale `33855c5e...` for
  `evidence/prod-status-candidate-010.txt`; actual file sha256 is
  `4d7c3f95dfa8690840a648135b047494818a11f05cba3f70c442a6b4ab3fb654`,
  matching the Task 046 documented hash. Discrepancy documented in
  `evidence-checksum-reconciliation.txt`; neither manifest nor evidence file
  modified.

## Quiesce — PASS

- Stopped Minion `ref-api.service` cleanly
  (`systemctl --user stop ref-api.service`, exit 0, inactive/dead MainPID 0);
  `refwatch.service` left active (PID 2176).
- Inspected remaining interactive `ref` process PID 1290459: waiting on tty,
  no queue file handles, not writing.
- Explicit confirmation received from Drae/user that Nomnom manual submissions
  were suspended before package replacement.
- Aether queue idle (`pending=0`, `processing=0`, `retry=0`, current execution
  null); no jobs cancelled, no worker force-killed, no lock files deleted.
- Evidence: `BASE/evidence/cutover-20261215T1526Z/minion-quiesce.txt`,
  `minion-writer-1290459-check.txt`.

## Minion upgrade and verification — PASS

- Fresh protected config backup `config.yaml.before` mode 0600, sha256
  `bc415d3a99e39e42254aa942be1a857ae7e6e80a202a2c98ab0bca96daa22ab0`;
  pipx metadata/freeze/pip-show captured before upgrade.
- Command executed with exit 0:
  `pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`
  into existing venv using Python 3.14.4.
- CLI `lt version`/`lt --version`, `pip show`, and
  `importlib.metadata.version` all report `0.10.0`; dependency freeze
  excluding `local-transcribe` identical before/after (empty diff).
- Authorized config change only: added `queue.max_workers: 2`; all other values
  preserved (`diff` one added line; YAML semantic check
  `only_max_workers_added=True`; queue UUID unchanged). New config sha256
  `5cff2b4db49c86c5602e72faf3e9faf0b2922cd7f1bf282c643f92031bc784f6`
  (mode 664, size 167).
- Default `lt status` 5 timed runs: 672, 665, 706, 663, 712 ms (all exit 0,
  stderr empty, <2 s). Output: Total 11,708; pending 0, processing 0, retry 0,
  completed 9634, failed 258, cancelled 1816; `Transcript validation: not
  performed`; `Worker cap: 2`; `Active workers: 1/2`; slot 0 host=aether
  PID 4159715 job `-`.
- `batch_status.json` sha256/stat unchanged across status runs; queue counts,
  worker state, and lock file inode/stat unchanged; no temporary/updated
  compatibility JSON published. `lt queue stats` exit 0; `lt queue path` exit
  0 with expected NFS version mismatch (found 4, expected 3) retained.
- NFSv4.2 producer-only constraint unchanged; no worker unit installed/enabled/
  started; `ref-api` remains stopped and `refwatch` remains active.
- Evidence: `minion-pre-upgrade.txt`, `minion-pipx-install.txt`,
  `minion-post-upgrade.txt`, `minion-config-change.txt`,
  `minion-final-verify.txt`, `status-run-{1..5}.txt`, summary and checksum
  manifest under `BASE/evidence/cutover-20261215T1526Z/`.

## Stop boundary — ready for Nomnom local upgrade; STOP

Minion is verified at `0.10.0` with the authorized `queue.max_workers: 2`
config change, `ref-api` stopped, and all checks passing. No Nomnom remote
access/upgrade or SSH change was attempted; Aether has not been upgraded yet;
no production test job was enqueued; no worker activation, system ROCm/NFS/
dependency change, queue repair/purge/retry/record edit, tag, publication, or
merge into `main` occurred. All rollback/deployment artifacts and command/
exit-code evidence are preserved outside Git.

**Next action:** coordinator/Drae hands off to the local Nomnom operator for
runbook Phase 2b (manual producer only; worker stays disabled/inactive); on
returned sanitized Nomnom evidence, continue with Aether Phase 3 and the
authorized controlled end-to-end transcription test. STOP and await coordinator
instructions.

## Nomnom production upgrade and verification — PASS (2026-12-15)

Executed locally on **Nomnom** by OpenCode — ArliAI DeepSeek (delegated
Nomnom-local production upgrade), per runbook Phase 2b, while Nomnom manual
producers remained suspended and `local-transcribe-worker.service` remained
disabled/inactive. Host `nomnom`; branch `chore/deploy-v0.10.0` at expected
remote HEAD `62426d0fc96704bd3725506663d8fe3ac927bbd8`; local-only ignored
`.local-transcribe-wip` updated with delegated ownership and UTC start
`2026-12-15T15:52:47Z`. No SSH access/config change or remote Nomnom access
from Minion/Aether was attempted.

**Evidence (outside Git):**
`nomnom:BASE/evidence/cutover-20261215T1607Z/` where
`BASE=/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0`.
Verified staged candidate wheel:
`/tmp/opencode/nomnom-task046/local_transcribe-0.10.0-py3-none-any.whl`
(Nomnom has no `BASE/dist/`; no rebuild or index install occurred). Host-local
`nomnom:BASE/rollback-nomnom/` baseline/config copy and all rollback artifacts
were retained; raw config/binary/log artifacts remain outside Git.

### Entry gate — PASS (`entry-gate-result.txt` `2026-12-15T16:08:40Z`)

- Host identity `nomnom`; candidate hashes all matched: wheel
  `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`, sdist
  `07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82`,
  `SHA256SUMS` `33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a`;
  `sha256sum -c SHA256SUMS` OK.
- Rollback baseline verified: tree tarball sha256
  `a131dd5e23f49a4133682190dd0493faa7a998ceab42bf892d8a867e955b06bc`;
  `baseline-sha256.txt` 96 entries all `OK`; protected `config.yaml` backup
  mode `0600`, sha256
  `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87`,
  byte-identical to production config; pipx metadata/freeze/pip-show backups
  present.
- Before mutation: `lt version`/`lt --version` both `0.9.0`,
  `importlib.metadata`/`pip show` `0.9.0`; Python `3.12.3`; pipx `1.4.3`;
  production `0.9.0` dist-info present and `0.10.0` dist-info absent.
- Config unchanged: sha256 `f5823f6c...`, mode `664`, size `325`, mtime
  `2026-11-14 14:58:33.623457090 -0600`; YAML semantics matched production
  queue path `/opt/md2/music/youtube/transcripts/transcription-queue`, UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582`, `expected_nfs_version: 3`,
  `max_workers: 2`, `watch_legacy_pending: false`, transcripts root
  `/opt/md2/music/youtube/transcripts`.
- `/opt/md2` NFSv3 mount verified
  `vers=3,hard,proto=tcp,local_lock=none`; disk available `/home` 2,095,781,720
  KiB (~2.0 TiB, 43% used) and `/opt/md2` 4,622,331,904 KiB (~4.4 TiB, 95%
  used).
- Worker/producers: `local-transcribe-worker.service` `disabled` (systemctl
  rc 1) and `inactive` (rc 3); process scan found no
  `local-transcribe`/`/lt`/`ref-api`/`refwatch` process; no transcription
  timer or cron (only unrelated timers `tripwire-recon`, `dubwatch`,
  `launchpadlib-cache-clean` and crontab `nexus-snapshot`).
- Queue: path/UUID/`created_by: nomnom` matched; counts pending `0`,
  processing `0`, retry `0`, completed `9634`, failed `258`, cancelled `1816`;
  keys `13512`; state manifest 11,709 lines sha256
  `c263dc34f8c4f11912edde841a6a13207a194d831a10a622f9aafe9d6af83f48`;
  keys manifest sha256
  `34d425205b4f24fe9313dc09ed40bf09efb46abb1c409ef6c596a26217d70b50`;
  expected test reservation keys absent; worker state `aether-4159715`
  (host `aether`, pid `4159715`, slot `0`, active `true`,
  `current_execution_id: null`, UUID matched); no additional worker.
- Compatibility/consumers: `batch_status.json` exists, sha256
  `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`, mode
  `664`, size `3,740,814`, mtime `2026-12-11 04:37:44.690834657 -0600`;
  consumer scan `none`.
- Expected lock files confirmed present before any status probing (never
  created/deleted): `worker/worker.lock`, `worker/slots/slot-0.lock`,
  `worker/slots/slot-1.lock`; baseline stats captured (sizes 98/143/143).

### Upgrade and verification — PASS (`verify-result.txt` `2026-12-15T16:19:19Z`)

- Exact offline upgrade command executed exit 0 against existing venv:
  `pipx install --force --pip-args="--no-deps --no-index" "/tmp/opencode/nomnom-task046/local_transcribe-0.10.0-py3-none-any.whl"`.
  Install log confirms `installed package local-transcribe 0.10.0, installed
  using Python 3.12.3`.
- After upgrade: `lt version`/`lt --version` both `0.10.0`,
  `importlib.metadata`/`pip show` `0.10.0`; `local_transcribe-0.10.0.dist-info`
  present, `local_transcribe-0.9.0.dist-info` absent; shim target
  `~/.local/share/pipx/venvs/local-transcribe/bin/lt` and shebang unchanged.
- Dependency comparison: `pip freeze` non-`local-transcribe` inventories were
  identical before/after (54 lines each, empty diff; `Requires:` line
  unchanged). Only `local-transcribe` changed from pinned 0.9.0 VCS commit
  `42d12b25...` to the verified 0.10.0 wheel reference with sha256
  `b0d6fd78...`. `pipx_metadata.json` updated by pipx (sha256 before
  `95ea8f0b...`, after `a0d6e494...`).
- Config verification unchanged: sha256/stat still
  `f5823f6c...`/mode `664` size `325` mtime `2026-11-14 14:58:33.623457090
  -0600`, byte-identical to mode-0600 rollback copy, YAML semantics still
  `max_workers: 2` with production path/UUID/expected NFSv3/transcripts root;
  NFSv3 hard/TCP/local_lock=none mount unchanged.
- Default `lt status` benchmark: exactly five runs, all exit 0, stderr empty,
  outputs matching expected queue state, each <2 s:
  `1893, 377, 362, 403, 364 ms` (median 377 ms; first cold run 1893 ms; worst
  1893 ms < 2000 ms). Each printed `Queue Status (authoritative)`, Total
  `11708`; pending `0`, processing `0`, retry `0`, completed `9634`, failed
  `258`, cancelled `1816`; `Transcript validation: not performed`;
  `Worker NLM lock: held_elsewhere`; `Worker cap: 2`; `Legacy worker.lock:
  shared (0.9 workers)`; `Active workers: 1/2`; `slot 0 host=aether
  pid=4159715 job=-`.
- Worker/producer evidence after upgrade and after status/stats:
  `local-transcribe-worker.service` remained `disabled` (rc 1) and `inactive`
  (rc 3), `systemctl show` `LoadState=loaded`, `ActiveState=inactive`,
  `UnitFileState=disabled`, `MainPID=0`; process scan
  `active_process_matches=none`; no transcription timer/cron changes; no
  additional worker or active ref service; no `lt` writer spawned.
- Queue/compat invariants: `lt queue stats` exit 0 and readable (same counts,
  `Worker cap: 2`, `Active workers: 1/2`, slot 0 aether pid 4159715).
  `batch_status.json` sha256/stat unchanged
  (`d9151de1...`, mode `664`, size `3,740,814`, same mtime); full
  `/opt/md2/music/youtube/transcripts` top-level listing (45,126 entries)
  identical before/after with only `batch_status.json` matching
  `batch_status*`, confirming no compatibility JSON publication. Production
  queue state manifest, per-state dirs, keys manifest (`13512` entries), lock
  file stats (size/mtime/ctime/inode/mode), counts, worker state (aether
  pid 4159715 slot 0 current null), test-key absence and UUID were all
  identical before/after; no queue records were created or modified and no
  lock files were created/deleted. `queue_audit_after` summary records
  `"compare": "identical to before"`.
- Commands/exit codes: `commands.tsv` preserves every validation command and
  exit code; nonzero exits are only expected `systemctl is-enabled` (1) /
  `is-active` (3) assertions plus two corrected harness assertion attempts.
  Attempt 1 falsely failed because it looked for `status-run-$i.log` instead
  of the run helper's `status_run_$i.log`; attempt 2 falsely failed because
  its regex required a trailing non-digit after line-ending `completed: 9634`.
  In both cases production checks were healthy, no additional default status
  runs were performed, and evidence is preserved in
  `failure-attempt{1,2}-harness-assertion.txt` and
  `attempt1-harness-note.txt`.
- Evidence files include: `entry-gate-result.txt`, `verify-result.txt`,
  `commands.tsv`, `baseline_tree_verify.log`, `artifacts.log`,
  `rollback_artifacts.log`, `prod_version_before.log`, `post_version.log`,
  `pre/post-freeze.txt` + `deps_compare.log`, `pre/post-pipshow.txt`,
  `pre/post-pipx-metadata.json`, `pre/post-config.{sha256,stat}`,
  `pre/post-mount.txt`, `pre/post-batch-status.{sha256,stat}`,
  `pre/post-output-root.stat`, `pre-queue/`, `post-queue/`,
  `queue_audit_{before,after}.log`, `status_run_{1..5}.log` +
  `status-run-{1..5}.{ms,err}`, `queue_stats_readable.log`,
  `service_*`, `process_scan_*`, `timers_*`, `crontab_*`,
  `consumer_scan*`, `attempt1-harness-note.txt`,
  `failure-attempt{1,2}-harness-assertion.txt`.

### Nomnom STOP boundary

Nomnom is verified at `0.10.0` as a manual producer only, with worker service
`disabled`/`inactive`, config/NFS/queue unchanged, no compatibility JSON
written, no production queue records/locks modified, and no workers/producers
started. Rollback was not triggered. No Aether upgrade, production test job,
worker activation, SSH/config change, service start/stop, system package/ROCm/
NFS change, queue repair/purge/retry/edit, tag, publication, or merge into
`main` occurred. Task 047 remains in `wip/` with the local-only ignored WIP
marker retained; checkpoint committed with
`chore(deploy): record verified Nomnom v0.10.0 checkpoint` and pushed on
`chore/deploy-v0.10.0`. **STOP for coordinator review before Aether Phase 3
and the controlled end-to-end test.**

## Aether cutover, production test failure, and rollback — ABORT (2026-12-15)

### Aether upgrade, smoke, and worker restore — PASS

- Fresh entry gate passed at `2026-12-15T16:40:13Z`: 0.9.0 CLI/metadata,
  baseline 52/52 OK, artifacts verified, ROCm preserved, NFSv3, queue counts
  pending/processing/retry 0, worker state current null, PID 4159715 expected
  locks only, clean recent journal, Minion `ref-api` stopped, Nomnom manual
  submission suspension confirmed.
- Stopped worker cleanly (16:41:30, exit 0), ran exact offline upgrade command
  with exit 0, verified 0.10.0 CLI/metadata/dist-info, unchanged non-local
  dependencies and ROCm (`ctranslate2 4.8.3`, ROCm `7.13.0a20260515`, libhsa
  `97fbbeda...`), unchanged config `e4d37bcd...`, queue/compat unchanged.
- Isolated disposable-queue GPU smoke passed: `local_transcribe_version`
  0.10.0, `gpu_runtime_ok=true`, `gpu_backend=amd-rocm`, one GPU device,
  non-empty transcript, empty stderr, no new ROCm/HIP/ABRT/OOM journal errors;
  production queue/config untouched.
- Restored production worker service at 16:49:26 with original unit/args
  (`lt worker run --standby`, enabled), PID 4193014, shared `worker.lock` +
  exclusive `slot-0.lock`, state `aether-4193014` slot 0 current null, config
  `max_workers: 2`; five timed default status runs 436–555 ms (<2 s), stderr
  empty, `Worker cap: 2`, `Active workers: 1/2`, no compat write
  (`batch_status.json` `d9151de1...` unchanged). Minion `ref-api` resumed at
  16:52:55 PID 1737423, active/enabled, `/health` OK, environment unchanged,
  ref-api venv still has no `local_transcribe` import.

### Production end-to-end test — FAIL (acceptance)

- Verified `youtube:ScMzIvxBSi4` absent from production reservations, queue
  states, transcripts, references, and show-notes queue before submission.
- Submitted exactly one `POST http://127.0.0.1:8000/urls` from Minion
  authenticated producer path at 17:03:25Z:
  `{"url":"https://www.youtube.com/watch?v=ScMzIvxBSi4","force":false}`;
  HTTP 200 (9.97 s), status `added`, execution
  `3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f`.
- Reservation `keys/youtube__ScMzIvxBSi4.json` created 17:03:32; job queued
  origin `ref` priority 20; Aether worker acquired and downloaded audio
  (754,172 bytes, 94.32 s). The job failed publish validation three automatic
  attempts (`17:03:50`, `17:04:26`, `17:05:38`) with
  `TranscriptPublishError: 'transcript' is empty` (terminal job
  `failed/3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f.json`, attempts 3/3,
  `transcription_failed`, no output transcript). Audio was non-silent
  (`mean_volume -15.9 dB`) but produced no transcribed speech. No GPU/ROCm/
  OOM/ABRT error or worker restart occurred; `NRestarts` remained 0.
- Acceptance gate **failed**: no successful record/transcript was produced.
  Exactly one test job was submitted (no additional/duplicate job); its
  automatic retries and terminal failed record were preserved. `references.md`
  contains the queued placeholder row; failed count is now 259. No manual
  delete, purge, retry, repair, or record edit was performed. Evidence:
  `BASE/evidence/cutover-20261215T1639Z/{prod-test-pre,prod-test-submit,prod-test-failure,prod-test-terminal-failure}.txt`.

### Rollback — Aether and Minion restored; Nomnom local rollback pending

Rollback initiated under the failure/acceptance-abort procedure; rollback
evidence is in `BASE/evidence/rollback-20261215T1711Z/`.

- **Quiesce:** stopped Minion `ref-api.service` at 17:11:07 (inactive/dead,
  MainPID 0); `refwatch` remains active PID 2176. Nomnom manual producer freeze
  remains in force (no SSH/config change attempted). Stopped Aether worker
  cleanly at 17:11:10 (inactive/dead, MainPID 0, no lock holders, lock files
  preserved).
- **Aether rollback PASS:** removed 0.10 tree/dist-info, extracted captured
  `rollback-aether/local_transcribe-0.9.0-installed-tree.tar.gz` (sha256
  `00b715ef...`), restored captured `pipx_metadata.json` (`169dc7b2...`),
  baseline verification 52/52 OK, CLI/metadata 0.9.0, full `pip freeze`
  matches baseline; config `e4d37bcd...` unchanged, `ctranslate2 4.8.3`, ROCm
  `7.13.0a20260515`, libhsa `97fbbeda...` unchanged. Started restored 0.9.0
  worker at 17:13:13: active/enabled PID 1683, shared `worker.lock` +
  exclusive `slot-0.lock` held only by 1683, state `aether-1683` slot 0
  current null. Isolated GPU smoke with restored 0.9.0 passed
  (`gpu_runtime_ok=true`, `gpu_backend=amd-rocm`, non-empty transcript, empty
  stderr); journal clean. `batch_status.json` unchanged.
- **Minion rollback PASS:** removed 0.10 tree/dist-info, extracted captured
  `rollback-minion-26/local_transcribe-0.8.1-installed-tree.tar.gz` (sha256
  `d4ef974b...`), restored metadata (`6d2bd194...`), baseline 51/51 OK;
  CLI/metadata 0.8.1; full freeze matches baseline; original config restored
  from protected rollback copy (sha256 `bc415d3a...`, mode 664 size 150;
  `max_workers` change removed; pre-rollback 0.10 config preserved outside Git
  under rollback evidence). NFSv4.2 mount unchanged; `ref-api` remains
  stopped; `refwatch` active; no worker unit; no 0.8.1/0.9.0 `lt status` run on
  production. Queue test failure record (`e30a56f8...`), reservation
  (`a703b4cf...`), lock files, UUID, counts, and `batch_status.json`
  (`d9151de1...`) preserved unchanged.
- **Nomnom pending local rollback:** remains at 0.10.0 with manual producers
  suspended and worker disabled; cannot be restored remotely from Minion
  without violating the no-remote-Nomnom/SSH constraint. Local operator must
  execute runbook §5 step 6 using host-local
  `nomnom:BASE/rollback-nomnom/` artifacts (0.9.0 tree, baseline, pipx
  metadata, protected config sha `f5823f6c...`) and verify worker
  disabled/inactive, config/NFS/queue invariants unchanged. Per runbook step 7,
  Minion `ref-api` and Nomnom manual producers must remain quiesced until all
  hosts are restored to intended versions. Do not retry/repair/purge the failed
  production record without separate authorization.

### Nomnom local rollback — PASS (`RESULT.txt` `2026-12-15T17:37:30Z`)

Coordinator accepted the deployment abort and authorized host-local Nomnom
rollback. Branch `chore/deploy-v0.10.0` was fetched and verified at expected
remote `1075bfbe146bb0dcc041454ef046f696930cb8b6`, then fast-forwarded
(`Already up to date`); local-only ignored `.local-transcribe-wip` retained.

Evidence root: `BASE/evidence/rollback-20261215T1730Z/` (`BASE` as above; 68
`commands.tsv` entries; only expected `systemctl --user is-enabled` rc 1 and
`is-active` rc 3 exits were nonzero). Pre-rollback gate PASS
`pre-rollback-result.txt` `2026-12-15T17:33:53Z`; final `RESULT.txt`
`ROLLBACK_PASS 2026-12-15T17:37:30Z`; no `failure.txt`.

- **Artifacts and path guards:** verified rollback tree
  `BASE/rollback-nomnom/local_transcribe-0.9.0-installed-tree.tar.gz` sha256
  `a131dd5e23f49a4133682190dd0493faa7a998ceab42bf892d8a867e955b06bc`
  (103 entries; only top dirs `local_transcribe/` and
  `local_transcribe-0.9.0.dist-info/`, no absolute or `..` entries; 96 files in
  `baseline-sha256.txt`, sha `cda25a15...`), captured `pipx_metadata.json`
  sha256 `95ea8f0b2ea1537ceb1ebfa42386b90b2cba10fabb60466b68b051b2b65ce176`,
  baseline freeze sha `3ff2662a...`, pipshow sha `8fcace3f...`, protected
  config copy mode 600 sha `f5823f6c...`. Explicit resolved paths were
  re-checked immediately before mutation (`realpath` of venv, site-packages,
  rollback root; non-symlink 0.10 package/dist-info target paths; metadata
  path; shim target/shebang). Logs: `rollback_artifacts.log`,
  `tar_safety.log`, `path_guards_{1,2}.log`, `recheck_*.log`.
- **Restore commands (exact sequence, exit 0):** removed only verified 0.10
  targets `rm -rf -- "$SITE/local_transcribe" "$SITE/local_transcribe-0.10.0.dist-info"`,
  extracted captured tree with
  `tar -xzf "$ROLLBACK/local_transcribe-0.9.0-installed-tree.tar.gz" -C "$SITE"`,
  restored metadata with
  `cp -a "$ROLLBACK/pipx_metadata.json" "$PROD_VENV/pipx_metadata.json"`;
  all other site-packages left untouched (`site_top_after`: 119 entries,
  diff of other packages empty). Shim target
  `/home/draeician/.local/bin/lt -> .../pipx/venvs/local-transcribe/bin/lt`
  and captured shebang/content (`9515280e...`) unchanged.
- **Version/baseline:** after restore `lt version` and `lt --version` both
  `local-transcribe version 0.9.0`; `importlib.metadata` `0.9.0`; `pip show`
  `Version: 0.9.0`; 0.9.0 dist-info restored, 0.10.0 absent. All 96 baseline
  file hashes matched (`baseline_verify.log` and
  `baseline_verify_after_cli.log`, 96 `: OK` each; baseline file-set diff
  empty). `pip freeze` matched original `freeze-0.9.0.txt` exactly (55 lines,
  empty diff); `pip show` matched original `pipshow-0.9.0.txt`; Python 3.12.3
  and pipx 1.4.3 unchanged.
- **Config/mount:** config sha256
  `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87`
  unchanged, mode 664 size 325 mtime unchanged and byte-identical to rollback
  copy; semantics path/UUID/`expected_nfs_version: 3`/`max_workers: 2`/
  transcripts root/`watch_legacy_pending: false` verified. NFSv3 mount
  unchanged (`vers=3,hard,proto=tcp,local_lock=none`, addr
  `192.168.22.17`); queue UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582`.
- **Queue/compat invariants:** pre/post queue audit identical
  (`compare: "identical to before"`): counts pending 0, processing 0, retry
  0, completed 9634, failed 259, cancelled 1816; keys 13513; state manifest
  11,710 lines sha `05a9e054...`; keys manifest sha `a6811659...`; failed
  production test record `failed/3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f.json`
  preserved sha `e30a56f8...` (attempts 3/3, `transcription_failed`,
  `'transcript' is empty`); reservation `keys/youtube__ScMzIvxBSi4.json`
  preserved sha `a703b4cf...` (`current_execution_id` same, generation 1).
  Lock stats/inodes unchanged (no lock created/deleted/modified):
  `worker/worker.lock` 98 B ino 25973618, `slot-0.lock` 140 B ino 29108372,
  `slot-1.lock` 143 B ino 29108387. `batch_status.json` sha
  `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`
  unchanged (size 3,740,814, mtime unchanged); transcripts-root top-level
  listing 45,126 entries identical, only `batch_status.json` matches
  `batch_status*` (no compatibility JSON published).
- **Service/worker state:** `local-transcribe-worker.service` remains
  `disabled` (rc 1)/`inactive` (rc 3), `LoadState=loaded`,
  `ActiveState=inactive`, `UnitFileState=disabled`, `MainPID=0`; no local
  `local-transcribe`/`lt`/`ref-api`/`refwatch` process; no transcription
  timer/cron; consumer scan `none` (manual producers remain suspended). Worker
  state `aether-1683` host `aether` pid 1683 slot 0 active true current null
  retained. No 0.9.0 `lt status` was run against production.
- **Scope discipline:** no producer resume, test retry, re-upgrade, SSH
  access/config change, service start/stop, Aether/Minion mutation, queue
  edit, merge, tag, or publication; rollback artifacts preserved. Evidence
  includes `pre-*`/`post-*`, `pre-queue/`, `post-queue/`,
  `baseline_verify*.log`, `dependency_inventory_verify.log`,
  `pipshow_verify.log`, `config_*`, `nfs_mount_after.log`,
  `batch_status_after.log`, `output_root_after.log`, service/process/timer/
  cron/consumer logs, and `commands.tsv`.

### Rollback recovery and restored production availability — PASS (`2026-12-15T18:44:47Z`)

Coordinator approved the Nomnom rollback checkpoint, confirmed all three hosts
are back to their original versions and accepted Nomnom rollback evidence, and
authorized starting Minion `ref-api.service` to restore production
availability. Branch `chore/deploy-v0.10.0` was fetched and verified at expected
remote `773e1fffa5ae621536fe46ea7f4c6b06cdd7b739`; `git merge --ff-only
origin/chore/deploy-v0.10.0` reported `Already up to date`; local HEAD matched
the remote SHA. Local-only ignored `.local-transcribe-wip` was retained
(never staged, committed, or pushed).

Evidence root: `BASE/evidence/recovery-20261215T1841Z/` (`pre-start-verify.txt`,
`ref-api-restore-verify.txt`, `post-start-live-activity.txt`; `BASE` as above).
This recovery is distinguished from the v0.10.0 deployment: **v0.10.0
deployment was NOT successful** (cutover aborted after the sole authorized
end-to-end test produced an empty transcript and was preserved as failed); the
rollback/recovery itself **succeeded** and restored original-version production
availability. No retry, re-upgrade, package replacement, worker restart, queue
repair, manual test, merge, tag, or publication was performed.

- **Minion original-version verification:** CLI (`lt version`, `lt --version`),
  `importlib.metadata`, and `pip show` all report `0.8.1`; installed
  `local_transcribe` tree matches captured `rollback-minion-26/baseline-sha256.txt`
  51/51 `: OK`, baseline bad 0; full `pip freeze` matches baseline exactly;
  config unchanged at sha256
  `bc415d3a99e39e42254aa942be1a857ae7e6e80a202a2c98ab0bca96daa22ab0`
  (mode 664, size 150; original content without `max_workers`); `/opt/md2`
  remains NFSv4.2 `vers=4.2,hard,tcp,local_lock=none`; no
  `local-transcribe-worker.service` unit and no Minion worker process or lock
  holder. Pre-start: `ref-api.service` inactive/dead (enabled), MainPID 0;
  `refwatch.service` active/running/enabled PID 2176 since
  `2026-12-10T08:21:51Z`.
- **Aether original-version verification (read-only):** CLI/metadata/pip show
  `0.9.0`; installed tree matches captured `rollback-aether/baseline-sha256.txt`
  52/52 `: OK`, baseline bad 0; full `pip freeze` matches baseline exactly;
  config unchanged at sha256
  `e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`
  (mode 664, size 269); `/opt/md2` NFSv3 `vers=3,hard,tcp,local_lock=none`;
  ROCm stack unchanged (`ctranslate2 4.8.3`, `rocm-sdk-core` and
  `rocm-sdk-libraries-gfx1151` `7.13.0a20260515`, libhsa sha256
  `97fbbeda...`). Worker active/running/enabled, MainPID 1683, started
  `2026-12-15T17:13:13Z`, `NRestarts=0`, `Result=success`; shared
  `worker.lock` and exclusive `slot-0.lock` held only by PID 1683; state
  `aether-1683` slot 0 active true; journal since rollback restore shows only
  startup/logging lines with **no ROCm/HIP/ABRT/OOM/GPU/traceback errors**, and
  kernel GPU/OOM scan since 17:13 was clean.
- **Queue identity and invariants before `ref-api` start:** queue UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582`; counts pending 0, processing 0, retry
  0, completed 9634, failed 259, cancelled 1816; preserved failed test record
  `failed/3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f.json` sha256 `e30a56f8...`
  (attempts 3/3, `transcription_failed`, `'transcript' is empty`); reservation
  `keys/youtube__ScMzIvxBSi4.json` sha256 `a703b4cf...`; `batch_status.json`
  sha256 `d9151de1...` unchanged (mode 664, size 3,740,814, mtime
  `2026-12-11 10:37:44.690834657 +0000`); lock files preserved; only the
  Aether restored worker was active. No older `lt status` command was run
  against production and no production test job was submitted.
- **`ref-api.service` restore (Minion):** `systemctl --user start
  ref-api.service` exit 0 at `2026-12-15T18:44:47Z`; active/running/enabled,
  MainPID 1811307, `Result=success`, `NRestarts=0`. `/health` returned HTTP 200
  `{"status":"ok","version":"1.6.12b1.dev157+gce7329976"}` in 0.035 s. Original
  environment `/home/draeician/.config/ref/ref-api.env` unchanged (sha256
  `c74ef198...`, mode 600, size 286, mtime unchanged); process `REF_*`
  environment matches the file exactly across its five keys
  (`REF_LOCAL_TRANSCRIBE_LT`, `REF_LOCAL_TRANSCRIBE_QUEUE_DIR`,
  `REF_LOCAL_TRANSCRIBE_QUEUE_UUID` with production UUID
  `8c6fc098-8cbe-41ae-9689-dd759797a582`, `REF_TRANSCRIPT_RECONCILE_ENABLED`,
  `REF_YOUTUBE_TRANSCRIPT_MODE` value `local_only`; no `YOUTUBE_API_KEY`
  present). External `~/.local/bin/lt`
  resolves to the pipx venv executable and reports `local-transcribe version
  0.8.1`; ref-api's venv cannot import `local_transcribe` itself
  (`find_spec("local_transcribe") is False`), confirming external-`lt` use.
  Startup journal shows clean server startup and transcript reconciliation
  started. `refwatch.service` remained active/running/enabled PID 2176 with
  `NRestarts=0`.
- **Post-start production behavior:** starting `ref-api` restored normal
  production intake and the restored Aether 0.9.0 worker resumed consuming the
  queue; this is expected restored availability, not an unauthorized queue
  change and not a manual test (evidence `post-start-live-activity.txt`). At
  `2026-12-15T18:52:19Z` live counts were pending 5, processing 1, retry 1,
  completed 9637, failed 259, cancelled 1816: at least three newly submitted
  normal jobs completed, one had a normal retryable yt-dlp download HTTP 403
  rate-limit retry, and failed count stayed 259. Preserved failed test record
  (`e30a56f8...`), reservation (`a703b4cf...`), and `batch_status.json`
  (`d9151de1...`, stat unchanged) hashes remained identical; only the Aether
  PID 1683 worker and expected shared/slot-0 locks were present; Aether
  journal showed no ROCm/HIP/ABRT/OOM/GPU errors. No queue record/lock was
  edited, no repair/purge/retry command was run, and no additional worker was
  started.

### Task state and next action

Rollback recovery is complete and verified: all three hosts are at their
original versions (`Minion 0.8.1`, `Aether 0.9.0`, Nomnom `0.9.0`), production
availability is restored (Minion `ref-api` and `refwatch` active, Aether
restored 0.9.0 worker active, preserved failed test record intact), and the
v0.10.0 deployment remains aborted/unsuccessful. No application code,
dependency manifest, tag, publication, merge, system ROCm/NFS change, or
unrelated config change was made; rollback and recovery artifacts remain
preserved. Branch `chore/deploy-v0.10.0` records this recovery checkpoint; task
remains in `wip/` with local-only ignored `.local-transcribe-wip` retained.
**STOP for coordinator review.**

## Failure investigation — `Unsuitable test audio` (2026-12-15)

Investigation of the sole failed acceptance job `youtube:ScMzIvxBSi4`
(execution `3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f`) is complete. **Classification:
`Unsuitable test audio`.** The failure was **not** a 0.10.0 regression and not a
shared transcription limitation affecting normal speech: the downloaded source
audio contains no intelligible human speech, and both isolated 0.9.0 and 0.10.0
installations behaved identically on the failed audio and on a controlled
spoken-word fixture.

Evidence root (outside Git):
`BASE/evidence/investigation-20261215T1919Z/`, where `BASE` is the deploy
artifact root above. The investigation used only isolated venvs, local model
copies, scratch files under `/tmp/opencode`, and disposable NFSv3-locked queues
under `/opt/md1/git/tmp/local-transcribe-queue-lab/`; all disposable queues were
removed after evidence capture. No production package change, service restart,
queue write, retry, repair, code change, or additional production test was
performed. The preserved production failed record
(`failed/3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f.json`, sha256 `e30a56f8...`) and
reservation (`keys/youtube__ScMzIvxBSi4.json`, sha256 `a703b4cf...`) remained
unchanged (rechecked `2026-12-15T19:50:26Z`).

### Source forensics

- Original failed audio was retained read-only on Aether at
  `/home/draeician/.cache/local-transcribe/jobs/3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f/ScMzIvxBSi4.mp3`
  (mode 664, 754,172 bytes, mtime `2026-12-15 17:03:44Z`), copied to the
  evidence `audio/` directory: sha256
  `8c7341660a8f1e7ecc1fed325c4b61597155ef1e748e8a7a746fa299d03b3904`.
  `av` reports mp3float, 48 kHz, 2 channels, 94.285 s decoded; hash matches the
  Aether provenance record.
- Source metadata
  `/home/draeician/references/enrichment/youtube/videos/ScMzIvxBSi4.json`
  names the video **`Placeholder Video`** by `BenMarquezTX`, describes a
  placeholder made with Final Cut Pro X for website mockups, and tags it
  placeholder/lipsum/lorem/ipsum/blobs/orange/apple/final/cut/studio/pro/10/
  web/design/development/dummy (duration 95 s).
- Signal analysis of the exact MP3: RMS `-13.55 dBFS`, peak `+1.22 dBFS`;
  spectral centroid median `52.9 Hz`; speech-band (300–3400 Hz) energy ratio
  median `0.0087`; spectral-flatness median `0.0`; zero-crossing-rate median
  `0.01`. The file is loud continuous low-frequency placeholder audio, not
  speech; loudness alone is not speech.
- Silero VAD run through faster-whisper returned
  `duration_after_vad = 0.0` of `94.284625 s` on both 0.9.0 and 0.10.0.
- Independent Whisper probes on the exact bytes: `tiny` with VAD true returned
  no segments; `tiny` with VAD false returned no segments (both versions);
  `medium` with VAD false returned only one low-confidence hallucination
  `" Thank you."` at 90–92 s (`avg_logprob -0.9638`,
  `no_speech_prob 0.8688`) identically in both versions. `medium` with default
  VAD true returned zero segments and empty transcript in both versions.

### Source review 0.9.0 → 0.10.0

Diff `42d12b2..910937e` touches only `__init__.py`, `cli.py`,
`queue_reporting.py`, `transcript_publish.py`, `worker_slots.py`, and
`pyproject.toml`. `transcript_publish.py` changes only the canonical filename
helper (`transcript_filename`); `worker_slots.py` only adds
`processing_owner_fallback`. No changes to download, decode, VAD, model
selection, transcription, or job options. The 0.9.0 installed tree matches
`42d12b2` (44/44) and the 0.10.0 wheel matches `910937e`; isolated comparison
runtimes copied the same Minion dependency base (Python 3.14.4,
`ctranslate2 4.8.5` CPU, `faster_whisper 1.2.1`) and swapped only the exact
0.9.0 tree from the rollback tarball vs the 0.10.0 wheel. Identical medium
model files were used (`model.bin` content sha256
`9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae`), along
with identical tiny model files. Both versions ran CPU `int8`, automatic
language, `beam_size=5`, VAD true by default, on identical audio bytes.

### Isolated direct-transcription comparison

Every `0.9.0` vs `0.10.0` pair produced byte-for-byte equivalent transcript
outcomes and metadata:

| Audio | Settings | 0.9.0 | 0.10.0 |
|-------|----------|-------|--------|
| `ScMzIvxBSi4.mp3` | medium, CPU int8, auto language, VAD true | 0 segments, `""` (VAD duration 0.0 s) | identical |
| `ScMzIvxBSi4.mp3` | medium, CPU int8, auto language, VAD false | 1 segment `" Thank you."` at 90–92 s, no_speech_prob 0.8688, avg_logprob -0.9638 | identical |
| `ScMzIvxBSi4.mp3` | tiny, CPU int8, auto language, VAD true/false | 0 segments, `""` | identical |
| `known_speech.wav` | medium, CPU int8, auto language, VAD true | exact expected sentence | identical |
| prior `speech.wav` | medium, CPU int8, auto language, VAD true | `"This is a local transcription rehearsal on ether using the ROCM build of CTRA and SLAT2."` | identical |

The failed source's metadata independently confirms placeholder/non-speech
content. The controlled fixture was newly generated in an isolated Aether
temp directory using `/usr/bin/ffmpeg` lavfi `flite` filter (libflite voice
`rms`), 16 kHz mono pcm_s16le; its exact scripted text was:

`The quick brown fox jumps over the lazy dog. This is a clear speech sample for transcription testing.`

Fixture provenance is recorded in
`logs/known-speech-fixture-provenance.txt`; audio sha256
`0cadccb471a6d331319f11de8fcc746d817091ab58a534c6aef901d159790bfc`, 7.01 s.
Both versions transcribed it exactly, confirming speech recognition and
publication are functional in both versions. (The prior `speech.wav` fixture,
sha256 `78b2c88f...`, also transcribed identically in both versions; its exact
spoken wording was not independently verified, so the new flite fixture serves
as the verified known-text control.)

### Disposable worker-path reproduction

On Minion, two disposable NFSv3 queues per version (configured with
`expected_uuid`, NFSv3 server/export validation, `max_workers: 1`, isolated
HOME/XDG dirs) were exercised through `lt queue init`, `lt transcribe --no-wait
--model <medium> --device cpu --compute-type int8`, and `lt worker run --once`.
All queues were unique to the investigation, removed after evidence capture,
and never touched production. Results:

| Version | Case | Worker/publish result |
|---------|------|-----------------------|
| 0.9.0 | `known_speech.wav` | `completed`, 1/3 attempts, transcript matches expected sentence exactly |
| 0.10.0 | `known_speech.wav` | `completed`, 1/3 attempts, identical transcript/output |
| 0.9.0 | `ScMzIvxBSi4.mp3` | `retry` 1/3, `transcription_failed`: `'transcript' is empty`; no output published |
| 0.10.0 | `ScMzIvxBSi4.mp3` | `retry` 1/3, `transcription_failed`: `'transcript' is empty`; no output published |

The worker trace showed `TranscriptPublishError("'transcript' is empty")` in
both versions (`transcript_publish.py` line 50 in 0.9.0, line 59 in 0.10.0),
matching the preserved production failure. This establishes the production
failure is the expected consequence of feeding non-speech placeholder audio
into a transcription job with empty-transcript publish validation, not a
0.10.0 regression or shared inability to transcribe speech.

### Investigation STOP boundary

Task 047 remains in `wip/` with the local-only ignored `.local-transcribe-wip`
marker retained; no production state was intentionally changed by the
investigation beyond normal restored production traffic. Evidence (audio
copies, hashes, probe JSON, scripts, disposable queue copies/logs, invariant
checks) remains outside Git under `BASE/evidence/investigation-20261215T1919Z/`.
**STOP for coordinator review.**

## Attempt 2 — prevalidation, fresh gates, Minion upgrade checkpoint (2026-12-15/16)

Attempt 2 started from verified remote HEAD
`257d075c431a18bf6a0b72164dc4274e54a9f4bb` on branch
`chore/deploy-v0.10.0`, retained the ignored local-only
`.local-transcribe-wip` marker, and reused the verified 0.10.0 wheel
`BASE/dist/local_transcribe-0.10.0-py3-none-any.whl` sha256
`b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`
(source `910937e75fbe68ba6e8b638d983d7da1f931d001`) without rebuild,
version bump, code, or dependency changes. Evidence root outside Git:
`BASE/evidence/attempt2-20261215T2213Z/` (raw fixture/audio/logs remain
outside Git). No production package, service, config, queue, or producer was
changed before prevalidation and fresh entry gates completed.

### Acceptance source prevalidation — PASS (before interrupting production)

Selected a new short English acceptance source absent from production
reservations, executions, transcripts, and all queue states:

- URL `https://www.youtube.com/watch?v=B-zN3MbwFTg`, video ID `B-zN3MbwFTg`,
  title `Journey and Trip - English In A Minute`, channel `BBC Learning
  English`, duration 65 s, upload date `20190128`.
- Independently verified spoken content: manual `en-GB` captions and the
  official BBC Learning English transcript
  (`https://www.bbc.co.uk/learningenglish/english/course/eiam/unit-1/session-40`)
  agree exactly; expected text is the BBC “Journey and trip” transcript
  (`acceptance-source/expected-spoken-content.txt`, sha256
  `079111196508421f6435aff6e12a01d25e50668459dd3912420d0342810b1b8a`;
  captions `348c78e5...`, official transcript `d9434604...`, metadata
  `a860ddfe...`). Production checks: `key_absent=yes`,
  `transcript_absent=yes`, no pending/processing/retry/completed/failed/
  cancelled match.
- Downloaded on Aether with production-like yt-dlp `2026.08.19` flags in an
  isolated scratch directory (Minion lacks `ffmpeg`/`ffprobe`; no tooling was
  installed). Source format `251` webm/opus, 97.494 kbps, 793,371 bytes. The
  preserved fixture `audio/B-zN3MbwFTg.mp3` is 629,804 bytes, mp3float 48 kHz
  stereo, 65.085542 s, sha256
  `9d9ce993b294164e73729300e6ebcf683ddf1673eecf98c2f0aa7ac2a1839bad`
  (`audio/B-zN3MbwFTg.mp3.sha256`; isolated download log
  `prevalidation/aether-download.txt`).

**Isolated direct 0.10.0 probe (Minion):** copied production dependency base
into `$WORK/venvs/v010` with the verified wheel installed by path
(`local_transcribe 0.10.0`, Python 3.14.4, `ctranslate2 4.8.5`,
`faster_whisper 1.2.1`; `prevalidation/isolated-v010-runtime.txt`). Local
flat `medium` model symlinks to the production-minion cache were hashed
(`model.bin` content sha256
`9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae`;
`prevalidation/model-medium.sha256`). Probe settings: medium model, CPU
`int8`, automatic language, `beam_size=5`, default VAD true. Result:
non-empty 11-segment transcript, detected `en` probability `0.9995`,
`duration_after_vad` 62.352 s; expected 145 words vs 144 actual, 137 matched
(94.48% accuracy), differences limited to `Sian`→`Sean` (twice),
`weekend`→`weekends`, and punctuation/quote normalization
(`prevalidation/v010-cpu-medium-transcript.json`,
`prevalidation/accuracy-check.txt`).

**Disposable NFSv3 worker publication (Aether):** Minion has no
`ffmpeg`/`ffprobe`, so the YouTube worker path was exercised on Aether in an
isolated `nice -n 10` process with isolated HOME/XDG/scratch directories and
a unique disposable NFSv3 queue
`/opt/md1/git/tmp/local-transcribe-queue-lab/attempt2-20261215T2213Z-prevalidation/queue`
(UUID `d9942cb0-78c3-42d8-b3ab-fc979a5438c4`, `max_workers: 1`, isolated
extracted wheel code `0.10.0`, Python 3.13.7, yt-dlp `2026.08.19`,
`ctranslate2 4.8.3`, `faster_whisper 1.2.1`). `lt queue init` exit 0,
`lt transcribe https://www.youtube.com/watch?v=B-zN3MbwFTg --no-wait
--output-dir ... --model <local-medium> --device cpu --compute-type int8
--queue-dir <disposable>` exit 0, and `lt worker run --once` exit 0 produced
execution `8cc96857-09df-4d6d-94af-58a9a4926cec` in `completed` status after
1/3 attempts (`created_at 2026-12-15T22:18:28Z`, `started_at 22:18:57Z`,
`completed_at 22:19:16Z`), publishing a non-empty transcript matching the
expected speech (`out/B-zN3MbwFTg.json` sha256
`ffaa305ea48222c54c0e6e5fa076e3a958969b5a44d3e2212df017b51e04a124`) with
empty error. The disposable queue and Aether scratch directories were removed
after evidence capture (`cleanup.txt` `cleanup_ok`); production queue,
reservations, locks, and package stayed untouched (`prevalidation/
disposable-worker-youtube/` contains the enqueue/worker logs, config, queue
copy, completed record, published output, and run record).

**Backend difference documented:** prevalidation used CPU `int8` (Minion
probe: Python 3.14.4 / `ctranslate2 4.8.5`; Aether disposable worker: Python
3.13.7 / `ctranslate2 4.8.3`) rather than the production Aether 0.9.0 ROCm
GPU path, to avoid competing with production GPU work. Production-equivalent
model/language/beam/VAD settings were used; no production package or ROCm
stack was changed during prevalidation.

### Fresh entry gates — PASS

Captured read-only before quiesce into `entry-gates/`. Queue counts reflected
normal restored live traffic since attempt 1 (no manual production test):
Minion gate `2026-12-15T22:25:16Z` pending 17, processing 1, retry 0,
completed 9658, failed 259, cancelled 1816; Aether gate `22:26:37Z` pending
16, processing 1, completed 9659, failed 259, cancelled 1816; pre-quiesce
baseline `2026-12-16T01:21:00Z` (queue drained to pending 0, processing 0,
retry 0, completed 9675, failed 260, cancelled 1816, worker current null).
Preserved attempt-1 failed record
`failed/3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f.json` sha256 `e30a56f8...` and
reservation `keys/youtube__ScMzIvxBSi4.json` sha256 `a703b4cf...` remained
unchanged; acceptance source remained absent. Compatibility file
`batch_status.json` had changed under normal restored live traffic before
attempt 2 to sha256
`c67329e03d1f6f94912ee921800b0ceb66e5e6fc0dfa5aa261e7b7dc8cc9c2ef`
(size 3,792,914, mode 664, mtime `2026-12-15 13:00:40.013951351 +0000`);
this fresh baseline was captured and preserved through verification (attempt-1
`d9151de1...` is historical and not used as the current baseline).

- **Minion (`minion-26`):** CLI/metadata `0.8.1`, Python 3.14.4; installed
  tree matched captured `rollback-minion-26/baseline-sha256.txt` 51/51 OK;
  non-local dependency freeze diff empty; config sha256 `bc415d3a...` matched
  rollback copy; `/opt/md2` NFSv4.2 `vers=4.2,hard,tcp,local_lock=none`;
  `ref-api.service` active/running/enabled PID 1811307 `NRestarts=0`, health
  `{"status":"ok","version":"1.6.12b1.dev157+gce7329976"}`;
  `refwatch.service` active/running/enabled PID 1894512; no worker unit;
  queue UUID `8c6fc098-8cbe-41ae-9689-dd759797a582` matched, worker state
  `aether-1683` slot 0 active with current job at gate; preserved record/
  reservation hashes matched; expected lock stats captured; wheel/sdist/
  `SHA256SUMS` verified (`sha256sum -c` OK); Minion rollback tree
  `d4ef974b...`, baseline `df7f1070...`, protected config copy present.
- **Aether (read-only):** CLI/metadata `0.9.0`, Python 3.13.7; installed tree
  matched captured `rollback-aether/baseline-sha256.txt` 52/52 OK;
  non-local dependency freeze diff empty; config sha256 `e4d37bcd...` matched
  rollback copy with production path/UUID, `expected_nfs_version: 3`,
  `max_workers: 2`, expected server/export; `/opt/md2` NFSv3
  `vers=3,hard,proto=tcp,local_lock=none`; injected `ctranslate2 4.8.3`,
  `rocm-sdk-core`/`rocm-sdk-libraries-gfx1151` `7.13.0a20260515`, libhsa
  sha256 `97fbbeda...` matched baseline; `local-transcribe-worker.service`
  active/running/enabled PID 1683 `NRestarts=0` since
  `2026-12-15T17:13:13Z`; locks held only by PID 1683 on shared `worker.lock`,
  exclusive `slot-0.lock`, and (during the gate's active job) its per-job
  claim lock; journal/keyword and kernel scans showed no ROCm/HIP/ABRT/OOM/GPU
  error matches; preserved records/acceptance absence/compat hash matched;
  rollback tree `00b715ef...`, baseline `c3d12214...`, protected config copy
  present.
- **Nomnom (coordinator-mediated local verification; no SSH access):**
  coordinator reported all technical gates passed and conditionally approved
  fresh preflight: `0.9.0`, 96/96 installed hashes, exact dependency
  inventory, rollback artifacts verified by local operator, candidate wheel
  sha256 matched, config correct queue path/UUID/`expected_nfs_version: 3`/
  `max_workers: 2`, NFSv3 hard/TCP, worker disabled/inactive, no active local
  producers/ref/timers/cron. Drae explicitly confirmed Nomnom manual
  submissions were suspended for the cutover window. Evidence:
  `nomnom:BASE/evidence/attempt2-nomnom-preflight-20261216T0027Z/` (recorded
  in `entry-gates/nomnom-coordinator-verification.txt`). Disclosed incident:
  an unquoted heredoc accidentally executed 0.9.0 `lt status`, updating
  Nomnom-local `/home/draeician/references/transcripts/batch_status.json`;
  production queue records/locks/worker state and production
  `batch_status.json` were unchanged. Coordinator accepted this as
  non-blocking for deployment; preserve the evidence and local compatibility
  file and do not attempt cleanup.
- **Artifact restore note:** during isolated prevalidation setup on Aether,
  the `rm -f` cleanup for the scratch wheel fallback removed Aether's
  mirrored staging copy `BASE/dist/local_transcribe-0.10.0-py3-none-any.whl`;
  it was restored byte-identically from Minion `BASE/dist` and reverified
  sha256 `b0d6fd78...` (`entry-gates/aether-artifact-restore-note.txt`). No
  production package, service, queue, or host file outside the staging
  artifact mirror was affected.

### Quiesce — PASS

- Received Drae's explicit confirmation that Nomnom manual submissions were
  suspended before production interruption; coordinator-mediated local
  preflight evidence was accepted.
- Confirmed Aether queue idle before mutation: pending 0, processing 0, retry
  0, `worker/state.json` `current_execution_id: null` at
  `2026-12-16T01:21:00Z`; no active job was force-terminated or cancelled.
- Stopped Minion `ref-api.service` cleanly at `2026-12-16T01:21:36Z`
  (`systemctl --user stop ref-api.service`, exit 0): active/running PID
  1811307 → inactive/dead MainPID 0, `Result=success`, `ExecMainStatus=15`.
  `refwatch.service` remained active/running PID 1894512; open-handle check
  on waiting interactive `ref` PID 1290459 found no queue/transcript handles.
  Aether 0.9.0 worker and Nomnom freeze stayed in place. Evidence:
  `cutover/pre-quiesce-baseline.txt`, `cutover/quiesce.txt`,
  `cutover/post-quiesce-queue-check.txt`, `cutover/writer-1290459-check.txt`.

### Minion upgrade and verification — PASS

- Fresh mode-0600 protected backup `cutover/config.yaml.before` sha256
  `bc415d3a...`; pre-upgrade freeze, pipx metadata (`6d2bd194...`), installed
  tree file list, and version captured in `cutover/`.
- Exact offline upgrade command executed exit 0 at `2026-12-16T01:22:44Z`:
  `pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`;
  existing venv Python 3.14.4, `installed package local-transcribe 0.10.0`.
  Evidence: `cutover/minion-pipx-install.txt`,
  `cutover/minion-post-upgrade-preconfig.txt`.
- Verification: `lt version`/`lt --version`, `pip show`, and
  `importlib.metadata` all report `0.10.0`; `local_transcribe-0.10.0.dist-info`
  present and old dist-info absent; `ctranslate2 4.8.5`, `faster_whisper
  1.2.1`; non-`local-transcribe` freeze diff empty; pipx metadata updated
  (`d964732a...`); shim target/shebang unchanged; wheel sha256 matched.
- Authorized config change only at `2026-12-16T01:24:12Z`: added
  `queue.max_workers: 2` to the current config; before/after diff is one line,
  YAML semantic check `only_max_workers_added True`, queue UUID unchanged.
  Before sha256 `bc415d3a...`; after sha256
  `5cff2b4db49c86c5602e72faf3e9faf0b2922cd7f1bf282c643f92031bc784f6`
  (mode 664, size 167), matching the previously authorized 0.10.0 config
  baseline. Evidence: `cutover/minion-config-change.txt`.
- Default `lt status` five timed runs at `2026-12-16T01:24:52Z`: exit 0,
  stderr empty, elapsed `699.0, 664.2, 649.2, 685.5, 670.0 ms` (all < 2 s).
  Output: authoritative queue, Total 11,751; pending 0, processing 0, retry 0,
  completed 9675, failed 260, cancelled 1816; `Transcript validation: not
  performed`; `Worker NLM lock: held_elsewhere`; `Worker cap: 2`;
  `Legacy worker.lock: shared (0.9 workers)`; `Active workers: 1/2`; slot 0
  host=aether pid=1683 job=`-`.
- Invariants after status/stats/final snapshot (`cutover/status-after.txt`,
  `cutover/status-runs/`, `final-minion-snapshot.txt` at 01:27:32Z):
  `batch_status.json` unchanged at `c67329e0...` (same mode/size/mtime);
  transcripts-root listing diff empty; lock file stats/inodes unchanged;
  `lt queue stats` exit 0 with same counts/cap; `lt queue path` exit 0 with
  the expected NFSv4.2 producer mismatch (found 4, expected 3); preserved
  failed test record `e30a56f8...` and reservation `a703b4cf...` unchanged;
  acceptance key/transcript still absent. `ref-api` remains stopped,
  `refwatch` remains active, no Minion worker unit/process; no compatibility
  JSON was written. Aether final read-only snapshot at 01:27:33Z confirmed
  0.9.0 worker still active PID 1683 `NRestarts=0`, queue idle, only shared
  `worker.lock` + exclusive `slot-0.lock` held by PID 1683, and preserved
  record/reservation/compat hashes unchanged (`final-aether-snapshot.txt`).

### Attempt-2 deviations/notes

1. Minion lacks `ffmpeg`/`ffprobe`; no install was attempted, so the
   disposable worker-path prevalidation ran on Aether with isolated
   HOME/XDG/scratch and a separate disposable NFSv3 queue (removed after
   evidence copy).
2. Prevalidation used CPU `int8` backends rather than production ROCm GPU;
   documented above.
3. Aether mirrored staging wheel removal/restoration from Minion artifact
   (staging only; sha verified) recorded above.
4. Nomnom local preflight disclosed local 0.9.0 `lt status` compatibility-file
   write incident; coordinator accepted as non-blocking; no production queue/
   lock/state/compat change; evidence and local file preserved untouched.

### Attempt-2 STOP boundary

Minion is verified at `0.10.0` with only the authorized `queue.max_workers: 2`
config change; Minion `ref-api.service` remains stopped and `refwatch.service`
active; Aether remains at `0.9.0` with its restored worker active and idle;
Nomnom remains frozen at `0.9.0` with worker disabled/inactive; queue is idle
(pending 0, processing 0, retry 0) with preserved failed record/reservation
and compatibility file. Prevalidation fixture and evidence for
`youtube:B-zN3MbwFTg` are preserved for the later authorized acceptance test;
no production acceptance submission was made in attempt 2. No Aether package
change, Nomnom remote change, additional worker, dependency install, ROCm/
NFS/SSH change, queue write/retry/repair/purge, merge, tag, publication, or
branch cleanup was performed. **STOP for coordinator review before Aether
Phase 3 and final acceptance.**

### Nomnom attempt-2 local upgrade and verification — PASS with documented deviations (2026-12-16)

Delegated Nomnom-local checkpoint only; no SSH or remote access used.
Evidence outside Git:
`nomnom:BASE/evidence/attempt2-nomnom-cutover-20261216T0253Z/` (`RESULT.txt`,
`summary.json`, command TSVs, pre/post manifests, and raw logs).

- Repository fetched/ff-only at `2026-12-16T02:56:38Z`; branch, HEAD, and
  `origin/chore/deploy-v0.10.0` all verified at
  `a6fade0df02e70b49c1ac681d6b05c2a0f3c9610`; ignored local-only
  `.local-transcribe-wip` marker refreshed for the delegated Nomnom checkpoint.
- Entry gates passed before mutation: installed `0.9.0`; 96/96 baseline hashes
  OK; rollback artifacts and hashes verified (`baseline-sha256` `cda25a15...`,
  installed-tree tar.gz `a131dd5e...`, config copy `f5823f6c...`, pipx metadata
  `95ea8f0b...`, baseline 96 lines); dependency inventory exact rollback match
  (55 lines, 54 non-local); config sha256 `f5823f6c...` (mode 664, size 325)
  and semantics path/UUID/expected NFSv3/`max_workers: 2`/
  `watch_legacy_pending: false`; NFSv3 hard/TCP/local_lock=none; worker service
  disabled/inactive with MainPID 0; no active local producers/ref services/
  timers/cron; queue UUID `8c6fc098-8cbe-41ae-9689-dd759797a582` with pending
  0, processing 0, retry 0, completed 9675, failed 260, cancelled 1816, total
  11751; keys 13555; worker state aether-1683 host aether pid 1683 slot 0
  active with current null; preserved failed record `e30a56f8...` and
  reservation `a703b4cf...` unchanged; acceptance source `youtube:B-zN3MbwFTg`
  absent; production `batch_status.json` `c67329e0...` unchanged; preserved
  incident-affected home file `bd19ea1a...` unchanged and untouched.
- Candidate staging deviation: `BASE/dist` did not exist at task start. The
  previously verified staging wheel, sdist, and `SHA256SUMS` at
  `/tmp/opencode/nomnom-task046` matched the recorded hashes (wheel
  `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`, sdist
  `07ee7e13...`, `SHA256SUMS` `33d5cfa8...`), were copied into `BASE/dist`,
  and passed `sha256sum -c SHA256SUMS`; the authorized upgrade then used the
  mandated `BASE/dist/local_transcribe-0.10.0-py3-none-any.whl` path. No wheel
  rebuild, code change, or dependency change occurred.
- Exact offline upgrade command
  `pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`
  exited 0 during `2026-12-16T02:57:36Z`–`02:57:40Z`; install log confirms
  `installed package local-transcribe 0.10.0, installed using Python 3.12.3`.
- Post-upgrade verification passed: `lt version`, `lt --version`,
  `importlib.metadata`, module `__version__`, and `pip show` all report
  `0.10.0`; `local_transcribe-0.10.0.dist-info` present and
  `local_transcribe-0.9.0.dist-info` absent (96 installed files); non-local
  dependency freeze unchanged (54 lines, sha256 `7580e462...` matched
  before/after/rollback; only local-transcribe line changed to the wheel
  reference with matching sha256); pipx metadata updated
  `95ea8f0b...`→`2646e3c6...`; shim target/shebang/sha256 unchanged
  (`9515280e...`); config bytes/stat unchanged `f5823f6c...`; NFS mount
  unchanged; production `batch_status.json` unchanged `c67329e0...` with same
  mode/size/mtime; top-level transcripts-root listing unchanged and only
  `batch_status.json` matched `batch_status*` (no default compatibility write);
  preserved home incident file `bd19ea1a...` unchanged after all status runs;
  final queue clone audit against pre-upgrade manifests showed counts delta all
  zero, state manifest unchanged `4e781714...`, keys manifest unchanged
  `f830d26a...`, queue UUID unchanged, lock stats unchanged, worker state
  unchanged, failed record/reservation unchanged, acceptance source absent;
  worker service remained disabled/inactive MainPID 0; no active local-
  transcribe/ref producers; compatibility consumer scan `none`.
- Default `lt status` benchmark: designated steady-state set used one untimed
  warm-up (1,947.173 ms, exit 0, empty stderr) followed by exactly five timed
  runs: `414.275, 406.896, 405.749, 412.485, 424.704 ms` (all <2 s, exit 0,
  empty stderr; output matched authoritative queue, Total 11751, counts
  0/0/0/9675/260/1816, `Transcript validation: not performed`,
  `Worker NLM lock: held_elsewhere`, `Worker cap: 2`, `Legacy worker.lock:
  shared (0.9 workers)`, `Active workers: 1/2`, slot 0 host=aether pid=1683
  job=`-`; no compatibility write message).
- Timing deviation documented for coordinator: two earlier attempted five-run
  sets failed the <2 s check on run 1 only after cold NFSv3 attribute cache
  (`2,300.113 ms` then `412.854/409.526/524.497/437.297 ms`; `2,218.851 ms`
  then `430.577/438.275/402.677/397.747 ms`). All runs exited 0 with empty
  stderr and correct output; raw failed sets are preserved under
  `status-runs/` and `status-runs-set2/`, and the passing steady set under
  `status-runs-steady/`.
- Command/exit-code evidence: `entry-gate-commands.tsv` (55 rows; nonzero only
  expected `is-enabled` 1 / `is-active` 3 / inactive ref 4 checks),
  `upgrade-commands.tsv` (3 rows, all 0), `post-commands.tsv` (49 rows;
  nonzero `assert_status_runs` 1 for the cold timing deviation plus expected
  status checks), `status-rerun-commands.tsv` (15 rows; `validate_runs` 1 for
  the second cold timing deviation), `status-steady-commands.tsv` (16 rows,
  all 0), `final-audit-commands.tsv` (18 rows plus clean version follow-up;
  nonzero only expected status checks). `final-version-clean.log` confirms
  metadata/module `0.10.0` and installed metadata file hash.
- Non-actions/STOP: no dependency/config/queue/worker/producer changes, no job
  submission, no SSH/NFS change, no Aether package/service change, no merge,
  tag, publication, branch cleanup, or unrelated cleanup. Task 047 remains in
  `wip/`; Aether remains `0.9.0`, Nomnom remains frozen with worker
  disabled/inactive. **STOP for coordinator review before Aether Phase 3 and
  final acceptance.**

## Attempt 2 — Aether cutover, ROCm smoke, acceptance, and final verification — PASS (2026-12-16)

Attempt 2 resumed from verified branch/HEAD/origin
`chore/deploy-v0.10.0` / `06c3adad9bb079b5d2e1d51f74bd09b58e6a056a`
at `2026-12-16T03:56:30Z`, retained the ignored local-only
`.local-transcribe-wip` marker, and reused the verified 0.10.0 wheel
`BASE/dist/local_transcribe-0.10.0-py3-none-any.whl` sha256
`b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`
(source `910937e75fbe68ba6e8b638d983d7da1f931d001`) without rebuild,
version bump, application code, dependency, ROCm, NFS, or SSH changes.
Evidence outside Git:
`BASE/evidence/attempt2-aether-cutover-20261216T0356Z/` (`context.txt`,
`entry-gates/`, `cutover/`, `smoke/`, `acceptance/`, `minion/`, `queue/`,
`status-runs-final/{minion,aether}/`, `final/`); prior attempt evidence and
Nomnom evidence remain preserved.

### Date and authority notes

- Drae explicitly accepted the observed Nomnom cold-cache timing deviations
  (`2,300.113 ms` and `2,218.851 ms`) recorded in
  `nomnom:BASE/evidence/attempt2-nomnom-cutover-20261216T0253Z/`. The
  exception applies only to those observed Nomnom results and does not weaken
  any other gate; all original failed measurement sets and the passing
  steady-state set remain preserved. Minion and Aether final status runs were
  still required to pass strictly under 2 s with every measurement recorded.
- Nomnom has no authorized SSH access and was not contacted. Its approved
  local evidence confirms `0.10.0`, worker service `disabled`/`inactive`,
  config/NFS/queue unchanged, no compatibility JSON write, and manual
  submissions remain suspended. That host-local state is cited from the
  approved evidence rather than re-verified remotely.

### Fresh entry gates and Aether quiesce/upgrade — PASS

- Read-only entry gates captured at `2026-12-16T03:57:19Z`
  (`entry-gates/minion-entry-gate.txt`,
  `entry-gates/aether-entry-gate.txt`). Minion: `0.10.0`, Python 3.14.4,
  config sha256 `5cff2b4db49c86c5602e72faf3e9faf0b2922cd7f1bf282c643f92031bc784f6`,
  `ref-api` inactive/dead, `refwatch` active PID 1894512, NFSv4.2
  producer-only mount, queue UUID `8c6fc098-8cbe-41ae-9689-dd759797a582` with
  pending 0/processing 0/retry 0/completed 9675/failed 260/cancelled 1816,
  keys 13555, preserved failed record `e30a56f8...` and reservation
  `a703b4cf...` unchanged, acceptance `youtube:B-zN3MbwFTg` absent, artifacts
  `sha256sum -c` OK. Aether: read-only `0.10.0`-candidate baseline was `0.9.0`,
  Python 3.13.7, installed tree baseline 52/52 OK, non-local freeze diff
  empty, config `e4d37bcd...` matching rollback copy with `max_workers: 2` and
  NFSv3 expectation, injected `ctranslate2 4.8.3`,
  `rocm-sdk-core`/`rocm-sdk-libraries-gfx1151` `7.13.0a20260515`, libhsa sha256
  `97fbbeda...` preserved, worker active/running/enabled PID 1683
  `NRestarts=0` holding only shared `worker/worker.lock` (POSIX READ) and
  exclusive `worker/slots/slot-0.lock` (POSIX WRITE), queue counts matched,
  acceptance absent, recent journal contained only pre-upgrade historical job
  failures/idle unloads and no ROCm/HIP/ABRT/OOM/GPU kernel matches.
- Stopped the Aether 0.9.0 worker cleanly at `2026-12-16T03:58:45Z`
  (`stop_rc=0`, inactive/dead, no process/lock holders, lock files preserved);
  protected config baseline copied mode 0600 with sha256 `e4d37bcd...`.
  Evidence: `cutover/aether-stop-and-baseline.txt`.
- Executed the exact mandated offline upgrade once at
  `2026-12-16T03:59:03Z`, exit 0:
  `pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`
  (existing Python 3.13.7 venv; `installed package local-transcribe 0.10.0`).
  Post-install verification at `03:59:40Z`: CLI `0.10.0`, metadata and module
  `__version__` `0.10.0`, only `local_transcribe-0.10.0.dist-info` present and
  0.9.0 dist-info absent, non-local dependency freeze diff empty, config
  byte-identical `e4d37bcd...`, shim unchanged `9515280e...`, ROCm packages
  and libhsa hashes preserved, `gpu_runtime_ok=true`, `gpu_backend=amd-rocm`,
  production queue/compat/preserved records unchanged, acceptance absent.
  Evidence: `cutover/aether-upgrade.txt`,
  `cutover/aether-postinstall-verify.txt`.

### Isolated disposable-queue ROCm speech smoke — PASS

- Ran the smoke against a unique disposable NFSv3 queue under
  `/opt/md1/git/tmp/local-transcribe-queue-lab/attempt2-20261216T0356Z-aether-smoke/queue`
  with isolated HOME/XDG/scratch/output and local verified fixture
  `known_speech.wav` (sha256
  `0cadccb471a6d331319f11de8fcc746d817091ab58a534c6aef901d159790bfc`;
  expected 18-word sentence from the flite fixture). Enqueued with explicit
  `--device rocm --compute-type auto` and medium model snapshot so completion
  required ROCm resolution and CPU fallback was not permitted.
- Result: execution `303f08e2-aa72-4cd1-916c-e1da3b64842d`, terminal
  `completed` attempts 1/3, worker `aether:16405` slot 0, model medium
  snapshot (`model.bin` sha256
  `9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae`),
  empty error, published transcript
  `"The quick brown fox jumps over the lazy dog. This is a clear speech sample for transcription testing."`
  with exact 18/18 word match
  (`smoke/transcript-verify.json`; `smoke/published-transcript.json`).
  Worker `/proc` samples recorded 585/587 ROCm maps hits including
  `libamdhip64.so.7`, `libhipblaslt.so.1`, `librocblas.so.5`
  (`smoke/worker-proc-maps-rocm.txt`). Pre/post GPU probes reported
  `gpu_runtime_ok=true`, `gpu_backend=amd-rocm`, resolve `auto/auto` and
  `rocm/auto` both effective `["cuda","float16"]`/`amd-rocm`; production
  service remained inactive during smoke, production queue/compat/records/
  locks unchanged, production locks none, no production journal/kernel
  events. Disposable queue and scratch removed after evidence capture
  (`cleanup_ok`; preserved copy `smoke/disposable-queue.tar.gz`). Evidence:
  `smoke/aether-smoke-run.txt`, `smoke/smoke-postcheck.txt`.

### Aether worker and Minion `ref-api` restore — PASS

- Restored Aether `local-transcribe-worker.service` unchanged at
  `2026-12-16T04:06:01Z` (`start_rc=0`; unchanged unit
  `ExecStart=/home/draeician/.local/bin/lt worker run --standby`, enabled):
  active/running PID 18380, `NRestarts=0`, state `aether-18380` host aether
  slot 0 active with current null, locks only shared `worker.lock` + exclusive
  `slot-0.lock` held by PID 18380, `Worker cap: 2`, `Active workers: 1/2`;
  config `e4d37bcd...` unchanged; queue counts 0/0/0/9675/260/1816 and
  acceptance absent; journal since start only startup/logging. Evidence:
  `cutover/aether-worker-start.txt`.
- Restored Minion `ref-api.service` unchanged at `2026-12-16T04:08:21Z`
  (`systemctl --user start ref-api.service`, exit 0): active/running/enabled
  PID 2118744, `NRestarts=0`, health HTTP 200
  `{"status":"ok","version":"1.6.12b1.dev157+gce7329976"}`. `ref-api.env` sha256
  `c74ef198a844d9063318d85a65b51fd9fda762b0e74fed3ee491e70e2b933fd4` (mode
  600, 286 bytes) unchanged; process `REF_*` environment matched file exactly
  (`ref_api_proc_env_matches_file=yes`); ref-api venv cannot import
  `local_transcribe` (external `~/.local/bin/lt` points to pipx 0.10.0 shim);
  `refwatch` remained active/running/enabled PID 1894512 `NRestarts=0`;
  waiting interactive `ref` PID 1290459 had no queue handles. Evidence:
  `minion/ref-api-restore.txt`, `minion/health-{body.json,headers.txt}`.

### Controlled acceptance request and production result — PASS

- Pre-submission snapshots at `04:09:17Z`/`04:09:36Z` confirmed acceptance
  absent from reservations, queue states, production transcript root, and
  local Minion path; preserved failed record/reservation and compatibility
  hash unchanged; Aether worker active idle PID 18380. Evidence:
  `acceptance/pre-test-snapshot.txt`,
  `acceptance/aether-pre-test-snapshot.txt`.
- Submitted exactly one controlled request through Minion's actual ref-api
  production path at `2026-12-16T04:10:33Z`–`04:10:40Z`:
  `POST http://127.0.0.1:8000/urls` with
  `{"url":"https://www.youtube.com/watch?v=B-zN3MbwFTg","force":false}`;
  curl exit 0, HTTP 200, `TIME_TOTAL=6.621771`, response `status:"added"`,
  execution `06650af0-f0bc-47e4-a247-c90b4ceaf9b0`, response body saved.
  Reservation `keys/youtube__B-zN3MbwFTg.json` created
  `2026-12-16T04:10:38+00:00`, sha256
  `5cae1132ae67d7aa445ca570e5dbf2e21c09d519a3469734942996b2311f9681`.
  No retry, substitution, manual repair, or second submission was made.
  Evidence: `acceptance/submission.txt`,
  `acceptance/response-body.json`, `acceptance/response-headers.txt`,
  `acceptance/curl-writeout.txt`.
- Production worker result: completed record
  `completed/06650af0-f0bc-47e4-a247-c90b4ceaf9b0.json` sha256
  `d2b579aaa215026edae3f5e1b1cbd7fb37ddee4906ee0c8697866d408becc60f`;
  source_key `youtube:B-zN3MbwFTg`, source URL exact, origin `ref`,
  priority 20, status `completed`, attempts 1/3, worker `aether:18380`,
  worker_host `aether`, worker_pid 18380, worker_slot 0, error null,
  created `04:10:38Z`, started `04:10:43Z`, completed `04:10:52Z`, options
  `{model: medium, device: auto, compute_type: auto, language: null}`,
  output_path `/home/draeician/references/transcripts/B-zN3MbwFTg.json`.
  Evidence: `acceptance/tracking.txt`,
  `acceptance/post-completion-minion.txt`,
  `acceptance/post-completion-aether.txt`.
- Runtime/GPU confirmation: Aether worker PID 18380 maps included
  `libamdhip64.so.7`, `libhipblas.so.3`, `libhipblaslt.so.1`,
  `librocblas.so.5`; open GPU fds `/dev/dri/renderD128` and `/dev/kfd`;
  corrected runtime probe `gpu_backend=amd-rocm`,
  `gpu_runtime_status=(True, '')`, resolve `auto/auto` and `rocm/auto`
  `("cuda","float16")`; worker service `NRestarts=0`, state current null with
  heartbeat `04:10:53Z`; journal since `04:06` only startup/logging/yt-dlp
  info/idle model unload; kernel window had no matching GPU/OOM/fault events.
  Evidence: `acceptance/aether-post-completion-gpu-evidence.txt`,
  `final/aether-final-runtime-probe.txt`.
- Published transcript: valid JSON, non-empty, 962 bytes, mode 644, at both
  `/home/draeician/references/transcripts/B-zN3MbwFTg.json` (Aether, same
  shared NFS file) and `/opt/md2/music/youtube/transcripts/B-zN3MbwFTg.json`,
  sha256 `ffaa305ea48222c54c0e6e5fa076e3a958969b5a44d3e2212df017b51e04a124`;
  metadata `{id: "B-zN3MbwFTg", title: "Journey and Trip - English In A Minute",
  channel: "BBC Learning English", published_at: "2019-01-28T15:02:11Z"}`,
  duration 65; generation marker `1` and
  `.generations/B-zN3MbwFTg/000001.json` same sha256; `.generation` file
  sha256 `4355a46b...`. The apparent mtime `2026-12-15 22:03:58` is the NFS
  server clock running ~6h07m behind client UTC (the completed record/reservation
  share the same offset), not a pre-existing file. Evidence:
  `acceptance/published-transcript-hashes-and-generation.txt`,
  `acceptance/published-transcript.json`.
- Speech accuracy/differences: compared against independently verified manual
  `en-GB` captions + official BBC transcript
  (`acceptance-source/expected-spoken-content.txt` sha256
  `07911119...`): expected 145 words vs actual 144, 137 matched (94.48%,
  word edit distance 15); differences documented as `Sian`→`Sean` (twice),
  `weekend`→`weekends`, omission of quotation marks/punctuation and speaker
  labels in expected, plus punctuation/comma differences from prevalidation
  CPU output while wording/differences are identical. Production section saved
  in `acceptance/accuracy-check.json`, `acceptance/accuracy-check.txt`,
  `acceptance/production-vs-prevalidation-diff.txt`.
- Post-acceptance invariants: queue counts pending 0/processing 0/retry 0/
  completed 9676/failed 260/cancelled 1816, keys 13556; only expected
  acceptance key/record/transcript/generation present (single matching state
  record); preserved failed record `e30a56f8...` and reservation
  `a703b4cf...` unchanged; compatibility `batch_status.json` unchanged
  `c67329e0...`; ref-api logs only normal BBC notes discovery plus health/
  model probes and the single `POST /urls`; no duplicate job.

### Final verification and five timed default status runs — PASS

Final verification evidence: `final/minion-final-{pre,post}-status.txt`,
`final/aether-final-{pre,post}-status.txt`,
`final/minion-offline-invariant-recheck.txt`,
`final/aether-status-validation.txt`,
`status-runs-final/{minion,aether}/`, and cross-host manifest comparisons.
All package/version/config/service/lock/queue/compat/preserved-record checks
passed at final verification (`2026-12-16T04:22Z`–`04:27Z`):

- **Minion (`minion-26`):** `lt version`/metadata/module `0.10.0`, Python
  3.14.4, `ctranslate2 4.8.5`, `faster_whisper 1.2.1`; config sha256
  `5cff2b4d...` unchanged; `ref-api` active/running/enabled PID 2118744
  `NRestarts=0`; `refwatch` active/running/enabled PID 1894512 `NRestarts=0`;
  health HTTP 200; process `REF_*` env matches env file sha `c74ef198...`;
  ref-api venv cannot import `local_transcribe`; external `lt` shim points to
  pipx 0.10.0; no Minion worker unit/process; NFSv4.2 producer-only mount;
  queue UUID/counts intact. Five timed default `lt status` runs:
  `670.320, 701.584, 759.356, 690.164, 732.306 ms` (all exit 0, stderr empty,
  <2 s). Each reported authoritative queue Total 11752, counts 0/0/0/9676/260/
  1816, `Transcript validation: not performed`, `Worker NLM lock:
  held_elsewhere`, `Worker cap: 2`, `Legacy worker.lock: shared (0.9 workers)`,
  `Active workers: 1/2`, slot 0 `host=aether pid=18380 job=-`, and no
  compatibility-write message. `lt queue stats` exit 0; `lt queue path` exit 0
  with the accepted NFSv4.2 found-4/expected-3 warning. Two offline validation
  harness attempts failed only on rich-table/comma parsing and a listing path
  typo; raw five run outputs/metas/stderrs were unchanged, no extra status run
  was executed, and the final corrected offline validation passed
  (`final/minion-status-validation-final.txt`; failed harness outputs preserved
  as `*-harness-attempt{1,2}.txt`).
- **Aether:** `lt version`/metadata/module `0.10.0`, Python 3.13.7,
  `ctranslate2 4.8.3`, ROCm packages `7.13.0a20260515`, libhsa `97fbbeda...`;
  config sha256 `e4d37bcd...` unchanged; `local-transcribe-worker.service`
  active/running/enabled PID 18380 `NRestarts=0`; state `aether-18380` slot 0
  current null; locks only shared `worker/worker.lock` (POSIX READ) and
  exclusive `slot-0.lock` (POSIX WRITE) held by 18380; worker maps ROCm libs
  and GPU fds; runtime probe `gpu_backend=amd-rocm`,
  `gpu_runtime_status=(True, '')`, resolve `auto/auto` `("cuda","float16")`;
  NFSv3 hard/TCP/local_lock=none; no matching kernel GPU/OOM/fault events
  since `04:06`; journal since `04:06` only startup/logging/yt-dlp/idle unload.
  Five timed default `lt status` runs: `522.367, 482.928, 455.269, 439.112,
  458.298 ms` (all exit 0, stderr empty, <2 s) with the same authoritative
  Total 11752, counts 0/0/0/9676/260/1816, cap/legacy/active/slot 0 output,
  `Transcript validation: not performed`, and no compatibility-write message.
  `lt queue stats` exit 0; `lt queue path` exit 0 on NFSv3.
- **Queue/compat preservation:** before/after status manifests identical on
  both hosts and byte-identical across hosts: state records manifest sha256
  `7f1a9eb1346434c25eed4af405e43de66f718487cbc9de3190bc24f4578ece9d`
  (11,752 lines), reservations manifest sha256
  `46df06dab4ff25b1f34cee3ca0c093a717e7c3a735d603417a0666dc63d8b2ed`
  (13,556 lines), state/keys metadata TSV identical, top-level transcripts-root
  listing sha256
  `f6cdc2a0f0bcbc360ca5b774be48f15c73cbd474e4c2cabc36e909613fcc939d`
  unchanged; compatibility `batch_status.json` unchanged sha256
  `c67329e03d1f6f94912ee921800b0ceb66e5e6fc0dfa5aa261e7b7dc8cc9c2ef`
  mode 664 size 3,792,914 mtime
  `2026-12-15 13:00:40.013951351 +0000`, only `batch_status.json` matches
  `batch_status*`; preserved failed record `e30a56f8...` and reservation
  `a703b4cf...` unchanged; acceptance record/key/transcript/generation hashes
  unchanged from post-acceptance capture.
- **Nomnom:** final state cited from approved local evidence
  `nomnom:BASE/evidence/attempt2-nomnom-cutover-20261216T0253Z/`: `0.10.0`,
  worker `disabled`/`inactive`, manual submissions suspended, config/NFS/queue
  unchanged, no compatibility write, incident-affected local file preserved.
  Drae's timing exception for the two observed cold-cache runs is recorded
  above and does not alter Minion/Aether gates; all original Nomnom failed
  measurements and steady-state set remain preserved.

### Attempt-2 Aether/acceptance deviations and notes

1. Aether final pre-status inline probe referenced a nonexistent helper name
   and raised `ImportError`; `lt doctor`, worker `/proc` maps/fds, and the
   corrected separate runtime probe (`final/aether-final-runtime-probe.txt`)
   confirm `amd-rocm`. Raw pre-status output preserved unchanged with note.
2. Acceptance monitoring loop did not sample the brief processing window
   (`MONITOR_DONE saw_processing=0`), but completed record timestamps/worker
   identity, post-completion snapshots, ROCm maps/fds, and runtime probe
   provide the complete processing/completion evidence. Aether-side marker
   writes during monitoring failed harmlessly because the Aether
   `acceptance/` directory did not exist at that instant; evidence was captured
   to Minion and via corrected post-completion capture.
3. Minion final status validation had two offline harness parsing failures
   (no production check failure, no extra status runs), preserved as described
   above; final corrected offline validation passed.
4. NFS server timestamps run ~6h07m behind client UTC, explaining apparent
   pre-existing transcript mtime on newly published acceptance output.
5. No application code, dependency, ROCm, NFS, SSH, queue retry/repair/purge/
   edit, rebuild, version bump, merge, tag, publication, or branch cleanup was
   performed.

### Coder Notes (2026-12-16 attempt 2 completion)

No application source, tests, dependency, or version files changed; this
branch carries documentation/task/handoff/decision-journal records only. All
raw/sanitized evidence and rollback/config artifacts remain outside Git under
`BASE`. Nomnom timing exception is limited to the observed Nomnom cold-cache
measurements and does not weaken any other gate. Task 047 was updated and
moved from `.crules/tasks/wip/047-deploy-v0.10.0.md` to
`.crules/tasks/review/047-deploy-v0.10.0.md` for coordinator review; the
ignored local-only `.local-transcribe-wip` marker remains retained.

**STOP for coordinator review.** No merge into `main`, tag, publication, or
branch cleanup was performed.

## Coordinator approval and final closure (2026-12-16)

**Decision: APPROVED — production deployment attempt 2 succeeded.** Coordinator
review approved branch `chore/deploy-v0.10.0` at expected HEAD
`b42d66930e06e45fcb25e0d1a8083d3d36da2ef1`, with expected `main`
`06a6f8786ec2326b5b00261f853d16848d64c82c`, and authorized final closure:
documentation updates, moving this task to `done/`, closure commit/push, a
normal non-squash merge into `main` without rewriting history, pushing `main`
with ancestry verification, removing the completed local/remote feature
branches and task-specific WIP marker, and final state verification.

Closure actions and authorization:

- Verified fetched remote branch/main state, clean working tree, and
  documentation-only branch diff (task 047, `HANDOFF.md`,
  `docs/QUEUE_DESIGN_DECISIONS.md`; no application, test, dependency, or
  version changes).
- Recorded coordinator approval of successful production deployment attempt 2
  across Minion, Aether, and Nomnom (`0.10.0` verified evidence), including
  Aether ROCm smoke, single controlled acceptance completion, final
  verification/status gates, and preserved queue/compat/failed-record
  invariants.
- **Nomnom manual submissions:** Drae may now resume normal Nomnom manual
  submissions. Nomnom remains at `0.10.0` with worker service
  `disabled`/`inactive`; this closure made no host, service, configuration, or
  queue changes.
- Updated `HANDOFF.md` and appended the closure decision to
  `docs/QUEUE_DESIGN_DECISIONS.md`.
- Preserved all deployment, rollback, incident, acceptance, sanitized evidence,
  and host-local artifacts outside Git; no evidence or rollback artifact was
  deleted or modified.
- Committed and pushed the closure commit on `chore/deploy-v0.10.0`; merged the
  approved branch into `main` with a normal non-squash `--no-ff` merge; pushed
  `main` and verified remote ancestry; removed the completed local and remote
  feature branches and the local-only `.local-transcribe-wip` marker; verified
  final `main` HEAD, clean working tree, completed task location, and branch
  cleanup.
- No application changes, version bump, package rebuild, release tag, package
  publication, service restart, queue mutation, or host configuration changes
  were performed. Rollback artifacts were retained.

**CLOSED — coordinator approved; production deployment attempt 2 successful.**
