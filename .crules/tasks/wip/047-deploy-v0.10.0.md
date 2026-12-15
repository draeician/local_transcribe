# Task 047 — Production deployment of local_transcribe 0.10.0

| Field | Value |
|-------|-------|
| **Task ID** | `DEPLOY-0100` |
| **Status** | `wip` — production deployment in progress; stop boundary before Nomnom/Aether upgrade |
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
