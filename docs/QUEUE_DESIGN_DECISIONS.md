# Transcription Queue — Design Decision Summary

**Project:** `local-transcribe`  
**Related:** `ref-cli`  
**Source of truth (detailed):** [`SPEC-queue.md`](../SPEC-queue.md) (v3)  
**Shipped in:** `0.5.0` (merged to `main`)  
**Status:** Proposed (not yet implemented)  
**Date:** 2026-07-18  
**Last aligned with:** Architectural review integrating NLM locks and source reservations  

---

## 1. What do we call this work?

| Term | Fits? | Why |
|------|-------|-----|
| **Feature** | **Primary** | New durable queue, background worker, NLM ownership, queue/worker CLI, multi-host coordination. |
| **Architectural rework** | **Secondary** | Execution path changes: producers enqueue; only the lock holder downloads/transcribes. |
| **Refactor** | **Partial only** | Internal pieces (rate limiter → admission, model cache, status compatibility). |
| **Rewrite** | **No** | `yt-dlp`, `faster-whisper`, and transcript JSON schema are reused. |

**Recommended naming:** changelog `feat: background transcription queue`; design language “feature + execution-model rework”; branch `feat/queue-creation`.

---

## 2. Problem this solves

1. **`lt transcribe` bypasses** shared orchestration and can race batch/`ref` downloads.  
2. **Rate and status files are local** to each output directory / process.  
3. **`transcript-pending.md` append** is not multi-writer safe.  
4. **Advisory rate limiter** never blocks downloads.  
5. **In-place JSON writes** and per-call Whisper loads are unfit for a multi-host NFS worker.  
6. **Temp media on NFS** wastes bandwidth and shared storage.

Desired end state:

> Producers on any host publish durable reservations and executions on NFSv3. Exactly one NLM lock holder runs downloads and transcriptions, one job at a time, with shared admission control and idempotent recovery.

---

## 3. Division of responsibility (core decision)

| Layer | Owns |
|-------|------|
| **NFSv3** | Durable shared files; hard-link and rename semantics |
| **NLM / NSM** | Cooperative cross-host exclusive worker ownership |
| **Queue app** | Source identity, reservations, generations, retries, admission, validation |

This replaces the v2 idea of rebuilding leases with JSON heartbeats and rename-to-steal.

---

## 4. Guiding principles

| Principle | Why |
|-----------|-----|
| Files authoritative | Fits NFS; inspectable; no DB server |
| One reservation per source + one file per execution | Lifetime dedup; clear recovery |
| CLI submits; worker executes | Shared rate limits and serialization |
| NLM POSIX lock for ownership | Uses real NFSv3 locking instead of clocks |
| Explicit queue path + UUID | Prevents split-brain path discovery |
| Temp media local; finals on NFS | Cost and durability split correctly |
| Validate before complete | No false success records |
| Idempotent recovery, not absolute exactly-once | Honest about crash/partition limits |
| Legacy files are compatibility only | Migration without big-bang |

---

## 5. Major design decisions

### 5.1 File-based queue, not SQLite or a broker

**Why:** Transcripts already live on NFS; home multi-host use is “mount the share.” SQLite locks are unreliable across NFS clients.

### 5.2 NLM-backed POSIX lock (not JSON lease)

**Decision:** Stable `worker/worker.lock`; `fcntl.lockf(LOCK_EX|LOCK_NB)`; hold fd for worker lifetime; never rename/replace the lock file while held.  
**Why:** NFSv3 locking is NLM-sideband; application timestamp leases fight cache incoherence (RFC 1813) and reinvent recovery poorly.  
**Diagnostic only:** `worker/state.json` heartbeats — never ownership authority.  
**Removed:** `lease_renew_seconds`, `stale_lease_seconds`, rename-to-steal, JSON fencing.

### 5.3 Fail-closed NFSv3 mount validation

**Decision:** Reject `nolock`, `local_lock=posix|all`, `soft`/`softerr`, wrong server/export/UUID, RO mounts, missing NLM/statd where detectable. Prefer `hard`, `vers=3`, TCP.  
**Why:** Soft mounts and local-only locks silently break cross-host exclusion or data safety.

### 5.4 Permanent source reservations (`keys/`)

**Decision:** `keys/<source-key>.json` holds `current_execution_id` + `generation`. Executions live as separate files named by execution id.  
**Why:** After `pending → processing`, a pending path no longer blocks re-enqueue. Claim-time dedup alone is insufficient.  
**`--force`:** new generation under the same reservation, not a second key.

### 5.5 Hard-link publication for create-if-absent

**Decision:** tmp write + `os.link()` for first reservation and pending execution publish.  
**Why:** `rename()` overwrites destinations; `link()` fails with `EEXIST`.

### 5.6 Same-filesystem rename for state transitions

**Decision:** Only the lock holder moves executions between state dirs.  
**Why:** Atomic claim and transitions without copy/delete races.

### 5.7 Explicit queue path (no candidate search)

**Decision:** Config `queue.path` + `expected_uuid` (+ optional NFS identity). CLI `--queue-dir` override. No `~/…` then `/opt/…` fall-through.  
**Why:** Independent discovery per host causes split-brain queues with different UUIDs.

### 5.8 Generation-aware transcript publish

**Decision:** Atomic tmp → validate → publish; refuse stale generations overwriting newer valid output; optional `.generations/` history.  
**Why:** Stale workers after lock recovery must not clobber newer results.

### 5.9 Local-file portability

**Decision:** Shared roots and/or `required_host` affinity; auth **profiles** instead of cookie paths in job JSON.  
**Why:** Home paths and cookie files are host-local; jobs must be portable or explicitly pinned.

### 5.10 Admission controller, not advisory warnings

**Decision:** Persist admitted download attempt **before** `yt-dlp`; budgets and `blocked_until` under lock.  
**Why:** Only hard admission on the single lock holder guarantees shared pacing.

### 5.11 Priority with fairness

**Decision:** Interactive base priority high, but cap interactive streak (default 5) or age bonus so batch/`ref` are not starved. Never preempt the running job.

### 5.12 Default queue; `--direct` opt-in

**Decision:** `lt transcribe` enqueues and waits by default; `--direct` is emergency/dev only.  
**Why:** Default path must not reintroduce concurrent downloads.

### 5.13 Soften exactly-once claims

**Decision:** Guarantee cooperative single publisher + idempotent authoritative records; do **not** claim Whisper/download never runs twice after partitions/reboots.  
**Why:** External work can continue after lock recovery; correctness is about durable outputs, not CPU uniqueness.

### 5.14 Downloader hardening for daemon use

**Decision:** Process groups, timeouts, structured errors, no broad `--ignore-errors`, local scratch per execution.  
**Why:** Batch one-shot assumptions are unsafe under a long-lived worker.

---

## 6. What stays vs what changes

| Stays | Changes |
|-------|---------|
| Transcript JSON shape | Who may publish (NLM lock holder only) |
| yt-dlp + faster-whisper | When they run (after claim + admission) |
| `lt` CLI entrypoint | Default `transcribe`/`batch` = enqueue |
| Model/device options | Stored on execution; auth via profiles |
| Verify-before-complete | Generation-aware atomic publish |
| File-based operations | Layout: keys + executions + NLM lock |

---

## 7. Correctness model (short)

```
Producers (any host)
  → normalize source_key
  → link() keys/<source-key> if absent
  → link() pending/<execution-id>
  → resolve duplicates via existing reservation

Worker (exactly one NLM lock holder)
  → fcntl exclusive lock on worker.lock (stable fd)
  → recover processing/
  → rename pending → processing
  → verify generation still current
  → admit download (YouTube) → local scratch → transcribe
  → atomic generation-aware transcript publish
  → completed/ + reservation consistency
```

Ownership = NLM. Identity/dedup = reservations. Safety of artifacts = atomic publish + generations.

---

## 8. Implementation phases (summary)

1. Atomic files, paths, UUID, mount checks, reservations  
2. NLM worker lock + standby + two-client tests  
3. Execution loop, recovery, model cache, hardened downloader  
4. Download admission  
5. CLI migration (`queue` / `worker` / default enqueue)  
6. Legacy import/compat  
7. `ref-cli` adapter  
8. Multi-host reboot/race hardening  

---

## 9. How to talk about it

| Audience | Phrase |
|----------|--------|
| Changelog Added | Background transcription queue and NLM-locked worker |
| Changelog Changed | Default `lt transcribe`/`batch` submit through the queue |
| Design review | NFSv3 spool + NLM ownership + source reservations |
| Avoid | “JSON lease” / “rename-to-steal ownership” / “exactly-once Whisper” |

---

## 10. Related documents

| Document | Role |
|----------|------|
| [`SPEC-queue.md`](../SPEC-queue.md) v3 | Full specification |
| This file | Decision summary |
| Architectural review (session 2026-07-18) | NLM / reservation revisions accepted into v3 |

---

## 11. One-sentence summary

This is a **feature** that adds a durable NFSv3 transcription queue and a single **NLM-locked** worker, with permanent source reservations and idempotent publication — an **execution-model rework**, not a pure refactor and not a from-scratch rewrite of transcription itself.

---

## 12. Queue list reporting corrections (2026-11-03)

Task 037 review follow-up. Two edge cases were corrected in `lt queue list`:

| Finding | Decision |
|---------|----------|
| A UUID selection plus a nonzero `--offset` could silently hide the selected record. | **Reject** the combination with an actionable error. UUID selection is a single-record lookup, so nonzero offsets are incompatible; normal status/all-record pagination is unchanged. |
| `--origin` was accepted but ignored for UUID selection. | **Apply** the origin filter to the selected record. A mismatch produces an explicit empty result rather than silently returning the record. |

The governing rule is that filtering and pagination options must never be silently ignored. Implementation is in `src/local_transcribe/cli_queue.py`; regression coverage is in `tests/test_cli_queue.py`.

---

## 13. Deno is probed only on download paths (task 038, 2026-11-04)

**Decision.** The root Typer callback no longer runs any startup probe. Deno
availability is checked where a YouTube download actually happens:
`lt transcribe <URL>` (queue or `--direct`) and the legacy `--direct` batch
pipeline, which keep the prerequisite warning. Local-file transcription, all
`lt queue *` reporting/management commands, `lt worker *`, `lt cookies *`,
`lt version`, and help output never touch the probe.

**Why.** The callback-level check ran for every subcommand, so operators on a
host without Deno saw an install-guidance block before queue statistics, list
output, or version strings. That noise implied the queue depended on Deno, which
it does not: producers only write reservation/execution JSON and the worker owns
downloading. A missing Deno must never interfere with inspecting or managing
queue records.

**Preserved.** `lt doctor` still reports "Deno Runtime (YouTube)" as an optional
diagnostic check; `lt update` still fails clearly when Deno is not on PATH. No
package installation or system configuration was added to any code path. The
module-level `_startup_warnings_shown` flag was removed with the startup probe it
guarded.

**Verification.** `tests/test_deno_startup_warnings.py` simulates a host without
Deno and asserts (a) queue reporting/version/help output carries no Deno warning
and invokes no probe, (b) YouTube paths still warn, (c) local audio enqueue does
not probe, (d) `lt doctor` keeps the diagnostic. The suite fails on `origin/main`
(2 failures reproducing the bug) and passes here.

---

## 14. Producer paths never probe Deno, including `--no-wait` (task 039, 2026-11-04)

Within `lt transcribe <URL>`, the probe now
runs only when this session actually depends on a YouTube download: it moved from
the command entry to the queue **wait** path (`--no-wait` returns before it) and to
the `--direct` URL branch. Consequence: `lt transcribe <URL> --no-wait` is quiet, so
every producer-only invocation (queue add, batch enqueue, local files, `--no-wait`)
never probes Deno; a waiting or in-process YouTube transcription still warns.
Coverage: `test_transcribe_url_no_wait_does_not_probe_deno`,
`test_transcribe_url_wait_warns_without_deno`, `test_transcribe_direct_url_warns_without_deno`.
Version synchronized to **0.8.0** across `pyproject.toml`,
`src/local_transcribe/__init__.py`, `project_spec.md`, `CHANGELOG.md`, and
`docs/WHATS_NEW.md`; the release decision (merge/tag) remains with review.

---

## 15. Queue clients never probe Deno; queue-list tests isolate XDG (task 039 review corrections, 2026-11-05)

**Decision 1 — queue mode is Deno-free end to end.** The client Deno probe was
removed from the queue **wait** path as well as the producer paths. In queue
mode the remote worker performs the download, so `lt transcribe <URL>` (waiting),
`lt transcribe <URL> --no-wait`, `lt batch`, `lt batch --wait`, local files, and
all `lt queue *` commands never probe Deno. The probe now runs only where this
process downloads YouTube audio itself: `lt transcribe <URL> --direct` and
`lt batch --direct`. `lt doctor` keeps its optional diagnostic and `lt update`
keeps its hard requirement.

**Why.** Probing on the client while waiting was still wrong: the client only
observes queue state and may be a different host from the worker. A missing
client Deno install cannot affect a remote worker's download, and warning there
reintroduced the misleading implication that the queue depends on Deno.

**Actionability.** The wait outcome continues to print the worker's failure as
`category: detail` (for example `temporary_forbidden: ERROR: HTTP Error 403`),
and `lt queue show <UUID>` retains the stored error. Operators diagnose the
worker host with `lt doctor` / `lt queue doctor`; no worker execution behaviour
changed.

**Decision 2 — queue-list tests own their XDG configuration.** The task-037
queue-list tests now install an autouse fixture that points `XDG_CONFIG_HOME`
and `XDG_STATE_HOME` at the test's temporary directory. Application queue
identity validation is unchanged: an explicitly configured `expected_uuid` is
still enforced. The fixture prevents an operator's production config from
rejecting temporary queues with a UUID mismatch, and the tests pass under both
empty and production-shaped external configuration.

Coverage: `test_transcribe_url_wait_does_not_probe_deno`,
`test_transcribe_url_wait_surfaces_worker_failure`,
`test_batch_queue_wait_does_not_probe_deno`, plus the existing direct-path
warning tests and the queue-list suite under the autouse XDG fixture.
---

## 16. Ruff verification gate restored (task 040, 2026-11-06)

**Decision.** Correct all 413 pre-existing Ruff findings on `main` without
changing the enabled rule set, adding blanket suppressions, or weakening
`pyproject.toml`.

**Why.** Ruff 0.17's default rule set reports the repository's existing style and
typing debt (413 findings at `25b89f1`), so a zero-finding gate cannot be
restored by configuration changes without hiding real findings. The cleanup
therefore fixes the code and keeps the gate meaningful.

**Typer options.** Path-typed options now use `typing.Annotated`, with the
`typer.Option`/`typer.Argument` call inside the annotation and the actual default
on the parameter. This removes the `B008` false positive without suppressing it
and preserves every option name, default, and required flag.

**Exception handling.** Blind handlers were narrowed to the exceptions each call
can actually raise, and two best-effort probes use `contextlib.suppress`. Two
intentional boundaries — the `lt doctor` command and the per-video batch loop —
keep a targeted, justified `# noqa: BLE001` so a single failure still cannot
abort diagnostics or the batch. No blanket `noqa` was introduced; four
pre-existing broad-catch suppressions were removed.

**Small semantic corrections.** Invalid config root/`queue` values now raise
`TypeError` (the producer fallback in `queue_api` catches it as well); missing
auth profiles still raise `ValueError`. `WorkerLock.__enter__` annotates `Self`
imported under `TYPE_CHECKING`, which keeps Python 3.10 imports working without a
new runtime dependency. The duplicate CLI callback was renamed `app_callback`;
the console-script entry point remains `main`.

**Verification.** `uvx ruff check --config pyproject.toml src tests` → **0
findings** (baseline 413). Full suite: 298 passed, 11 skipped; the only baseline
difference was the documented concurrency timing flake. Version remains `0.7.0`;
no dependency or rule-config change.

---

## 17. Final v0.8.0 integration (task 041, 2026-11-06)

**Decision.** Combine tasks 039 and 040 on
`chore/0.8-final-integration` from `origin/main` @ `25b89f1` using two
`--no-ff` merge commits. No squash, rebase, or history rewrite is used, so both
reviewed lines remain individually auditable.

**Conflict resolution principle.** Conflicts are resolved by combining both
sides rather than preferring either branch:

- `__init__.py` keeps `__version__ = "0.8.0"` **and** the
  `contextlib.suppress` ROCm preload from task 040.
- `cli.py` keeps the Deno-free queue/producer paths from task 039 **and** the
  `app_callback` rename from task 040; the console-script entry point stays
  `main`.
- `cli_queue.py` keeps 039 positional `STATUS|UUID` filtering with default
  `limit=60`, `offset=0`, `sort=oldest` **and** 040 `Annotated` Typer options.
- `queue_store.py` keeps 039 `query_executions` filtering/sorting/pagination
  under 040's PEP 604 typing.
- `HANDOFF.md` retains both task histories.
- The Decision Journal is append-only: 039 §12–§15 are unchanged and the task
  040 Ruff section is renumbered from §12 to §16 so section numbers stay unique.

**Markdown hygiene.** Two lines introduced by task 039 used Markdown two-space
hard breaks, which `git diff --check` flags as trailing whitespace. They were
converted to CommonMark backslash hard breaks on the integration branch so the
diff gate is clean without changing rendering.

**Verification.** On the combined branch: targeted queue/Deno suite **99
passed**; full suite **342 passed, 11 skipped** under isolated XDG; Ruff **0
findings**; `uv build` produced **0.8.0** wheel and sdist; an isolated pipx
install reported **0.8.0**; disposable-queue operations verified positional
status filtering, UUID selection, stable pagination, and defaults
`limit=60/offset=0/oldest-first`. The host has no Deno, yet queue
inspection/enqueue stayed quiet while `lt transcribe <URL> --direct` still
emitted the Deno warning. No tests or Ruff configuration were weakened.

---

## 18. Three-host upgrade preflight is read-only and artifact-first (task 043, 2026-11-07)

**Decision.** Treat the 0.8.0 rollout to `nomnom`, `minion-26`, and `aether` as
a separate, explicitly authorized task. Task 043 only collects evidence and
proposes commands; it performs no install, service action, queue mutation, or
configuration change. Rollback artifacts must exist **before** any host is
upgraded.

**Why.** The three hosts are not interchangeable. They differ in OS, Python,
mount version, installed provenance, service role, and hardware. `aether` is the
sole NLM lock holder and is actively processing a live queue; `minion-26` runs
`ref-api` but no worker and mounts the queue over NFSv4.2; `nomnom` has no
`local-transcribe` install at all. A single generic upgrade command would
silently break at least one of them.

**Provenance is a prerequisite, not a detail.** `aether`'s 0.7.0 install points
at the deleted `file:///tmp/lt-branch`, so there is no on-host rollback wheel.
`minion-26`'s 0.7.0 install points at commit `25b89f1`, so a reproducible 0.7.0
wheel can be rebuilt from that commit. The preflight therefore requires an
installed-tree tarball on `aether` and a rebuilt wheel on both hosts before
cutover.

**ROCm injection is state, not dependencies.** `aether` carries injected
`ctranslate2 4.8.3`, `rocm-sdk-core`, and `rocm-sdk-libraries-gfx1151` packages
plus a preserved wheel cache. Because 0.8.0 has no dependency changes versus
0.7.0, the upgrade installs only the main package with `--no-deps` into the
existing venv and verifies the injected set afterwards. Recreating the venv
without re-injecting would silently downgrade the GPU path to CPU.

**Mount version gates roles.** `local-transcribe` expects NFSv3. `minion-26`
mounts `vers=4.2`, so it cannot be a worker and `queue doctor` will reject it.
Producer-only enqueue on NFSv4.2 is not validated by the tooling and is not
approved here. Remounting is a privileged, separately approved change.

**Ordering.** Rollback artifacts → `minion-26` (no worker, lowest risk) →
`aether` (idle window, sole lock holder) → `nomnom` (fresh install only if
needed). `ref` needs no upgrade: both `ref-api` and the pipx CLI already run
`1.6.12b1.dev129+g80c6e3791` from the audited wheel recorded at `5159878`.

**Explicit non-goals.** No worker is created on `nomnom` or `minion-26`. No
queue counters are reset. No archive files are edited. No `lt update`. No
release, tag, merge, or branch cleanup.

---

## 19. Review correction: task 043 gate failed; rollback is artifact-first (2026-11-07)

**Correction.** Section 18's conclusion that the required gate passed, and the
move of task 043 to `review/`, were wrong. The full suite fails on the branch
**and** on untouched `origin/main`. Task 043 is back in `wip/` as blocked, with
a local-only WIP marker, until the required checks pass honestly.

**Gate is failed, not passed.** In an isolated venv (Python 3.12.3, pytest
9.0.3) with isolated `XDG_*`/`HOME`, `python -m pytest -q` gives **7 failed,
335 passed, 11 skipped** in the default environment on ext4, on both branch and
baseline; with `NO_COLOR=1` on ext4 it gives **1 failed, 341 passed, 11
skipped**, again on both. A tmpfs run (1 failure on branch, 0 on baseline) is
diagnostic only and must not be cited as a pass. Three distinct classes:
six ANSI-output failures from `Console(force_terminal=True)`; one ext4
foreground-wait race in `test_wait_completed_via_foreground` caused by
`atomic_state_transition()` renaming before writing metadata; and one
nondeterministic concurrency flake. Baseline reproduction explains the failures
but does not make the gate pass. Fixing them is a separately authorized code
task; this documentation task changes no source or tests.

**Artifacts before upgrade.** Aether's rollback baseline is the captured
installed bytes (82 files / 876,760 bytes, source hashes, dist-info, shims,
interpreter, pipx metadata, injected ROCm packages, ROCm cache), not a rebuilt
0.7.0 wheel. A rebuilt wheel is not equivalent because its version matches;
equivalence must be proven by comparing source hashes and dist-info separately
from generated caches and metadata. Restoration uses a clean fresh venv rather
than extraction over upgraded site-packages, and must re-inject the pinned ROCm
packages. Restoration rehearsal is required future staging work and was not
performed.

**One version-aware upgrade method.** Clean replace with the exact pinned wheel:
`pipx uninstall local-transcribe` → `pipx install <0.8.0 wheel> --python
<pinned>` → re-inject pinned ROCm on Aether. All preservation checks precede
any production restart; explicit abort conditions apply; versions alone are not
a gate. The worker is stopped first, then the lock and `processing/` are
checked, to avoid the race between observing an idle worker and stopping it.
`worker.lock` contents and heartbeat are advisory only; `lslocks` proves lock
ownership. Historical ABRT/OOM events are separated from current failures and
are bounded evidence, not a new troubleshooting task.

**Host roles.** Minion's `ref-api`/`ref-cli` already match the candidate and stay
unchanged; `--queue-dir` does not override `expected_uuid`, so the `lt` fallback
cannot reach the production queue until the config is explicitly corrected, and
NFSv4.2 producer compatibility remains unresolved (no worker, no remount).
Nomnom's reported config disappearance is unsubstantiated (the listing belonged
to `~/.config/ref/`), the directory was not recreated, and a fresh CLI install
is a separate decision. Aether's queue progress is proven by full execution IDs
plus transcript files and hashes, not by lock-file contents.

**Status.** Blocked. A pushed blocked checkpoint is not approval; the task moves
to `review/` only when all required checks and correction criteria pass.
## 20. Pre-deploy gate remediation: atomic terminal metadata and generation claims (task 044, 2026-11-07)

**Numbering.** Sections 18 and 19 are reserved by the task-043 preflight
correction (`b6d504f`, not merged here). This section starts at 20 so the two
branches can be merged without renumbering.

**Terminal metadata is published with the state entry, not after it.**
`atomic_state_transition()` previously renamed `src` to the destination and then
wrote the final metadata. A concurrent reader could see the destination with
stale `processing` metadata and report `completed` with no `output_path` (the
ext4 foreground-wait failure). The primitive now writes the final document to a
unique temp, fsyncs it, and hard-links it to the destination in one step, then
unlinks the source. Directory membership remains the authority, collisions still
fail closed, and a crash between link and unlink leaves both names for recovery.
`locate_execution()`/`wait_for_execution()` additionally refuse to trust a
terminal directory entry whose embedded status does not match that directory,
which protects against legacy or interrupted entries.

**Recovery validates the proposed successor, then deletes.** When a crash leaves
two names for one execution, recovery must not choose a winner from filename
existence alone. `_recover_duplicates()` parses every same-named record, checks
JSON/schema, execution id against the filename, embedded status against the
directory, source identity, generation, `max_attempts`, and attempt counts, and
only then selects the unique reachable transition sink. A valid chain must have
exactly one sink and every record must reach it; malformed, conflicting, cyclic,
or unreachable copies are left intact and logged as
`Duplicate recovery left execution … intact`. `recover_processing()` and
`promote_retries()` skip unresolved ids so repeated recovery cannot lose records
or create duplicate execution. Valid transitions keep the earlier generation
safety: `pending → processing` increments attempts, `processing → retry/failed`
requires an error, cancellation preserves the pre-claim attempt count, and a
retry promotion preserves the retry's attempts.

**`keys/<source>.json` remains the sole reservation authority.** The earlier
`.advance` claim ledger is withdrawn: it created a second durable authority that
existing direct key-file readers and the ref reconciler do not consult.
`read_reservation()` now reads only `keys/<source-key>.json`, as SPEC §5.1 and
§6.4 require. Concurrent generation advances and repairs are serialized with a
short-lived advisory lock (`fcntl.lockf`) plus a per-path in-process thread lock
under `.locks/`. Lock files are coordination only, contain no queue state, and
are never removed; removing a lock file after release would let a waiter on the
old inode race a new opener on a new inode. A writer that bypasses the lock (an
older client) simply leaves its document in the keys file, and both the
application and direct readers observe that same document. Compare-and-swap
helpers re-read after writing and report a lost race instead of overwriting a
newer pointer.

**Claim and cancellation share one execution lock.** `worker.claim_execution()`
and `QueueStore.cancel_pending()` both take
`.locks/executions/<execution-id>.lock`. The first transition wins. If the claim
publishes `processing/` first, cancellation fails closed with a
processing-specific `QueueStoreError` and never publishes a contradictory
`cancelled/` record. If cancellation publishes `cancelled/` first, the claim
sees no pending source and returns `None`, so the worker does not execute the
job. An interrupted cancel that left both `pending/` and `cancelled/` is
resolved only when the cancelled successor validates against the pending record;
otherwise it raises `AtomicFileError` and leaves both files for inspection. No
sleep-based synchronization is used.

**Incomplete-reservation repair uses the keys authority.** After a forced
generation loses its pending execution record, a normal enqueue repairs the
pointer with `try_update_current_execution()` under the reservation lock. The
replacement becomes the current execution at the same generation, stays
claimable, and is not cancelled by an earlier same-generation claim. The repair
is verified through the real `QueueStore` lifecycle (enqueue → force → delete the
forced pending record → enqueue → claim).

**ANSI tests assert plain text.** Rich's `Console(force_terminal=True)` styles
captured output and can split literal substrings. The six affected tests strip
CSI/SGR escapes before asserting; every behavioral assertion and exit-code
check is unchanged. This is a test correction, not a change to CLI styling.

**Verification and release.** The fix is a patch release: metadata, changelog,
and release notes are synchronized to **0.8.1**. On the corrective tree the
targeted suite passed **134**, the full suite passed **368 passed, 11 skipped,
1 warning** in both default and `NO_COLOR=1` configurations, and the predefined
50-run ext4 concurrency stress passed **50/50**. Ruff, `compileall`, package
build, isolated CLI smoke, and an isolated pipx 0.8.0 → 0.8.1 upgrade all
passed. The new assertions fail **13 of 16** on the rejected source `fe18821`
(3 pass), proving they exercise the defects. Real NFSv3/NLM and GPU checks were
not run (no production queue or GPU test); the NFS tests skipped without
`LT_NFS_QUEUE_DIR`. No tag, publish, merge, deployment, or production
configuration change was performed. Local ext4 passes do not prove multi-host
NFS/NLM behavior.

---

## 21. Unresolved recovery excludes execution across selection and claim (task 044 correction, 2026-11-08)

**Decision.** Recovery's "unresolved" result is no longer only a warning emitted
by `recover_processing()`/`promote_retries()`; it is a live eligibility rule for
the worker lifecycle. An execution id with more than one state record (a
pending plus a retry, processing, or terminal counterpart, including a
malformed or conflicting copy) is ineligible even when the pending JSON itself
parses. Recovery leaves every conflicting copy intact, and both selection and
claim fail closed on it.

- `select_next_execution()` validates each pending document (filename,
  embedded status, schema, identity, generation, attempts) and excludes ids
  with any counterpart **before** priority ordering. A blocked high-priority
  pending record therefore cannot starve a healthy lower-priority job.
- `claim_execution()` re-loads the pending record under the shared execution
  lock, rechecks for any counterpart, and compares the caller's snapshot
  (source key, generation, attempts) with the record it is about to claim. A
  conflicting copy that appears between selection and claim is therefore
  excluded, and a stale snapshot is never claimed.
- A queue containing only blocked executions reaches the normal idle path
  (idle model maintenance, then the configured poll interval) instead of a
  tight select/claim-failure loop. `once=True` returns without processing.

No record is deleted, no attempt count is reset, and no winning state is
invented to make progress. Conflicting evidence remains for inspection.

**Compatibility correction (supersedes the readback wording in §20).** The
advisory lock coordinates cooperating writers only. The post-write readback in
`try_advance_generation()`/`try_update_current_execution()` detects a race that
happens before the readback (including a non-cooperating write that lands
inside the locked section), but it cannot detect a non-cooperating older writer
that writes `keys/<source>.json` after the readback. Section 20's statement
that the helpers "report a lost race instead of overwriting a newer pointer"
must be read with that limit. Direct key-file readers remain compatible with
the application because `keys/<source>.json` is still the sole authority, but
**mixed-version writer operation is an unresolved deployment constraint**:
older writers must not run concurrently with this version. No queue migration,
ref change, or production change is made to resolve it.

**Verification.** `tests/test_worker_unresolved_lifecycle.py` drives the real
`run_worker` lifecycle with a controlled job runner and disposable queues for:
malformed retry, conflicting retry generation/identity, malformed/conflicting
terminal, conflicting processing, a blocked high-priority job beside a healthy
pending job, a queue containing only unresolved jobs (bounded idle wait), and a
conflicting copy appearing between selection and claim. On the reviewed source
`60f774f` all nine cases failed (executed the unresolved job, starved the
healthy job, or entered a 201-selection tight loop). Details and full gate
results are recorded in task 044 and `HANDOFF.md`.

---

## 22. Task 044 approved and merged (2026-11-08)

**Approval.** ChatGPT approved feature head
`084d212364cc1e2c8cdbb8de9fd89baa08cde328` for the task-044 merge/cleanup
phase. The implementation was not redone.

**Final pre-merge gate.** On the approved feature tree (ext4 worktree,
unprivileged `nomnom`, isolated `HOME`/`XDG_*`/`TMPDIR`): canonical Ruff **All
checks passed**; full pytest **377 passed, 11 skipped, 1 warning**; `git diff
--check origin/main...HEAD` clean; `0.8.1` consistent across `pyproject.toml`,
`src/local_transcribe/__init__.py`, `project_spec.md`, `CHANGELOG.md`, and
`docs/WHATS_NEW.md`; secret scan of the branch delta **no matches**. Evidence:
`~/.local/share/local-transcribe/evidence/20261108T-gate044-merge/`.

**Merge intent.** Merge the complete feature branch into `main` with a normal
non-squash `--no-ff` merge. No history is rewritten or squashed.
`bff5ca6` (atomic terminal metadata), `e62b383` (claim/cancel serialization and
validated recovery), `6aff283` (unresolved-recovery exclusion), and the task
closure remain ancestors of `main`. Task 044 moves from `review/` to `done/`.

**Deployment is still not authorized.** The merge does not authorize a tag,
release, package publication, deployment, service action, or production change.
Production remains blocked by task 043 prerequisites (artifact staging, rollback
rehearsal, Minion config/identity, NFSv4.2 producer decision) and by the
mixed-version writer constraint in §21: older producers must not write
`keys/<source>.json` concurrently with 0.8.1.

## 23. Task 043 refresh: 0.8.1 artifact-first rollback and mixed-version cutover rule (2026-11-08)

**Candidate moved to 0.8.1.** The task-043 candidate is now `local_transcribe`
**0.8.1** at `f147340f9c6e4f36da10618c7abb947bd491fccb`. The task branch was
reconciled by a **normal merge** of `origin/main` into the branch (no rebase, no
force-push), preserving both histories; the head is
`1343b3badef6c199840a7451930ef892ed6fd95f`. The earlier 0.8.0 / `abdedbe`
candidate and its failed-gate conclusions are retained as history and marked
superseded, not deleted.

**Artifact built from the exact release commit.** The deploy artifact was built
from a detached worktree at `f147340`, not from the docs branch, so the shipped
bytes correspond to the release commit. Wheel
`local_transcribe-0.8.1-py3-none-any.whl` SHA256
`3b05384388bad18a1d2bdb3eadd2838c83256bda047eaf3fee04b76f4a16ff3d`; sdist
`b79124cf0b236e970c362bca6e4c6b5118f2c36438a65983e8da563fd9844004`. A later
verification build from the reconciled tree is content-identical (48/48 wheel
members) but has a different archive hash because wheel files embed timestamps;
the **staged** wheel remains the deployment artifact.

**Rollback is captured-bytes-first, not rebuilt-wheel-first.** A rebuilt 0.7.0
wheel (`bc6eae40...`) is used only as a representative rehearsal baseline and is
not claimed to equal installed production bytes. The authoritative rollback
source is the captured installed 0.7.0 tree (Aether
`62d4a74e...`, Minion `28e1e495...`) plus, on Aether, the preserved CTranslate2
ROCm wheel (`f4790b7c...`) and the ROCm SDK installed-trees tarball
(`12a1c8be...`, 890,062,815 bytes, 3,359 files). Both hosts rehearsed restoring
those captured bytes and then upgrading to 0.8.1 in disposable environments.

**Two rehearsal corrections are now required procedure.** First, `pipx inject`
**must use `--force`** when replacing the PyPI CPU `ctranslate2` with the ROCm
wheel; without it pipx reports "already injected" and leaves the CPU build in
place. Second, the HF `faster-whisper-tiny` cache is Xet-backed (`model.bin` is a
symlink to an out-of-directory blob), so offline rehearsals must copy a **flat**
model directory; copying only the model directory yields
`IncompleteSnapshotError`. The Aether ROCm rehearsal passed all four stages
(0.7.0 → 0.8.1 → 0.7.0 → 0.8.1) with `gpu_backend=amd-rocm`, one GPU, and a
non-empty transcript each time; production was verified untouched afterward.

**Mixed-version writer rule.** `keys/<source-key>.json` is the sole reservation
authority and is written only through `QueueStore.enqueue`/force/repair and the
`source_reservations` helpers. The worker claim path only reads reservations.
On the current hosts the only `keys/` writer is the Minion `lt` (manual and via
ref-api's external-CLI fallback); Aether's worker is a reader because
`watch_legacy_pending: false`; Nomnom has no producer. Therefore the cutover is:
**upgrade the Aether worker first** (it reads 0.7.0 records fine — a 0.8.1 scan
of 8,290 keys and 6,481 state records found 0 errors), then **quiesce Minion
producers, replace Minion `lt`, and restart `ref-api`**. A 0.7.0 producer must
never write concurrently with a 0.8.1 producer; do not add a second producer
host until it is 0.8.1, and do not run admin writes (`repair`/`import`/`force`)
during the window.

**Minion NFSv4.2 is acceptable for the producer role only.** `queue add` resolves
the path/UUID and publishes atomically; it does not call the worker's NFSv3/NLM
mount gate. NFSv3/NLM remains required for the worker role. Minion keeps
`expected_nfs_version: 3` as a deliberate worker-role guard even after fixing the
stale `queue.path`/`expected_uuid`, because producers ignore that field and the
guard prevents accidentally starting a worker on NFSv4.2. No production producer
write was made during the read-only phase; the post-cutover test URL is required.

**Gates and authorization.** The refreshed tree passed canonical Ruff, full
pytest (377 passed, 11 skipped in both color modes on ext4), diff check, version
consistency, build verification, and secret scan. Task 043 moves to `review/`.
Production cutover — service stop/start, pipx replacement, live config edit, or
a production test enqueue — remains **not authorized** and requires the explicit
window described in the task record.

## 24. Task 043 approved and merged as a preflight record (2026-11-08)

**Approval.** ChatGPT approved the task-043 preflight merge at remote feature
head `1758e4b9a4df9753a3d4a5b248dadb425f9120e4`, based on `origin/main`
`f147340f9c6e4f36da10618c7abb947bd491fccb`. The approval covers only the final
pre-merge gate, the `review` → `done` transition, a normal non-squash merge into
`main`, pushing `main`, branch/worktree cleanup, and lifecycle documentation. It
does **not** authorize production deployment.

**Final pre-merge gate (fresh, not reused).** On `nomnom`, unprivileged, in an
ext4 worktree with a fresh venv: canonical Ruff **All checks passed**; full
pytest **377 passed, 11 skipped, 1 warning**; `git diff --check` and
`git diff --check origin/main...HEAD` clean; version **0.8.1** consistent across
`pyproject.toml`, `src/local_transcribe/__init__.py`, `project_spec.md`,
`CHANGELOG.md`, and `docs/WHATS_NEW.md`; branch-delta secret scan reviewed with
no credential-shape match. Evidence:
`~/.local/share/local-transcribe/evidence/20261108T-gate043-merge/`.

**What is being merged is evidence, not a deployment.** The deploy artifact is
the 0.8.1 wheel with SHA256
`3b05384388bad18a1d2bdb3eadd2838c83256bda047eaf3fee04b76f4a16ff3d`. The Minion
rehearsal passed from both the representative wheel and the captured installed
0.7.0 tree, including upgrade, rollback, and re-upgrade on disposable queues.
The Aether ROCm rehearsal passed 0.7.0 → 0.8.1 → 0.7.0 → 0.8.1 plus a
captured-bytes restore, with `gpu_backend=amd-rocm`, one GPU, and a non-empty
transcript each stage. Production was verified untouched afterward.

**Remaining production limitations are unchanged.** Minion's live config is
still stale (path/UUID); Minion `lt` and the Aether worker remain 0.7.0; no
producer write was exercised against the production NFSv4.2 queue; and the
mixed-version writer rule still requires a quiesced, authorized cutover window.
This merge does not stop or start the Aether worker, change either host's pipx
environment, edit the Minion config, restart ref-api, enqueue into production,
change NFS/ROCm, tag, publish, release, or install anything on Nomnom.

**Merge and cleanup.** The complete feature branch was merged into `main` with a
normal non-squash, non-rewriting merge. After verifying the remote `main`, the
`done/` task location, task 044 still under `done/`, the 0.8.1 source version,
and the preflight ancestry, the feature worktree was removed, the local and
remote feature branch deleted, and the WIP marker removed. Durable
deployment/rollback artifacts and evidence were retained for the production
window.

## 25. Fast routine status and explicit, shared audits (PERF-FAST-STATUS, 2026-12-11)

**Decision.** Routine operational status must minimize filesystem operations, especially over NFS. Expensive validation and compatibility exports must be explicit, and shared data must not be scanned repeatedly.

**Context.** On minion-26 the production queue held 11,575 execution records and 9,503 completed executions. `lt status` previously opened and parsed every execution JSON, checked completed transcript files one by one, and repeated most of that work to regenerate `batch_status.json` every run. Measured medians were 21.18 s for the default command and ~10 s with compatibility output disabled. The workload is dominated by per-record network metadata and content reads, not by the number of queue states.

**Implementation rules.**

- Default `lt status` enumerates each state directory once with `os.scandir()` and counts `*.json` names. It does not sort, open execution records, stat individual entries, enumerate transcript directories, or check transcript files. It performs no compatibility write and states that transcript validation was not performed.
- Worker lock/slot/state reporting is preserved, including multi-worker slots. Status inspection disables the `processing/*.json` owner fallback so routine counting opens no execution record; slot lock metadata and diagnostic worker state supply the current job when available.
- `--validate` parses each completed execution at most once and resolves the expected transcript from the recorded authoritative `output_path`, falling back to the canonical publisher filename under the configured transcripts root only when no path is recorded. It issues one `os.stat()` per unique path and classifies present, missing, empty, non-regular, inaccessible, or unreadable-record outcomes. It never parses transcript JSON.
- `--write-compat` is opt-in and reuses the same scan, execution cache, and transcript-probe cache as `--validate`. `--no-write-compat` remains accepted. Compatibility schema and per-source rank/updated-at selection are preserved.
- A missing or unreadable state directory is reported as `unavailable` with its error and excluded from the total. Directory counts are a live view, not a transactional snapshot while workers are active.
- The existing compatibility publisher (`JsonStatusStore`/`safe_write_json`) is not atomic (it truncates and rewrites in place). This deficiency is recorded rather than silently changed in this performance task.

**Consequences.** Normal status is bounded by six directory enumerations and runs in under a second on the measured NFS queue. Auditing and compatibility export remain available but intentionally cost one read per required execution and one metadata lookup per unique transcript. Integrations that assumed `lt status` wrote `batch_status.json` must opt in with `--write-compat` or continue using `lt report`.

**Out of scope.** No database, cache, background indexer, new dependency, queue/transcript filename change, migration, worker scheduling/lock/reservation/generation change, or unrelated refactor. The separate missing-transcript completion observation is not repaired here.

## 26. Coordinator corrections for fast status: deterministic compat, visible legacy worker, real upgrade gate (PERF-FAST-STATUS correction, 2026-12-13)

**Decision.** Three corrections are required before task 045 can leave review.

1. **Compatibility selection must not depend on `scandir()` order.** `_build_compat_statuses()` selects the maximum of an explicit total key `(rank, updated_at, STATE_DIRS precedence, execution filename)`. This preserves the original behaviour — states in `STATE_DIRS` order over `sorted(glob("*.json"))` with `updated_at >=` replacement — without sorting a directory. Equal-rank, equal-timestamp records therefore always select the same execution regardless of enumeration order.
2. **Available worker execution information must be displayed.** When lock or slot metadata omits `current_execution_id`, the diagnostic `worker_state.json` fallback is reflected into the active worker used by the formatted lines and active-worker payload. The CLI and summary data show the same id. `processing/*.json` is still never opened by routine status.
3. **Upgrade evidence must come from an actual pipx package upgrade.** `lt update --dry-run` does not exercise the local Python package upgrade and is not acceptable evidence. The gate builds the 0.9.0 baseline from `main` and the corrected 0.10.0 wheel, installs 0.9.0 into an isolated `PIPX_HOME`/`PIPX_BIN_DIR`, upgrades that existing installation to 0.10.0, verifies both the CLI and installed metadata (`pipx list`, `pipx runpip ... show`, `importlib.metadata`), and runs `lt status` smoke tests through the upgraded executable. Production pipx is not modified.

**Consequences.** Compatibility output is reproducible under NFS directory-order changes. Legacy lock-backed workers no longer hide a known job id in status output. Release/upgrade claims for this task are backed by a real 0.9.0 → 0.10.0 isolated pipx transition rather than a dry-run probe. These corrections add no processing-record reads and do not change the fast default path: production default status remained ~0.66 s median with 6 state scandirs, 0 execution reads, and 0 transcript probes.

## 27. Worker execution attribution: lock metadata is authoritative; shared diagnostic state is legacy-only (PERF-FAST-STATUS correction, 2026-12-13)

**Decision.** When a modern worker slot's own lock metadata does not contain `current_execution_id`, status reports the execution as unknown. It must not fill the gap from the shared `worker/state.json`. Shared diagnostic execution state is used only for the pre-0.9 exclusive worker, where `worker.lock` proves a single writer.

**Context.** Multiple modern workers write the same diagnostic `worker/state.json`. Injecting that value into whichever slot is missing an id can attribute one worker's job to another. Slot lock metadata is per-slot and is the authority; `worker/state.json` is informational only per SPEC §9.5–9.6.

**Implementation rules.**

- The diagnostic fallback is gated on `legacy_lock == "exclusive"`. That branch still enriches the formatted worker line and active-worker payload.
- Modern slots use only their slot lock metadata. A missing id renders as `job=-` in worker lines and `None` in the active-worker payload.
- No directory scans, `processing/*.json` reads, caches, or dependencies are added.
- A regression test holds two modern slots, one without an id and one with `other-worker-exec`, and writes shared state pointing at the occupied slot. It asserts the missing slot remains unknown and the shared id is not attributed to it.

**Consequences.** Status can display fewer execution ids in a transient modern-worker state, but it cannot misattribute one worker's job to another. Default status remains cheap: production median 0.68 s, 6 state scandirs, 0 execution-content reads, 0 transcript probes.

## 28. v0.10.0 production preflight: technical gates pass, Nomnom verification blocks cutover (DEPLOY-PREFLIGHT-0100, 2026-12-15)

**Decision.** Do not approve or execute the v0.10.0 production cutover from this preflight. Keep Task 046 in `wip/` with the local-only WIP marker. The technical candidate gates passed, but required three-host discovery cannot verify Nomnom; the unresolved host state is a fail-closed blocker. The proposed cutover/rollback procedure is recorded in `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md` and is **not authorized** for execution.

**Blocked fact.** From both Minion and Aether, `ssh -o BatchMode=yes -o ConnectTimeout=5 nomnom 'hostname; id'` fails with `draeician@nomnom: Permission denied (publickey,password).` (exit 255). Minion `~/.ssh/config` has no Nomnom alias; DNS resolves `nomnom.draeician.com` to `192.168.22.50`; Tailscale lists `100.69.237.110 nomnom`. The production queue's `worker/slots/slot-1.lock` contains stale metadata naming Nomnom PID 1434777 acquired 2026-11-20, and `queue.id` says `created_by: nomnom`. The lock is not currently held, but that does not prove Nomnom has no `lt` install, worker, producer, or compatible-status consumer. No SSH/config/key/service change was attempted.

**Preflight results (sanitized evidence under `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/`, outside Git).**

- Candidate built from clean `git archive 910937e...` with offline existing tooling: wheel `b0d6fd78...d330c6`, sdist `07ee7e13...b2a82`; 44/44 wheel `.py` files match commit; deps unchanged. Full isolated gate: targeted status 34 passed; full suite 413 passed, 12 skipped; canonical Ruff 0.17.6 all checks passed; compileall and offline build exit 0.
- Fresh rollback baselines captured for Minion 0.8.1 (`d4ef974b...`) and Aether 0.9.0 (`00b715ef...`) installed trees plus config copies mode 0600; Aether injected ROCm (`ctranslate2 4.8.3`, `rocm-sdk-* 7.13.0a20260515`, libhsa `97fbbeda...`) captured host-locally including ~848 MiB trees tarball. Provenance matched installed file hashes to `b3cf22ee` (Minion) and `42d12b25` (Aether).
- Isolated offline pipx rehearsals passed upgrade -> rollback -> re-upgrade with captured-tree hash verification on both hosts. Minion 0.8.1 -> 0.10.0 -> 0.8.1 -> 0.10.0 exercised queue CLI, default status (no compat write), opt-in compat, and real `ref-api` venv external `lt` producer path. Aether 0.9.0 -> 0.10.0 -> 0.9.0 -> 0.10.0 preserved ROCm and passed local GPU transcription at every stage (`gpu_backend=amd-rocm`, one GPU, non-empty transcript), using disposable queues while production worker PID 4159715 and config stayed untouched.
- Real NFSv3 cross-host lab (Minion/Aether) passed: 0.8.1 exclusive lock mutually blocks 0.9/0.10 shared and slot locks; 0.9/0.10 shared/slot workers coexist across hosts; per-job claim locks block competing claims/recovery while held; after holder SIGKILL recovery returns interrupted job to retry when attempts remain or failed when max attempts exceeded, clearing claim token/lease; lock files are retained. Minion pytest NFS lab 11 passed. Minion NFSv4.2 disposable-queue producer lab passed (`init/add/stats/list/status`, no compat default write) while `queue path` reports the expected NFS version mismatch; Minion remains producer-only on NFSv4.2 with `expected_nfs_version: 3` retained as worker-role guard.
- Candidate 0.10 default `lt status` on the production queue was read-only and cheap: 5 runs 0.680-0.725 s (median 0.703 s); 0 execution JSON opens/stats in strace; one directory open per state dir; no `batch_status.json` access/write (sha256 stayed `d9151de1...`, 3,740,814 bytes, mtime 2026-12-11); only existing lock files probed via `O_RDWR|O_CREAT|O_APPEND` with no metadata change; output reports `Transcript validation: not performed`, worker lock held/shared, slot 0 aether PID 4159715.

**Important constraints.** Minion `/opt/md2` is NFSv4.2 while its config says `expected_nfs_version: 3`; keep producer-only and do not alter mounts/config. Aether `/opt/md2` is NFSv3 for the worker. Do not run installed 0.8.1 `lt status` on production (auto-writes `batch_status.json`). Do not run mixed-version producers or delete lock files. Documentation still has stale single-exclusive-worker/Nomnom-worker-host assumptions in `SPEC-queue.md`, `project_spec.md`, `AGENTS.md`, `docs/QUEUE_OPERATOR.md`, and early sections of this journal; recorded in Task 046, not modified by this preflight.

**Next action.** Coordinator must provide an authorized read-only Nomnom verification (or explicit scope/attestation decision), resolve residual constraints (Minion NFSv4.2 producer-only, config `max_workers` reporting mismatch, stale compat/queue metadata, mixed-version writer rule), and then explicitly authorize any production change window before executing `docs/QUEUE_UPGRADE_v0.10.0_RUNBOOK.md`.

**Follow-up (2026-12-15, §29).** Drae supplied the operator-verified Nomnom inventory; the Nomnom blocker above is resolved for planning. The task remains `wip` pending the Nomnom-local §8 rehearsal and a separate authorized change window. See §29.

## 29. Nomnom inventory accepted; rollback compatibility and restart history; cutover remains WIP (DEPLOY-PREFLIGHT-0100 follow-up, 2026-12-15)

**Decision.** Accept Drae's operator-supplied Nomnom read-only inventory and
include Nomnom in the proposed 0.10.0 upgrade as a **manual producer only**;
keep its `local-transcribe-worker.service` **disabled** and do not modify SSH
configuration. Nomnom is 0.9.0 under pipx (Python 3.12.3, pipx, ref-cli
installed), no running worker, no active ref-api/refwatch, no transcription
timer/cron, NFSv3 hard/TCP, correct production queue path/UUID,
`queue.max_workers: 2`; Aether is the sole active production transcription
worker. Task 046 remains `wip/` with the local-only WIP marker because the
Nomnom-local artifact verification/backup/isolated upgrade-rollback-re-upgrade
procedure (runbook §8) cannot be executed from Minion/Aether and has not yet
been run, and production cutover still requires a separate authorized change
window. No production upgrade, service/config change, worker activation,
merge, tag, publish, release, lock deletion, queue mutation, or `batch_status`
regeneration was performed.

**Additional preflight results (sanitized evidence under `BASE/`, outside Git).**

- **Rollback compatibility — PASS.** In a fresh disposable NFSv3 queue under
  the shared lab root (`rollback-compat-20261215T063333Z`), candidate 0.10.0
  enqueued local-audio jobs and its isolated worker completed `010a` with a
  non-empty transcript (record sha256 `397d3d12...`), leaving `010b` pending.
  Restoring the captured 0.9.0 tree (`sha256sum -c baseline-sha256.txt` 44
  files OK) and running the 0.9.0 worker completed the 0.10-created pending
  `010b` while the 0.10-completed `010a` record stayed byte-identical. The
  0.9.0 producer enqueued `090c` and the 0.9.0 worker completed it; Minion's
  restored captured 0.8.1 tree (43 files hash-verified) read the 0.10/0.9
  records via `queue stats/list/show` and enqueued `081d`, which the 0.9.0
  worker completed. Final queue: 4 completed, 0 failed/pending/retry; all
  transcripts non-empty; production config/worker PID/`NRestarts=30`/
  `batch_status.json` hashes unchanged. Evidence:
  `BASE/rollback-compat-aether/`, `BASE/rollback-compat-minion/`,
  `BASE/evidence/rollback-compat-checksums.txt`. Concurrent mixed-version
  producer writers remain forbidden.
- **Aether `max_workers: 2` status correction — PASS.** Read-only candidate
  0.10 default status with an isolated config matching Aether's
  `queue.max_workers: 2` reported `Worker cap: 2` and **`Active workers: 1/2`**
  (slot 0 host=aether PID 4159715), no compat write, `batch_status.json`
  unchanged. The earlier isolated Minion-like config lacking `max_workers`
  reported 1/1 and is not Aether's expected cutover/rollback output
  (`BASE/evidence/prod-status-max2.txt`). Proposal only: standardize
  `queue.max_workers: 2` across Minion, Aether, and Nomnom; no config edits
  during preflight (Minion remains producer-only on NFSv4.2).
- **Aether restart history — investigated, not stable.** Service is active
  PID 4159715 since `2026-12-14 22:24:44 UTC` with no restart during ~8h of
  observation, but `NRestarts=30` is historical: 74 exit-code, 37 OOM-kill,
  and 36 core-dump failures across the journal; restart counters reset across
  manager stretches and current manager PID 2659 reached 30 at
  `2026-12-14T22:24:44Z`. Recent pre-restart core-dumps (Dec 7/11/14 at
  17:09/20:20/22:24) show ROCm/HIP `Memory Fault Error` in
  `thrust::...__parallel_for` `__fill` kernels followed by illegal memory
  access/`hipErrorIllegalAddress` and SIGABRT; older failures include OOM
  kills (~25-26 GiB peaks) and exit-code failures. Evidence mirrored to
  `BASE/evidence/aether-worker-restarts*.txt`. Do not claim historical
  stability; monitor for new restarts/GPU faults rather than assuming the
  upgrade fixes or causes them.
- **Lock-probe caveat preserved.** Routine status probes lock paths with
  `openat(..., O_RDWR|O_CREAT|O_APPEND, 0666)`; existing production lock files
  were unchanged, but running status on a queue missing expected lock files can
  create empty lock files. Do not run it there; never delete lock files.
- **Nomnom-local procedure prepared.** Runbook §8 specifies local artifact
  SHA256 verification, read-only precheck, 0.9.0 baseline tree/config backup
  mode 0600, isolated environment seed, disposable-queue 0.9.0 -> 0.10.0 ->
  0.9.0 -> 0.10.0 rehearsal with captured-tree hash checks, no-compat default
  status check, production invariant checks, and handoff. It must be executed
  locally on Nomnom by Drae/local OpenCode agent; task stays `wip` until
  evidence is reviewed.

**Next action.** Execute runbook §8 on Nomnom (manual producer only; worker
stays disabled; no production queue writes), return sanitized evidence to the
coordinator, review residual constraints (manual-producer quiescence,
`max_workers: 2` proposal, Minion NFSv4.2 producer-only, historical Aether
ROCm/OOM restart risk, 0.8.1 status write hazard, stale queue metadata), and
only then authorize a separate production change window. Do not merge, tag,
publish, deploy, restart workers, or modify production from Task 046.

## 30. Nomnom-local §8 rehearsal passed; task 046 moved to review, cutover still unauthorized (DEPLOY-PREFLIGHT-0100, 2026-12-15)

**Decision.** Accept the Nomnom-local runbook §8 rehearsal as **PASS** and move
Task 046 from `wip/` to `review/` for coordinator verification. Production
cutover remains **not approved and not authorized**; a separate explicit change
window is still required. The delegated Nomnom-local rehearsal was executed
locally on `nomnom` by OpenCode — ArliAI DeepSeek on 2026-12-15; no production
package, config, service, mount, SSH, queue, or compatibility artifact was
changed on any host. No merge, tag, publish, deploy, or worker activation was
performed.

**Evidence (sanitized; host-local under `nomnom:BASE/`, outside Git).**

- **Artifacts verified on Nomnom:** wheel sha256
  `b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`,
  sdist `07ee7e1316d95d0b8516f8cfefa8a6268e9851bdef81b6c4284125d10c4b2a82`,
  `SHA256SUMS` `33d5cfa85578ebfbc2f14e645b167e6ee6968c268f3e7e57da2dcc73fbd1e86a`;
  `sha256sum -c SHA256SUMS` both OK.
- **Read-only precheck matched invariants:** `lt version`/`--version`/
  `importlib.metadata`/`pip show` all 0.9.0; pipx 1.4.3; Python 3.12.3; worker
  service `disabled` (exit 1) / `inactive` (exit 3); no active
  local-transcribe/ref-api/refwatch processes; no transcription timer/cron;
  `/opt/md2` NFSv3 `hard,tcp,local_lock=none`; correct production queue
  path/UUID (`8c6fc098-8cbe-41ae-9689-dd759797a582`, `created_by: nomnom`) and
  `max_workers: 2`; config sha256
  `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87`
  unchanged; `batch_status.json` sha256
  `d9151de18e48f783c2885509c8dc0566e23be812969c2f1d206dfbda01e5d00e`
  unchanged; queue counts pending 0, processing 0, retry 0, completed 9634,
  failed 258, cancelled 1816; direct expected test reservation keys absent;
  compatibility consumer scan `none`; 0.9.0 `lt status` was not run on
  production.
- **0.9.0 baseline captured host-local (outside Git):** protected config copy
  mode 0600 (`rollback-nomnom/config.yaml`), installed tree tarball sha256
  `a131dd5e23f49a4133682190dd0493faa7a998ceab42bf892d8a867e955b06bc`,
  `baseline-sha256.txt` 96 entries verified OK (exit 0), pipx metadata, shim,
  shebang, freeze, and pip-show captured.
- **Isolated rehearsal PASS:** disposable `PIPX_HOME`/`HOME`/`XDG_*`/`TMPDIR`
  and disposable queue; explicit path guards before every removal/replacement;
  `--no-deps --no-index`; staged from a read-only copy. CLI `lt version`,
  `lt --version`, `pip show`, and `importlib.metadata` matched at every stage:
  0.9.0 -> 0.10.0 -> 0.9.0 -> 0.10.0; captured-tree hash checks passed at both
  0.9.0 stages; non-`local-transcribe` dependency inventories identical across
  all stages. 0.9.0 enqueued `ccccccccccc` (`ba11d0d4...`), 0.10.0 enqueued
  `ddddddddddd` (`8a3b55e9...`), rolled-back 0.9.0 read 0.10 records and
  enqueued `eeeeeeeeeee` (`baf7b0db...`), and final 0.10.0 listed all 3 pending
  records. Default 0.10.0 `lt status` exited 0, wrote **no** `batch_status.json`,
  reported `Transcript validation: not performed`, and took 0.31 s / 0.30 s;
  explicit `--validate --write-compat` wrote non-empty JSON (`dict 2` then
  `dict 3`; sha256 `d8f72732...` / `a80bf56e...`). Isolated env removed after
  explicit guards.
- **Final production invariants unchanged:** 0.9.0 CLI/metadata/`pip show`;
  installed tree matches `baseline-sha256.txt`; production `pipx_metadata.json`
  identical; config sha256/stat and `max_workers: 2` unchanged; NFS mount
  unchanged; worker service disabled/inactive; no active
  local-transcribe/ref-api/refwatch processes; queue counts unchanged;
  shim/shebang unchanged; `batch_status.json` sha256/stat unchanged; expected
  test reservation keys absent. `commands.tsv` has 270 logged commands; only
  nonzero exits are the expected `systemctl is-enabled`/`is-active` checks
  (1/3), each asserted; `failure.txt` empty; `RESULT.txt` PASS. No SSH/config/
  node change and no network package install.
- **Harness note:** two earlier local runner attempts failed fast before the
  passing run (ANSI color grep and dependency-filter regex issues), with
  production re-verified unchanged and failed isolated envs removed after
  path guards; logs preserved as `evidence/nomnom-rehearsal-attempt{1,2}-failed-*`.
  The authoritative passing run is `evidence/nomnom-rehearsal/`.

**Consequences.** All preflight rehearsals (Minion, Aether, real NFSv3
cross-host lab, rollback compatibility, and Nomnom-local §8) are now passed
and recorded. Task 046 is in `review/` pending coordinator verification of the
Nomnom evidence and residual constraints (Nomnom manual-producer quiescence,
`queue.max_workers: 2` standardization proposal, Minion NFSv4.2 producer-only,
historical Aether ROCm/OOM restart risk, 0.8.1 status compatibility-write
hazard, rollback semantics, stale queue metadata). Production remains 0.9.0 on
Nomnom/Aether and 0.8.1 on Minion; cutover still requires a separate authorized
change window before any production execution.

## 31. Task 047 v0.10.0 production cutover acceptance failure and rollback (DEPLOY-0100, 2026-12-15)

**Decision.** Treat the failed production end-to-end acceptance test as a
cutover abort trigger under the authorized failure procedure, preserve all
evidence and queue records, quiesce producers, and roll back restored hosts
using captured trees. Aether and Minion rollback checks passed; Nomnom remains
at 0.10.0 with manual producers suspended and requires local operator rollback
before any producer resume. Task remains in `wip/`; no merge, tag,
publication, or application code change occurred.

**Aether upgrade/smoke and production test.** Aether entry gate passed
`2026-12-15T16:40:13Z`; exact offline 0.10.0 wheel upgrade succeeded with
baseline 52/52, pinned wheel `b0d6fd78...`, ROCm pinned packages/libhsa intact,
config `e4d37bcd...`, and isolated disposable-queue GPU smoke PASS
(`amd-rocm`, one GPU, non-empty transcript, no CPU fallback, clean stderr/
journal). Production worker restored 16:49:26 PID 4193014 slot 0; five timed
default status runs 436–555 ms, `Worker cap: 2`, `Active workers: 1/2`, no
compat write; Minion `ref-api` resumed 16:52:55 PID 1737423 `/health` OK with
unchanged environment/config.

Exactly one authorized production test was submitted via Minion ref-api
`POST /urls` at 17:03:25Z: `youtube:ScMzIvxBSi4` (HTTP 200, status `added`,
execution `3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f`). Pre-submission checks found
no reservation, queue record, transcript, reference, or show-notes job for
that source. Reservation `keys/youtube__ScMzIvxBSi4.json` was created
17:03:32. The Aether 0.10 worker downloaded 94.32 s audio (754,172 bytes) and
automatically attempted transcription three times; every attempt failed
publish validation with `TranscriptPublishError: 'transcript' is empty`
(terminal `failed/3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f.json`, attempts 3/3,
`transcription_failed`, no output transcript). Audio was non-silent by level
(`mean_volume -15.9 dB`) but yielded no transcribed speech. No GPU/ROCm/OOM/
ABRT error or restart occurred (`NRestarts=0`). Acceptance failed because no
successful non-empty record/transcript was produced; the single job's automatic
retries and terminal failed record were preserved, `references.md` retains the
queued placeholder row, and failed queue count is 259. No manual delete,
purge, retry, repair, or record edit was done.

**Rollback evidence and result.** Quiesced Minion `ref-api` at 17:11:07
(inactive/dead; `refwatch` active PID 2176; Nomnom manual freeze remains) and
stopped Aether worker cleanly at 17:11:10 (no lock holders, lock files
preserved). Aether restored from captured 0.9.0 tree (`00b715ef...`), baseline
52/52 OK, metadata `169dc7b2...`, CLI/metadata 0.9.0, full freeze matches
baseline, config `e4d37bcd...` and ROCm/libhsa unchanged; restored 0.9.0 worker
active PID 1683 at 17:13:13 with expected shared/slot-0 locks, state
`aether-1683` slot 0 current null; isolated restored-0.9 GPU smoke PASS
(`gpu_runtime_ok=true`, `gpu_backend=amd-rocm`, non-empty transcript, empty
stderr, clean journal). Minion restored from captured 0.8.1 tree
(`d4ef974b...`), baseline 51/51 OK, metadata `6d2bd194...`, CLI/metadata
0.8.1, full freeze matches baseline; original config restored from protected
rollback copy (`bc415d3a...`, size 150/mode 664; 0.10 config `5cff2b4d...`
preserved outside Git as pre-rollback evidence); NFSv4.2 unchanged; `ref-api`
remains stopped; no 0.8.1/0.9.0 status run on production. Queue UUID/counts,
failed test record (`e30a56f8...`), reservation (`a703b4cf...`), lock files,
and `batch_status.json` (`d9151de1...`) preserved unchanged. Evidence:
`BASE/evidence/cutover-20261215T1639Z/` and
`BASE/evidence/rollback-20261215T1711Z/`.

**Nomnom and next action.** Nomnom remains 0.10.0 with manual producers
suspended and worker disabled; remote Nomnom/SSH changes remain forbidden.
Local operator must execute runbook §5 step 6 using host-local
`nomnom:BASE/rollback-nomnom/` artifacts and verify invariants, keeping
producers quiesced. Minion `ref-api` and Nomnom manual producers must not
resume until all three hosts are restored to intended versions (runbook step
7). Do not retry/repair/purge the failed production record without separate
authorization. STOP for coordinator review.

## 32. Task 047 rollback recovery and restored production availability (DEPLOY-0100, 2026-12-15)

**Decision.** After coordinator acceptance of the Nomnom rollback checkpoint
and confirmation that all three hosts were back to original versions, complete
the rollback recovery by verifying Minion 0.8.1 and Aether 0.9.0 state,
preserving queue invariants, starting Minion `ref-api.service`, and confirming
health and restored production availability. Record this as a **successful
rollback recovery**, explicitly distinct from the **unsuccessful v0.10.0
deployment**, which remains aborted after its sole authorized acceptance test
produced an empty transcript. Task remains in `wip/`; no re-upgrade, package
replacement, worker restart, queue repair, new test job, merge, tag, or
publication was authorized or performed.

**Verification and recovery result.** Branch `chore/deploy-v0.10.0` was verified
at remote `773e1fffa5ae621536fe46ea7f4c6b06cdd7b739` (`Already up to date`,
local HEAD matched) with local-only ignored `.local-transcribe-wip` retained.
Evidence: `BASE/evidence/recovery-20261215T1841Z/`. Minion reported CLI/
metadata 0.8.1, installed tree baseline 51/51 OK, full freeze matches baseline,
original config `bc415d3a...` (size 150/mode 664; no `max_workers`), NFSv4.2
unchanged, no worker unit/process/lock holder; `refwatch` active PID 2176.
Aether reported CLI/metadata 0.9.0, baseline 52/52 OK, full freeze matches
baseline, config `e4d37bcd...` (size 269/mode 664), NFSv3 unchanged, ROCm
stack unchanged (`ctranslate2 4.8.3`, `rocm-sdk-core` and
`rocm-sdk-libraries-gfx1151` `7.13.0a20260515`, libhsa `97fbbeda...`); restored
0.9.0 worker active PID 1683 (`NRestarts=0`) holding only expected shared
`worker.lock` + exclusive `slot-0.lock`, state `aether-1683` slot 0, journal
clean of ROCm/HIP/ABRT/OOM/GPU errors. Queue UUID
`8c6fc098-8cbe-41ae-9689-dd759797a582`, counts at pre-start (pending 0,
processing 0, retry 0, completed 9634, failed 259, cancelled 1816), preserved
failed test record `e30a56f8...`, reservation `a703b4cf...`, lock files, and
`batch_status.json` `d9151de1...` were unchanged. No older `lt status` was run
against production and no test job was submitted.

**Restore and live availability.** Minion `ref-api.service` was started at
`2026-12-15T18:44:47Z` (active/running/enabled, MainPID 1811307,
`NRestarts=0`); `/health` returned HTTP 200 `status: ok`; original
`ref-api.env` (`c74ef198...`) and process `REF_*` environment matched exactly;
external `~/.local/bin/lt` reported 0.8.1 and ref-api's venv could not import
`local_transcribe`; `refwatch` remained active PID 2176. Starting `ref-api`
resumed normal producer traffic and restored 0.9.0 worker consumption (expected
restored availability, not an unauthorized queue change or manual test): by
`18:52:19Z` live counts were pending 5, processing 1, retry 1, completed 9637,
failed 259, cancelled 1816, with new normal jobs completing and one normal
retryable yt-dlp HTTP 403 rate-limit retry. Preserved failed test record,
reservation, and `batch_status.json` hashes remained unchanged; only Aether
PID 1683 and expected locks were present; no new ROCm/GPU errors or additional
workers appeared. Production availability is restored at original versions
(Minion 0.8.1, Aether 0.9.0, Nomnom 0.9.0 per accepted rollback checkpoint);
the record remains in `wip/` for coordinator review and STOP.

## 33. Task 047 failed test-source investigation (DEPLOY-0100, 2026-12-15)

**Decision and classification.** The failed acceptance job
`youtube:ScMzIvxBSi4` (execution `3ae4d3b8-f5c4-4ba5-9f6f-cfb72b1f006f`) is
classified **`Unsuitable test audio`**. The downloaded audio is non-speech
placeholder audio, and isolated 0.9.0 and 0.10.0 behaved identically on the
failed source and a verified spoken-word fixture. There is no 0.10.0
regression and no shared transcription limitation for normal speech. Task 047
remains in `wip/`; no production package, service, queue, retry, repair,
application-code, or additional production-test action was taken by this
investigation. Preserved failed record (`e30a56f8...`) and reservation
(`a703b4cf...`) were unchanged at `2026-12-15T19:50:26Z`.

**Evidence and findings.** Evidence root outside Git:
`BASE/evidence/investigation-20261215T1919Z/`. Original retained Aether audio
`ScMzIvxBSi4.mp3` (mp3float 48 kHz stereo, 754,172 bytes, 94.285 s) sha256
`8c7341660a8f1e7ecc1fed325c4b61597155ef1e748e8a7a746fa299d03b3904` matches
source metadata describing a `Placeholder Video` made with Final Cut Pro X for
website mockups (placeholder/lipsum/lorem tags). Signal analysis: RMS -13.55
dBFS, spectral centroid median 52.9 Hz, 300–3400 Hz energy ratio median
0.0087; Silero VAD measured `duration_after_vad = 0.0 s` of 94.285 s in both
versions. Source diff `42d12b2..910937e` changed only `__init__.py`, `cli.py`,
`queue_reporting.py`, `transcript_publish.py` (canonical filename helper only),
`worker_slots.py` (`processing_owner_fallback` only), and `pyproject.toml`;
no download, decode, VAD, model-selection, transcription, or job-option code
changed. Isolated `v090` (0.9.0 tree from rollback tarball) and `v010` (0.10.0
wheel) venvs used the same Minion dependency base (Python 3.14.4,
`ctranslate2 4.8.5`, `faster_whisper 1.2.1`), identical medium model
(`model.bin` sha256 `9b45e100...`), CPU `int8`, automatic language,
`beam_size=5`, default VAD true, and identical audio bytes.

**Direct and worker comparison.** Medium/default VAD true returned zero
segments and empty transcript on the failed MP3 in both versions; VAD false
returned only the same low-confidence `" Thank you."` hallucination at 90–92 s
(`no_speech_prob 0.8688`, `avg_logprob -0.9638`) in both; tiny with VAD
true/false returned zero segments in both. A new ffmpeg `flite` voice `rms`
fixture `known_speech.wav` (16 kHz mono pcm_s16le, 7.01 s, sha256
`0cadccb471a6d331319f11de8fcc746d817091ab58a534c6aef901d159790bfc`) with
expected text `The quick brown fox jumps over the lazy dog. This is a clear
speech sample for transcription testing.` was transcribed exactly by both
versions; prior `speech.wav` (`78b2c88f...`) also produced identical output in
both. Disposable NFSv3 worker queues (removed after evidence capture) completed
`known_speech.wav` in 1/3 attempts with the exact transcript in both versions,
while `ScMzIvxBSi4.mp3` entered retry 1/3 with
`transcription_failed: 'transcript' is empty` and no published output in both,
reproducing the production `TranscriptPublishError` traceback. The production
test selected an unsuitable placeholder source; v0.10.0 behavior matches
v0.9.0 and the deployment remains aborted/unsuccessful and rolled back. STOP
for coordinator review.

## 34. Task 047 attempt 2 prevalidation and Minion checkpoint (DEPLOY-0100, 2026-12-15/16)

**Decision and scope.** Attempt 2 resumed from verified remote HEAD
`257d075c431a18bf6a0b72164dc4274e54a9f4bb`, retained the ignored local-only
`.local-transcribe-wip` marker, and reused the verified 0.10.0 wheel sha256
`b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6` (source
`910937e75fbe68ba6e8b638d983d7da1f931d001`) with no rebuild, version bump,
code, or dependency change. Evidence root outside Git:
`BASE/evidence/attempt2-20261215T2213Z/`. Production remained untouched
through prevalidation and fresh entry gates.

**Acceptance-source prevalidation passed before production interruption.**
`youtube:B-zN3MbwFTg` (`Journey and Trip - English In A Minute`, BBC Learning
English, 65 s) was absent from production reservations/transcripts/queue;
manual `en-GB` captions and the official BBC transcript agreed exactly
(expected text sha256 `07911119...`). Downloaded on Aether with
production-like yt-dlp `2026.08.19` flags (Minion lacks `ffmpeg`/`ffprobe`;
nothing installed); preserved MP3 fixture 629,804 bytes, 65.085542 s, sha256
`9d9ce993b294164e73729300e6ebcf683ddf1673eecf98c2f0aa7ac2a1839bad`.
Isolated 0.10.0 CPU/int8 medium probe on Minion (`ctranslate2 4.8.5`,
`faster_whisper 1.2.1`) produced 11 non-empty segments, detected `en`
0.9995, `duration_after_vad` 62.352 s, 137/145 expected words matched
(94.48%; differences `Sian`→`Sean` twice, `weekend`→`weekends`, punctuation/
quote normalization). A disposable NFSv3 worker queue on Aether (isolated
`nice -n 10`, HOME/XDG/scratch, extracted 0.10.0 wheel, Python 3.13.7,
yt-dlp `2026.08.19`, `ctranslate2 4.8.3`, medium CPU/int8, unique queue UUID
`d9942cb0-...`) enqueued and completed execution
`8cc96857-09df-4d6d-94af-58a9a4926cec` in 1/3 attempts, publishing
speech-matching transcript sha256 `ffaa305e...`; queue/scratch removed after
copy. CPU/int8 was used instead of production Aether ROCm GPU to avoid
competing with production; backend difference documented. During scratch
setup, the Aether mirrored staging wheel at `BASE/dist` was accidentally
removed by scratch wheel cleanup and restored byte-identically from Minion
`BASE/dist` with matching sha256; staging-only, no production file/service/
queue affected.

**Fresh entry gates and Nomnom freeze passed.** Minion gate
`2026-12-15T22:25:16Z`: `0.8.1`, Python 3.14.4, baseline 51/51 OK, non-local
freeze diff empty, config `bc415d3a...`, NFSv4.2 mount, `ref-api` active PID
1811307 and `/health` OK, `refwatch` active PID 1894512, no worker unit,
queue UUID `8c6fc098-8cbe-41ae-9689-dd759797a582`, counts pending 17/
processing 1/retry 0/completed 9658/failed 259/cancelled 1816; preserved failed
test record `e30a56f8...`, reservation `a703b4cf...`, and acceptance absence
matched; artifacts/rollback verified. Aether gate `22:26:37Z`: `0.9.0`,
Python 3.13.7, baseline 52/52 OK, freeze diff empty, config `e4d37bcd...`
(NFSv3 hard/TCP, path/UUID, `max_workers: 2`), injected `ctranslate2 4.8.3`,
ROCm `7.13.0a20260515`, libhsa `97fbbeda...`; worker active PID 1683
`NRestarts=0`, only expected locks held by 1683, journal/kernel scans no
ROCm/HIP/ABRT/OOM/GPU errors; counts pending 16/processing 1/completed 9659/
failed 259/cancelled 1816. Nomnom local preflight was coordinator-mediated
(no SSH): technical gates passed (`0.9.0`, 96/96 hashes, deps, rollback,
wheel sha, config/UUID/NFSv3/`max_workers: 2`, worker disabled/inactive, no
active local producers/ref/timers/cron), evidence
`nomnom:BASE/evidence/attempt2-nomnom-preflight-20261216T0027Z/`; Drae
explicitly confirmed manual submissions suspended. Coordinator disclosed and
accepted as non-blocking an accidental Nomnom-local 0.9.0 `lt status`
compatibility-file write (unquoted heredoc); production queue/locks/compat
unchanged; local evidence/file preserved without cleanup. Current
`batch_status.json` baseline had changed under normal restored traffic to
sha256 `c67329e03d1f6f94912ee921800b0ceb66e5e6fc0dfa5aa261e7b7dc8cc9c2ef`
(3,792,914 bytes, mode 664, mtime `2026-12-15 13:00:40 UTC`) and was tracked
fresh.

**Quiesce and Minion upgrade passed.** Queue drained before mutation at
`2026-12-16T01:21:00Z` (pending 0, processing 0, retry 0; completed 9675,
failed 260, cancelled 1816; worker current null). Minion `ref-api.service`
stopped cleanly at `01:21:36Z` (exit 0; inactive/dead MainPID 0,
`Result=success`, `ExecMainStatus=15`); `refwatch` remained active PID
1894512; waiting `ref` PID 1290459 had no queue/transcript handles. Exact
offline `pipx install --force --pip-args="--no-deps --no-index"
"$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"` exit 0 at `01:22:44Z`;
CLI/metadata `0.10.0`, Python 3.14.4, `ctranslate2 4.8.5`,
`faster_whisper 1.2.1`, only 0.10.0 dist-info, non-local freeze diff empty,
pipx metadata updated, shim unchanged. Only authorized config change at
`01:24:12Z`: added `queue.max_workers: 2` (diff one line; YAML semantics only
that addition), config sha `bc415d3a...`→`5cff2b4d...` matching the prior
authorized 0.10 config baseline. Five timed default `lt status` runs at
`01:24:52Z` exited 0 with empty stderr in `699.0/664.2/649.2/685.5/670.0 ms`,
reporting Total 11,751, counts 0/0/0/9675/260/1816,
`Transcript validation: not performed`, `Worker cap: 2`, `Active workers:
1/2`, slot 0 aether pid 1683 job `-`; `batch_status.json` unchanged
`c67329e0...`, transcripts-root listing unchanged, locks unchanged,
`lt queue stats` exit 0, `lt queue path` exit 0 with expected NFSv4.2
mismatch. Preserved failed record `e30a56f8...` and reservation `a703b4cf...`
unchanged; acceptance absent. Final snapshots confirm Minion `ref-api`
inactive/`refwatch` active, Aether `0.9.0` worker active idle `NRestarts=0`,
queue idle, only shared/slot-0 locks held by PID 1683. Task 047 remains in
`wip/`; no Aether upgrade, Nomnom remote change, production acceptance
submission, additional worker, dependency install, ROCm/NFS/SSH change, queue
mutation, merge, tag, publication, or branch cleanup occurred. STOP for
coordinator review before Aether Phase 3 and final acceptance.

## 35. Task 047 attempt 2 Nomnom upgrade checkpoint (DEPLOY-0100, 2026-12-16)

**Decision and scope.** Proceeded with the explicitly delegated Nomnom-local
0.10.0 upgrade only after re-verifying fresh entry gates at
`2026-12-16T02:56:38Z` from branch/HEAD/origin
`chore/deploy-v0.10.0` / `a6fade0df02e70b49c1ac681d6b05c2a0f3c9610`. Evidence
outside Git:
`nomnom:BASE/evidence/attempt2-nomnom-cutover-20261216T0253Z/`. Preserved the
prior attempt-2 preflight incident evidence and the incident-affected local
file `/home/draeician/references/transcripts/batch_status.json` untouched
(`bd19ea1a...`).

**Entry gates passed before mutation.** Installed `0.9.0`; 96/96 baseline
hashes OK; rollback artifacts verified (tree tar.gz `a131dd5e...`, config
`f5823f6c...`, pipx metadata `95ea8f0b...`, baseline `cda25a15...`);
dependency inventory exact rollback match (55 lines / 54 non-local); config
sha256 `f5823f6c56aded237daba1e9c75029194f027458a4bb89fb585e1385929a3a87`
with production path/UUID/expected NFSv3/`max_workers: 2`; NFSv3
hard/TCP/local_lock=none; worker service disabled/inactive MainPID 0; no active
local producers/ref services/timers/cron; queue UUID
`8c6fc098-8cbe-41ae-9689-dd759797a582` with counts pending 0, processing 0,
retry 0, completed 9675, failed 260, cancelled 1816, total 11751; keys 13555;
worker aether-1683 host aether pid 1683 slot 0 active current null; preserved
failed record `e30a56f8...` and reservation `a703b4cf...` unchanged;
acceptance source `youtube:B-zN3MbwFTg` absent; production `batch_status.json`
`c67329e03d1f6f94912ee921800b0ceb66e5e6fc0dfa5aa261e7b7dc8cc9c2ef` unchanged.

**Staging deviation.** `BASE/dist` did not exist at task start. The existing
verified staging wheel, sdist, and `SHA256SUMS` at
`/tmp/opencode/nomnom-task046` matched recorded hashes (`b0d6fd78...`,
`07ee7e13...`, `33d5cfa8...`; `sha256sum -c` OK), were copied into
`BASE/dist`, and used for the mandated upgrade path. This was staging
restoration of the already verified candidate, not a rebuild or code/
dependency change.

**Upgrade and verification passed with timing deviation documented.** Exact
offline command `pipx install --force --pip-args="--no-deps --no-index"
"$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"` exited 0
(`2026-12-16T02:57:36Z`–`02:57:40Z`), installing `0.10.0` under Python 3.12.3.
CLI, importlib.metadata, module `__version__`, and `pip show` report `0.10.0`;
only `local_transcribe-0.10.0.dist-info` present (96 files); non-local freeze
unchanged (54 lines, sha256 `7580e462...`); pipx metadata updated
`95ea8f0b...`→`2646e3c6...`; shim unchanged `9515280e...`; config
byte-identical `f5823f6c...`; NFS unchanged; production `batch_status.json`
unchanged `c67329e0...`; transcripts-root listing unchanged and only
`batch_status.json` matching `batch_status*`, confirming no default
compatibility write; preserved home incident file unchanged. Final queue clone
audit showed zero counts delta, identical state manifest `4e781714...`, keys
manifest `f830d26a...`, unchanged locks/worker/UUID, unchanged failed
record/reservation, and absent acceptance source. Worker service remained
disabled/inactive; no active producers/ref/consumers.

**Status benchmark and deviation.** One untimed warm-up (1,947.173 ms) preceded
the designated five timed default `lt status` runs: `414.275, 406.896, 405.749,
412.485, 424.704 ms`, all <2 s, exit 0, stderr empty, with expected
authoritative queue output, `Worker cap: 2`, `Active workers: 1/2`, slot 0
aether pid 1683 job `-`, and no compatibility write message. Two earlier
attempted five-run sets failed the <2 s threshold on cold-cache run 1 only
(`2,300.113 ms` then `412.854/409.526/524.497/437.297 ms`; `2,218.851 ms` then
`430.577/438.275/402.677/397.747 ms`); all runs exited 0 with empty stderr and
correct output. Raw failed sets are preserved under `status-runs/` and
`status-runs-set2/`; the passing steady set is under `status-runs-steady/`.
The deviation is recorded for coordinator review rather than hidden or
discarded.

**STOP boundary.** Task 047 remains in `wip/`. Minion and Nomnom are verified
at `0.10.0`; Aether remains at `0.9.0` worker active idle PID 1683; Nomnom
worker service remains disabled/inactive and manual submissions remain
suspended; Minion `ref-api` remains stopped. No Aether upgrade, dependency/
config/queue/worker/producer change, SSH/NFS change, merge, tag, publication,
branch cleanup, or unrelated cleanup occurred. STOP for coordinator review
before Aether Phase 3 and final acceptance.

## 36. Task 047 attempt 2 Aether cutover, acceptance, and final verification (DEPLOY-0100, 2026-12-16)

**Decision and scope.** Proceeded with attempt 2 Aether cutover, isolated
disposable-queue ROCm speech smoke, restoration, exactly one controlled
acceptance request, and final verification from verified branch/HEAD/origin
`chore/deploy-v0.10.0` / `06c3adad9bb079b5d2e1d51f74bd09b58e6a056a`.
Evidence outside Git:
`BASE/evidence/attempt2-aether-cutover-20261216T0356Z/`. Reused the verified
0.10.0 wheel sha256
`b0d6fd78cf9d71d2799084c5a95234771d1c52887da3d3581ded2eb927d330c6`
(source `910937e75fbe68ba6e8b638d983d7da1f931d001`) without rebuild/version
bump/application/dependency/ROCm/NFS/SSH changes.

**Nomnom timing exception.** Drae explicitly accepted the observed Nomnom
cold-cache `lt status` deviations (`2,300.113 ms`, `2,218.851 ms`) recorded in
`nomnom:BASE/evidence/attempt2-nomnom-cutover-20261216T0253Z/`. The exception
applies only to those observed Nomnom results; all original failed measurement
sets and the passing steady-state set are preserved. It does not weaken any
other gate: Minion and Aether final status runs were still required to pass
strictly under 2 s with every measurement retained. Nomnom remains `0.10.0`
with worker `disabled`/`inactive` and manual submissions suspended, per its
approved local evidence; no SSH/remote access was used.

**Aether entry gate, upgrade, and smoke passed.** Entry gate at
`2026-12-16T03:57:19Z`: 0.9.0 baseline 52/52 OK, non-local freeze diff empty,
config sha256
`e4d37bcddbc8a03471264cdcb7b57e470a072d4f33ff8e6972b75d34e1e5c299`
matching rollback copy with `max_workers: 2` and NFSv3 expectation, injected
`ctranslate2 4.8.3`, `rocm-sdk-core`/`rocm-sdk-libraries-gfx1151`
`7.13.0a20260515`, libhsa `97fbbeda...`, NFSv3
hard/TCP/local_lock=none, queue counts 0/0/0/9675/260/1816 and keys 13555,
worker PID 1683 holding only shared `worker.lock` + exclusive `slot-0.lock`,
preserved failed record/reservation/compat unchanged, acceptance absent.
Stopped worker cleanly at `03:58:45Z` with lock release and mode-0600 config
baseline; exact offline command
`pipx install --force --pip-args="--no-deps --no-index" "$BASE/dist/local_transcribe-0.10.0-py3-none-any.whl"`
exit 0 at `03:59:03Z` (Python 3.13.7). Post-install: CLI/metadata/module
`0.10.0`, only 0.10.0 dist-info, non-local freeze diff empty, config/shim/
ROCm/libhsa preserved, GPU probe `amd-rocm`, queue/compat unchanged.
Disposable-queue smoke under unique NFSv3 queue with isolated env passed:
execution `303f08e2-aa72-4cd1-916c-e1da3b64842d`, completed 1/3 attempts,
worker `aether:16405` slot 0, medium model explicit `device=rocm
compute_type=auto`, exact 18/18 word match to verified `known_speech.wav`,
ROCm maps/probes `amd-rocm`, production queue/compat/records untouched,
cleanup `cleanup_ok`.

**Restoration passed.** Aether worker restored unchanged at `04:06:01Z`:
active/running/enabled PID 18380 `NRestarts=0`, state `aether-18380` slot 0
current null, locks only shared `worker.lock` + exclusive `slot-0.lock`,
cap 2/active 1/2, config `e4d37bcd...` unchanged. Minion `ref-api` restored
unchanged at `04:08:21Z`: active/running/enabled PID 2118744 `NRestarts=0`,
`/health` HTTP 200 version `1.6.12b1.dev157+gce7329976`, `ref-api.env` sha
`c74ef198...` mode 600 and process env matched, ref-api venv cannot import
`local_transcribe`, external `lt` shim points to pipx 0.10.0; `refwatch`
remained active PID 1894512.

**Single controlled acceptance passed.** One request submitted through
Minion's actual ref-api production path at `04:10:33Z`–`04:10:40Z`: `POST
http://127.0.0.1:8000/urls` for
`https://www.youtube.com/watch?v=B-zN3MbwFTg`, curl exit 0, HTTP 200,
`TIME_TOTAL=6.621771`, `status:"added"`, execution
`06650af0-f0bc-47e4-a247-c90b4ceaf9b0`; reservation
`keys/youtube__B-zN3MbwFTg.json` sha `5cae1132...`. Completed record sha
`d2b579aa...` shows origin `ref`, priority 20, status `completed`, attempts
1/3, worker `aether:18380` slot 0, created `04:10:38Z`, started `04:10:43Z`,
completed `04:10:52Z`, error null, medium/auto/auto, output path
`/home/draeician/references/transcripts/B-zN3MbwFTg.json`. Worker maps/fds and
runtime probe confirmed `amd-rocm` (`libamdhip64.so.7`, `libhipblas.so.3`,
`libhipblaslt.so.1`, `librocblas.so.5`, `/dev/dri/renderD128`, `/dev/kfd`,
`gpu_backend=amd-rocm`, runtime ok, resolve `cuda/float16`), `NRestarts=0`,
journal/kernel clean since upgrade. Published transcript valid non-empty JSON
962 bytes sha `ffaa305e...` at shared and Aether paths with correct metadata/
duration and generation `1` archive matching; NFS server clock offset
explains apparent pre-existing mtime. Independent BBC speech comparison: 145
expected vs 144 actual words, 137 matched (94.48%), documented differences
`Sian`→`Sean` twice, `weekend`→`weekends`, punctuation/quote/speaker-label
normalization, plus minor punctuation vs prevalidation CPU while wording
identical. Post-acceptance queue 0/0/0/9676/260/1816, keys 13556, single
acceptance record/key/transcript; preserved failed record/reservation and
compat unchanged; no retry/substitution/manual repair/duplicate.

**Final verification passed.** Minion: 0.10.0/Python 3.14.4/ctranslate2
4.8.5/config `5cff2b4d...`; `ref-api` PID 2118744 active/enabled
`NRestarts=0`, `refwatch` PID 1894512 active; health OK/env matched/no import;
no local worker unit. Five timed default status runs:
`670.320, 701.584, 759.356, 690.164, 732.306 ms`, all exit 0, stderr empty,
<2 s; authoritative Total 11752, counts 0/0/0/9676/260/1816, validation not
performed, cap 2, active 1/2, slot 0 aether pid 18380 job `-`, no compat
write; stats/path exit 0 (accepted NFSv4.2 found-4/expected-3 warning). Aether:
0.10.0/Python 3.13.7/ctranslate2 4.8.3/ROCm preserved/config `e4d37bcd...`;
worker PID 18380 active/enabled `NRestarts=0`, state `aether-18380` slot 0
current null, locks only shared+slot-0 by 18380, ROCm maps/fds/runtime probe
`amd-rocm`, NFSv3 hard/TCP/local_lock=none, kernel clean and journal
startup/logging/yt-dlp/idle unload only. Five timed default status runs:
`522.367, 482.928, 455.269, 439.112, 458.298 ms`, all exit 0, stderr empty,
<2 s with same expected output; stats/path exit 0. Cross-host before/after
manifests identical and unchanged: state records sha `7f1a9eb1...` (11,752
lines), reservations sha `46df06da...` (13,556 lines), metadata TSV unchanged,
transcripts-root listing sha `f6cdc2a0...`; compatibility `batch_status.json`
unchanged `c67329e0...` mode 664 size 3,792,914 same mtime, only
`batch_status.json` matches `batch_status*`; preserved failed record
`e30a56f8...` and reservation `a703b4cf...` unchanged. Minion final
validation had two offline harness parsing failures only (rich-table/comma
parsing and listing path typo); raw five runs preserved, no extra runs, final
corrected offline validation passed. Aether pre-status inline probe wrong
helper name (`ImportError` preserved; corrected runtime probe saved);
acceptance monitor missed brief processing window and Aether-side marker
writes failed harmlessly due missing Aether `acceptance/` dir, with evidence
captured instead; neither affects result.

**STOP boundary.** Task 047 updated and moved from `wip/` to `review/` with
internal status `review`; ignored local-only `.local-transcribe-wip` retained.
All three hosts are at `0.10.0` per verified evidence (Nomnom cited from
approved local evidence with worker disabled/inactive and manual submissions
suspended); Aether worker active idle PID 18380, Minion `ref-api` active PID
2118744 and `refwatch` active PID 1894512; queue/compat/preserved-record
invariants intact. No application source, tests, dependency, version, ROCm,
NFS, SSH, queue mutation, merge, tag, publication, or branch cleanup changes
occurred. STOP for coordinator review.

## 37. Task 047 coordinator approval and final closure (DEPLOY-0100, 2026-12-16)

**Decision: APPROVED — production deployment attempt 2 succeeded; task
closed.** Coordinator review approved branch `chore/deploy-v0.10.0` expected
HEAD `b42d66930e06e45fcb25e0d1a8083d3d36da2ef1` against expected `main`
`06a6f8786ec2326b5b00261f853d16848d64c82c` and authorized final closure:
documentation updates, task move to `done/`, closure commit/push, normal
non-squash merge into `main` without history rewriting, pushing/verifying
`main`, removing local/remote feature branches and the task-specific WIP
marker, and final state verification. Verified fetched branch/main state,
clean working tree, and a documentation-only diff (task 047, `HANDOFF.md`,
`docs/QUEUE_DESIGN_DECISIONS.md`; no application, tests, dependency, or
version changes).

**Closure record.** Coordinator approval of successful attempt 2 deployment
was recorded in task 047, `HANDOFF.md`, and this journal: Minion/Aether/Nomnom
verified at `0.10.0` (Nomnom from approved local evidence with the
Drae-accepted cold-cache timing exception limited to observed Nomnom results),
Aether ROCm smoke and single controlled acceptance passed, final verification/
five-run status gates passed, and queue/compat/preserved failed-record
invariants remained intact. Task 047 moved from `review/` to `done/` with
internal status `done`.

**Nomnom manual submissions.** Drae may resume normal Nomnom manual
submissions. Nomnom remains at `0.10.0` with worker service
`disabled`/`inactive`; closure made no host, service, configuration, or queue
changes.

**Evidence and constraints.** All deployment, rollback, incident, acceptance,
sanitized evidence, and host-local artifacts are preserved; rollback artifacts
retained. Closure pushed a documentation-only commit on `chore/deploy-v0.10.0`,
merged the approved branch into `main` with `--no-ff` (normal non-squash merge,
no history rewriting), pushed/verified `main` ancestry, removed the local and
remote feature branches and the local-only `.local-transcribe-wip` marker, and
verified final `main` HEAD, clean working tree, completed task location, and
branch cleanup. No application changes, version bump, package rebuild, release
tag, package publication, service restart, queue mutation, or host
configuration changes were performed. **Task 047 CLOSED.**

## 38. Task 048 Aether ROCm worker stability investigation (ROCM-STABILITY-048, 2026-12-16)

**Decision: read-only investigation completed; no production changes; STOP for
coordinator review.** Branch `investigate/rocm-worker-stability` from `main`
`f431c04d2df5ff9ec9db661c6662ad1c1137ce97`; sanitized report
`docs/QUEUE_ROCM_WORKER_STABILITY_048.md`. Raw/sensitive host evidence remains
outside Git under the Task 048 artifact staging evidence directory.

**Baseline / final.** Aether remained healthy throughout: v0.10.0, Python
3.13.7, faster-whisper 1.2.1, ctranslate2 4.8.3, rocm-sdk-core 7.13.0a20260515,
backend `amd-rocm`, worker PID 18380 started 2026-12-16T04:06:01Z,
`NRestarts=0`, `Result=success`, `Restart=on-failure` 10s, no drop-ins,
resource limits infinity, baseline VmHWM ~2.36 GiB/swap 0, final MemoryPeak
~2.30 GiB/swap 0; config sha `e4d37bcd...`, `max_workers: 2`, NFSv3 hard/TCP;
`strata` PID 104831 (since Oct 30 19:51:44) ~66.95 GB VRAM/100% GPU, worker
~255.7 MB VRAM; NFS clock offset ~6h07m documented and clocks untouched.
Queue baseline 0/0/0/9678/260/1816 (pending/processing/retry/completed/failed/
cancelled), cap 2, active 1/2; final 76–85 pending/1 processing/9684 completed
from normal producer/worker activity (not investigation mutation); preserved
failed record `e30a56f8...`, reservation `a703b4cf...`, config, compatibility
export unchanged.

**Findings.** Retained worker journal deduplicates to 147 unique systemd failure
events: 74 Oct 19 config exit-code failures (`QueuePathError` missing queue
path; resolved, not ROCm); 29 early Oct 20–24 systemd OOM kills with 1.6–2.1G
service peaks and missing kernel context (cause unresolved; one 62.1M event
uncertain); 8 kernel-confirmed high-memory OOM kills Oct 31/Nov 5/Nov 19 with
worker anon-rss 24.6–27.3 GiB, total-vm 61–63 GiB, `oom_score_adj:200`,
24.7–26.8G systemd peaks + 4.7–6.6G swap, tied to three ~9.4–9.9h audio jobs
retried 3x (long-audio correlation; exact allocator unproven; strata started
just before series); and 36 ROCm/HIP core-dumps Oct 28–Dec 14 (Dec 7=6,
Dec 11=1, Dec 14=3) with identical ROCm `Memory Fault Error` in CTranslate2
Thrust `__fill` kernel, `CUDA failed ... illegal memory access` (23) or
`device free failed: hipErrorIllegalAddress` (13), SIGABRT, 36 matched kernel
amdgpu page-fault clusters (10 lines each = 360), zero GPU resets/timeouts,
no retained cores; 35 retry/1 failed recovery. Idle unload not necessary or
sufficient (32/36 blocks had unload, 4 none; crashes predate strata). Source:
v0.10.0 did not change worker loop/model cache/transcriber/job-runner/hardware
behavior vs v0.9.0; idle unload drops reference only; worker catches Python
exceptions only and relies on systemd restart; NLM claim locks/recovery work.
**Safest next diagnostic steps after approval, one variable at a time:** retain
a coredump on next incidental fault; read-only provenance check of pipx ROCm
7.13 SDK vs mapped `/opt/rocm-7.2.0` library; isolated long-audio RSS
characterization later. Do not bundle runtime changes.

**Concurrency recommendation.** Keep effective Aether worker concurrency at
one active worker. Do not start a second worker while `strata` holds ~67 GB
VRAM/100% GPU and ROCm/HIP fault plus long-audio OOM risk remain. Concurrency
was not shown to cause past incidents (single active worker), but two workers
would multiply host-memory/GPU worst cases. If a hard guardrail is desired,
lower `max_workers` 2→1 alone in a separately approved change, not bundled with
ROCm/CTranslate2/idle-unload/strata changes.

**Task state / STOP.** Documentation-only commit pushed on
`investigate/rocm-worker-stability`; Task 048 moved to `review/` with internal
status `review`; raw evidence preserved outside Git, ignored local-only WIP
marker never staged. **STOP for coordinator review.** No implementation,
remediation, merge, release, or branch cleanup.

## 39. Task 048 coordinator review corrections: evidence quality and observation reconciliation (ROCM-STABILITY-048 correction, 2026-12-16)

**Decision: apply documentation-only evidence-quality corrections from coordinator
review; no production changes; Task 048 remains in `review/`; STOP for coordinator
review.** Corrections apply across `docs/QUEUE_ROCM_WORKER_STABILITY_048.md`,
`.crules/tasks/review/048-rocm-worker-stability.md`, `HANDOFF.md`, and this
append-only journal (existing §38 preserved unchanged).

**Corrections recorded.**
1. **Final health observations reconciled:** `15:06:33Z`–`15:06:47Z` is a
   separate interim interactive read-only observation (not saved as standalone
   evidence, PID 18380 healthy `NRestarts=0`, MemoryCurrent `653,737,984` B,
   MemoryPeak `2,298,322,944` B, swap 0; queue first read pending 76/processing
   1/retry 0/completed 9684/failed 260/cancelled 1816, second read pending 85,
   active job `4bd5ecf7-...`). The persisted final snapshot
   `analysis/final-health-snapshot.txt` was captured `2026-12-16T15:27:04Z`
   (PID 18380 healthy `NRestarts=0`, MemoryCurrent `675,065,856` B,
   MemoryPeak `2,298,322,944` B, swap 0; queue pending 351/processing 1/retry
   1/completed 9691/failed 262/cancelled 1816, cap 2, active 1/2, slot 0 job
   `87eebbe0-...`, state hash `0cbf7854...`); preserved failed record
   (`3ae4d3b8-...` sha `e30a56f8...`), reservation `a703b4cf...`, config
   `e4d37bcd...`, and compatibility `c67329e0...` unchanged. No observation
   after `15:27:04Z` is claimed; exact cause of the two additional failed and
   one retry queue counts was not captured.
2. **Coverage after the 12:53 UTC raw-log cutoff clarified:** raw worker journal
   and application log content ends `2026-12-16T12:53:10Z`; raw kernel content
   ends `2026-12-16T04:27:49Z`; there is no continuous post-cutoff raw stream.
   Post-cutoff evidence is limited to supplemental point-in-time captures
   `queue/before-snapshot.txt` (`14:15:18Z`),
   `baseline/tool-availability-and-service.txt` (`14:15:18Z`),
   `baseline/host-os-gpu-identity.txt` (`14:16:30Z`),
   `baseline/packages-runtime-process.txt` (`14:16:30Z`),
   `baseline/memory-gpu-consumers-queue.txt` (`14:16:30Z`),
   `baseline/rocm-libraries-and-wrapper.txt` (`14:18:02Z`),
   `logs/retention-and-sizes.txt` (`14:23:34Z`),
   `coredump/coredump-and-apport-inventory.txt` (`14:24:43Z`),
   `baseline/other-gpu-consumer-and-system.txt` (`14:32:08Z`), unsaved
   interactive `15:06:33Z`–`15:06:47Z`, and `analysis/final-health-snapshot.txt`
   (`15:27:04Z`). These support point-in-time statements only; no continuous
   incident coverage between 12:53:10Z and 15:27:04Z is claimed.
3. **Idle-unload findings qualified:** results are recorded log-line presence/
   absence only: 32 of 36 core-dump process blocks contain at least one recorded
   `Unloading idle model` line and 4 contain none; every block contains recorded
   `Running yt-dlp CLI` starts; each crash followed last recorded yt-dlp start
   by ~12s–42min. Absence of a recorded unload line is not proof no unload
   occurred; no control group or statistical test was performed, so these
   observations do not establish an association or support causal exclusion.
4. **GPU utilization attribution corrected:** `rocm-smi` reports device-wide GPU
   use 100%; KFD per-process VRAM allocation is ~66.95 GB
   (`66,947,043,328` B) for `strata` PID 104831 and ~255.7 MB
   (`255,729,664` B) for worker PID 18380, while per-process GPU utilization/
   occupancy is `UNKNOWN`/not measured. Device-wide GPU use is not attributed to
   `strata` alone.
5. **Reproducible methodology and manifest preserved outside Git:** under
   `/home/draeician/.local/share/local-transcribe/deploy-artifacts/20261215T0040Z-v0.10.0/evidence/task048-rocm-stability-20261216T1410Z/`,
   `analysis/methodology.md`, executable `analysis/reproduce_incident_analysis.py`,
   output `analysis/reconciliation-results.txt`, and full 19-entry
   `evidence-sha256-manifest.txt` (manifest sha256 `ad1949c4...`) are retained
   but not committed. The reproduction script reads raw worker/kernel journals,
   extracts unique systemd failures, groups process blocks, checks signatures/
   page-fault/OOM sets, and joins each core-dump failure to earliest next worker
   start plus earliest recovery line within 120s, asserting 147 unique failures
   (74 exit-code/37 oom-kill/36 core-dump), 36 unique jobs, 35 retry/1 failed
   matching `analysis/crash-recovery-mapping.tsv` row-for-row, 360 page-fault
   lines/36 clusters, 8 kernel OOM matches, and raw log bounds/counts. Legacy
   intermediate `incident-events.tsv`/`incident-dedup.tsv` remain preserved but
   are not authoritative for per-incident recovery destinations.
6. **Native crash signature qualified:** the 36 ROCm/HIP core-dumps share one
   observed signature across 36 incidents (repeat observation through Dec 14,
   2026), not a controlled reproduction; no retained cores/`coredumpctl` and no
   active fault reproduction.
7. **Synchronization and verification:** report, task, `HANDOFF.md`, and this §39
   synchronized; §38 preserved. Reproduction script -> `RECONCILIATION_OK`;
   `sha256sum -c evidence-sha256-manifest.txt` -> 19/19 OK; documentation
   consistency check passed; `git diff --check`/`git diff --cached --check`
   clean; staged diff exactly 4 authorized docs/task files; repository
   docs/secret/filename scan 0 real hits; ignored `.local-transcribe-wip`
   updated UTC start `2026-12-16T16:07:19Z` and never staged; raw evidence outside
   Git. Limitations retained: raw worker cutoff `12:53:10Z`, kernel cutoff
   `04:27:49Z`, kernel retention starts `2026-10-25T15:27:57Z`, no cores, NFS
   clock offset ~6h07m, no per-process GPU utilization or per-job memory
   profile, no controlled reproduction.

**Task state / STOP.** Commit message `docs: address ROCm stability investigation
review findings`; pushed on `investigate/rocm-worker-stability`; Task 048 stays
in `.crules/tasks/review/` with internal status `review`. **STOP for coordinator
review.** No implementation, remediation, merge, release, or branch cleanup.

## 40. Task 048 approved final closure, normal merge, and cleanup (ROCM-STABILITY-048 closure, 2026-12-16)

**Decision: coordinator approved Task 048 documentation-only closure, normal
merge, and cleanup; Task 048 is CLOSED; no production changes; STOP after
verified closure.** Coordinator independently reviewed the pushed correction
commit, Task 048, investigation report, `HANDOFF.md`, and Decision Journal.
Approved feature branch `investigate/rocm-worker-stability` at
`0225d192947fec48255724d99b46d05ea7f07d5c`; expected `main`
`f431c04d2df5ff9ec9db661c6662ad1c1137ce97`.

**Preflight.** Fetched `origin`; verified feature HEAD and origin branch exactly
`0225d192947fec48255724d99b46d05ea7f07d5c`, `main` and origin/main exactly
`f431c04d2df5ff9ec9db661c6662ad1c1137ce97`, clean working tree/index except
ignored local-only `.local-transcribe-wip`, and exactly two approved commits
ahead of `main`: `763bd94adc5421a3c55a13add10195bb446d564b` (initial
investigation report) and `0225d192947fec48255724d99b46d05ea7f07d5c`
(coordinator review corrections). Read `AGENTS.md`, `project_spec.md`,
`HANDOFF.md`, and Task 048.

**Closure actions.** Moved Task 048 from
`.crules/tasks/review/048-rocm-worker-stability.md` to
`.crules/tasks/done/048-rocm-worker-stability.md`; set internal status `done`;
recorded coordinator approval, closure scope, commit references, and retained
investigation limitations; appended this §40 preserving all prior journal
entries; updated `HANDOFF.md` with approval, completion state, verification,
and final cleanup requirements; created/pushed focused closure commit on the
approved feature branch; verified expected `main`, performed normal non-squash
`--no-ff` merge preserving original investigation/correction commits, and pushed
`main`; independently verified remote main contains approved commits and closure
commit; then deleted merged remote and local feature branches, removed
task-specific ignored `.local-transcribe-wip` marker, verified task in `done/`
and absent from `review/`, `HANDOFF.md`/Decision Journal on remote main, and
clean final working tree. All host-local investigation, production deployment,
and rollback evidence preserved outside Git.

**Constraints/limitations retained.** No application code, tests, dependencies,
versions, worker concurrency, ROCm/libraries, NFS, queue data, services,
coredump capture, package rebuild, release tag, publication, Task 049, or ROCm
remediation changes. Investigation limitations unchanged from §38–§39/report:
raw worker stream ends `2026-12-16T12:53:10Z` (kernel `04:27:49Z`), supplemental
point-in-time post-cutoff evidence only; kernel retention starts
`2026-10-25T15:27:57Z`; no retained cores/`coredumpctl`; NFS clock offset
~6h07m; no per-process GPU utilization or per-job memory profile; no controlled
reproduction or statistical association/causal exclusion. **Task 048 CLOSED.
STOP; do not begin Task 049 or ROCm remediation.**
