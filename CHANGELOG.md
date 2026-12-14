# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.10.0] - 2026-12-11

### Changed
- `lt status` is now a lightweight operational command. It counts `*.json` directory entries with one `os.scandir()` per queue state directory, opens no execution records, checks no transcript files, and does not write compatibility artifacts. It explicitly reports that transcript validation was not performed.
- `lt status --validate` performs an on-demand, metadata-only check of completed executions. Each completed record is read once and one `stat()` is issued for its expected transcript (recorded `output_path`, or the canonical `<video_id>.json` / source-key filename under the configured transcripts root). Missing, empty, non-regular, inaccessible, and unreadable-record cases are distinguished. This is a regular-file/nonzero-size check, not content validation; `lt verify` remains the integrity command. An explicit `--output-dir` is used as the transcript root when a record has no recorded output path.
- Normal `lt status` counts only file entries, so a directory or other non-file named `*.json` is not counted as an execution. A completed record that disappears during `--validate` is reported separately from an unreadable record.
- `lt status --write-compat` refuses to publish when the queue scan is incomplete or a required execution record is unreadable or disappeared, leaving the existing `batch_status.json` untouched.
- `lt status --write-compat` regenerates `batch_status.json` only when requested. `--no-write-compat` is still accepted. When combined with `--validate`, both modes share one queue traversal, one parse per required execution, and one metadata lookup per unique transcript path.
- Inaccessible or missing state directories are reported as `unavailable` and excluded from the total rather than being silently shown as empty.

### Compatibility
- Scripts or integrations that relied on `lt status` automatically regenerating `batch_status.json` must add `--write-compat` (or keep using `lt report`, whose behavior is unchanged). The compatibility schema and per-source selection semantics are preserved; missing/empty transcript error messages now describe the metadata finding instead of claiming validation.
- `lt status` still uses the legacy `batch_status.json` view when no authoritative queue is configured.

### Performance
- On minion-26 against the production NFS queue (11,575 execution records, 9,503 completed), normal `lt status` dropped from a 21.18 s median (24.98 s worst of five) to a 0.65 s median (0.71 s worst of five), with zero execution reads and zero transcript probes. `--validate` and compatibility export remain explicit and share work when combined.

## [0.9.0] - 2026-11-14

### Added
- The queue can run more than one worker at a time. `queue.max_workers` in `~/.config/local-transcribe/config.yaml` is the cap across every host (default **1**, so an unchanged config still has a single active worker). Workers past the cap stay in `--standby` and take a slot when one is released. Optional `worker.concurrency` (default **1**) limits how many workers one host starts.
- Each active worker holds an exclusive NLM slot lock (`worker/slots/slot-N.lock`) and, for the job it is running, an exclusive NLM claim lock (`worker/claims/<execution-id>.lock`). The claim is published with `link()` (not `O_EXCL`). The processing record stores `worker_host`, `worker_pid`, `worker_slot`, and a refreshed `lease_expires_at`.
- Crash recovery: when a worker is killed or its host reboots, NLM drops the slot lock and the claim lock. The next worker pass requeues that processing job (retry, or failed when `max_attempts` is exhausted). No manual lock-file cleanup.
- `lt queue stats`, `lt queue doctor`, and `lt status` show the worker cap and each active worker's host, pid, and current job. A slot counts as active only while its NLM lock is held.

### Changed
- 0.9 workers hold a **shared** lock on the existing `worker/worker.lock` for their whole lifetime, instead of the old exclusive lock. Several 0.9 workers can share it. YouTube download admission is serialized with its own NLM lock so concurrent workers still share one rate budget.

### Upgrade
Stop the pre-0.9 worker before relying on 0.9 workers. On aether the unit is `local-transcribe-worker.service` (`lt worker run --standby`):

1. On aether: `systemctl --user stop local-transcribe-worker.service`. Confirm `lt worker status` reports `Legacy worker.lock: free`.
2. Upgrade `lt` on every host that will run a worker (aether, then Nomnom). Set the **same** `queue.max_workers` on each of those hosts (for example `2`). Leave `worker.concurrency` at `1` unless that host should run more than one local process.
3. Start the unit again: `systemctl --user start local-transcribe-worker.service`. With `--standby`, a second host takes the next free slot. Hosts beyond the cap stay in standby.

Do not start a 0.9 worker while a pre-0.9 worker still holds `worker/worker.lock`. If that exclusive lock is held, `lt worker run` exits, and `lt worker run --standby` waits and does not claim jobs. A pre-0.9 worker also cannot take the exclusive lock while any 0.9 worker holds the shared lock, so the two generations do not process jobs at the same time. The safe order is still: stop the old worker, upgrade, start the new one.

A held per-job NLM lock is not broken when its lease expires. Breaking it could run the same job twice. `kill -9` and a host reboot release the lock through NLM (after NSM recovery on reboot); the job is then requeued.

## [0.8.1] - 2026-11-07

### Fixed
- Queue waiters can no longer report a terminal result before the execution's final metadata exists. State transitions publish the destination with its final `status`, `output_path`, or error record in a single atomic `link()`, and `locate_execution` / `wait_for_execution` refuse to trust a terminal directory entry whose embedded status does not match that directory. An interrupted transition is reconciled in favour of the advanced state (`pending` → `processing` → `retry`/terminal), including the `pending` + `processing` and `retry` + `pending` duplicate cases.
- A pending execution with an unresolved retry, processing, or terminal counterpart can no longer reach the job runner merely because the pending JSON parses. Duplicate recovery validates every copy and leaves malformed or conflicting evidence intact; selection skips those execution ids before priority ordering, and claim revalidates under the execution lock. A blocked high-priority job therefore cannot starve a healthy pending job, and a queue containing only blocked jobs uses the normal idle wait instead of a tight claim-failure loop.
- Concurrent `--force` enqueues now advance exactly one generation at a time. `keys/<source>.json` remains the sole reservation authority; a short-lived advisory `fcntl.lockf` lock (plus a per-path thread lock) serializes each read-modify-write, and compare-and-swap helpers re-read after writing to detect a cooperating lost race. A slow writer can no longer move the source reservation backwards or leave it pointing at a superseded/cancelled execution. This removes the intermittent `test_concurrent_force_single_current_generation` failure.
- Claim and producer cancellation share a per-execution advisory lock. Claim-first makes cancel fail closed; cancel-first makes the claim return `None`, so the job is not executed.
- The six ANSI-sensitive CLI tests assert on plain text stripped of Rich styling instead of failing when `Console(force_terminal=True)` styles captured output. Behavioural assertions are unchanged.

### Compatibility note
- Direct readers of `keys/<source>.json` remain compatible because the document is still the sole authority. The post-write readback detects only a race that happens before it; a non-cooperating older writer that writes after the readback is not detectable. Mixed-version writer operation is an unresolved deployment constraint — do not run older writers concurrently with this version.

## [0.8.0] - 2026-11-04

### Added
- `lt queue list [STATUS|UUID]` reporting with `--limit`, `--offset`, and `--sort oldest|newest`. The command shows enqueue time, age, status, source, priority, total matching records, and the displayed range. Existing `--status`, `--origin`, and `--limit` options remain supported; `lt queue show <UUID>` is unchanged.

### Changed
- `lt queue list` now defaults to **all execution states**, oldest first, with a limit of 60 (previously pending-only, limit 50).

### Fixed
- `lt queue list <UUID>` rejects a nonzero `--offset` instead of silently hiding the selected record, and applies `--origin` instead of ignoring it.
- The CLI no longer probes Deno at startup for commands that never download. `lt queue list/show/stats/path/doctor`, `lt version`, and help output are quiet on hosts without Deno — including queue-mode producers and waiters: `lt transcribe <URL> --no-wait`, `lt transcribe <URL>` (waiting for the remote worker), `lt batch` (enqueue and `--wait`), and local-file transcription. Deno is still checked (with the prerequisite warning) where this process downloads YouTube audio itself (`lt transcribe <URL> --direct`, `lt batch --direct`), and `lt doctor` keeps reporting Deno availability as an optional diagnostic. Worker download failures still surface through the wait outcome as `category: detail`.

Integrated on `chore/cli-reporting-integration` from task 037 (`feat/queue-list-reporting`: `df60e1e`, `0a571e8`, `bda86ce`, `29e402a`) and task 038 (`fix/deno-startup-warning`: `3b78d5c`, `c6bc375`, `259a0c9`). See `docs/QUEUE_DESIGN_DECISIONS.md` §12–§14.

## [0.7.0] - 2026-10-19

### Added
- AMD ROCm GPU acceleration via CTranslate2's official ROCm/HIP build. `--device auto` selects AMD ROCm when a ROCm runtime is usable, and `--device rocm` requires it.
- Installer `--rocm` profile: downloads the pinned, hash-verified CTranslate2 ROCm wheel (v4.8.3, `rocm-python-wheels-Linux.zip`) and the pinned TheRock ROCm SDK wheels (`rocm-sdk-core` / `rocm-sdk-libraries-gfxNNNN`, gfx1151/gfx1150), installing both into the pipx venv with `--no-deps` so pip never substitutes the PyPI CUDA wheel. `--auto` now recognizes supported AMD hardware.
- `src/local_transcribe/utils/rocm.py` — pinned wheel plan, SHA-256 verification, archive extraction, and pipx install-step construction.
- ROCm runtime preparation: `utils/hardware.py` discovers ROCm SDK libraries inside site-packages and `dlopen`s them (`RTLD_GLOBAL`), so the ROCm wheel resolves its HIP/cuBLAS sonames with **no global `LD_LIBRARY_PATH` or `/etc/ld.so.conf.d` change**. The systemd worker inherits this automatically.
- `lt doctor` now distinguishes AMD ROCm, NVIDIA CUDA, and CPU, reports the GPU architecture and compute types, and gives an actionable `--rocm` hint when a GPU is visible but unusable.

### Changed
- Backend identification is based on the native libraries actually loaded, because CTranslate2 keeps the `cuda` device name for its ROCm build. `HSA_OVERRIDE_GFX_VERSION` is never used.
- `resolve_device_and_compute`/`gpu_runtime_status` are now backend-agnostic; the old `cuda_runtime_status` name remains as an alias.

### Fixed
- An explicit `--device rocm` on a host without usable ROCm now raises a clear error instead of silently reporting GPU use.

## [0.6.0] - 2026-10-19

### Added
- Portable installer `install_local_transcribe.py` with `--auto` (default), `--cpu`, and `--cuda` profiles. It installs only into a pipx-managed virtual environment, never runs pip against a system interpreter, is idempotent, and verifies the result (`install_with_gpu.sh` is now a thin compatibility wrapper).
- Optional `cuda` dependency extra (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12==9.*`) and `requirements-cuda.txt` for CTranslate2's CUDA 12 stack.
- Hardware-aware runtime selection: `device`/`compute_type` default to `auto` and resolve to CUDA (best supported compute type) when usable, otherwise CPU `int8`.

### Changed
- Core dependencies no longer include `nvidia-cublas`, `nvidia-cudnn`, or `torch`/`torchvision`/`torchaudio`; `pipx install git+…` succeeds on CPU-only Linux hosts (fixes the Aether build failure).
- Queue executions store `device: auto` / `compute_type: auto`; the worker resolves the effective backend when it runs the job, so producers and workers may differ in hardware.
- `lt doctor` treats CPU-only operation as healthy and exits 0; CUDA libraries, GPU driver, and Deno are reported as optional, and CUDA library-loading problems remain actionable.

### Removed
- Automatic PyTorch CUDA installation from the CLI startup path and `lt worker install`; no ordinary command downloads packages.

## [0.5.1] - 2026-10-08

### Added
- Worker auto-imports `~/references/transcripts/transcript-pending.md` (configurable) so ref-cli can enqueue without installing `local-transcribe`
- `lt cookies refresh` (Brave by default) to mint/refresh the YouTube cookies the worker authenticates with, and `lt queue retry` with no arguments now re-enqueues every failed source (`--include-cancelled` to include cancelled ones)

### Fixed
- The background worker now actually unloads its cached Whisper model after 300 seconds (5 minutes) of model idleness. `ModelCache.maybe_unload_idle()` existed but was never called, and its default was 1800s, so a long-running worker pinned the model (and its VRAM) forever
- Idle time is measured from the **end** of the model's most recent use, not from when it was handed out: `ProductionJobRunner` reports completion of every `transcribe_with_model()` call (success or failure) to `ModelCache.mark_used()`. Time spent transcribing is model use, so a job longer than five minutes no longer looks idle the moment it finishes and still gets a full five minutes of cache; jobs arriving inside that window reuse the loaded model, and eviction still never happens during an active transcription
- The worker now resolves the `yt-dlp` installed in its own pipx/venv instead of a stale `/usr/bin/yt-dlp`, and the systemd unit pins `PATH`, so downloads and `lt update` stay on the same binary
- Recovering abandoned `processing` jobs after a crash honors `max_attempts` instead of death-looping the same source forever

## [0.5.0] - 2026-07-30

### Added
- NFSv3/NLM background transcription queue with durable pending/processing/completed/failed/retry states
- CLI: `lt queue` (init, enqueue, list, stats, import, purge, wait) and `lt worker` (run, install systemd user unit)
- Config-driven queue path/UUID/NFS identity checks, auth profiles (`default_auth_profile` + cookies), XDG rotating logs
- Producer-safe enqueue/reservations, legacy pending import, download admission, ModelCache-backed worker job runner
- NVIDIA CUDA torch auto-install hooks for doctor/worker setup; real NFSv3 lab scripts and operator docs

### Changed
- Queue init writes `~/.config/local-transcribe/config.yaml`; doctor validates mount identity and NLM locks
- Mount validation prefers real NFS mounts over autofs placeholders when both are present

## [0.4.0] - 2026-04-30

### Added
- `lt transcribe` accepts a path to a local audio file as well as an HTTPS YouTube URL; writes the same JSON transcript format, using a filesystem-safe slug from the file stem for the output filename. Deno is not checked when transcribing local files. Many formats (e.g. m4a) require ffmpeg on PATH for decoding.

## [0.3.9] - 2026-01-25

### Fixed
- Fixed YouTube 2026 "SABR" throttling issue that caused HTTP 403 Forbidden errors
- Simplified download strategies to use stable-web (web client) with Deno support
- Changed default HTTP backend from curl_cffi to requests for improved stability
- Added proper handling for HTTP 403 Forbidden errors with retry logic

### Changed
- Downloader now uses web client strategy as primary method (requires Deno runtime)
- Removed Safari UA header and complex multi-strategy fallbacks
- Updated pipeline to handle 403 errors gracefully with retry suggestions

### Added
- `lt update` command for easy package updates with Deno verification
- Deno runtime check in `lt doctor` diagnostics
- Deno installation requirement in prerequisites and installation guides
- Troubleshooting documentation for YouTube 2026 SABR throttling issue

## [0.1.3] - 2025-11-07

### Added
- `--version` flag to display version information (`lt --version`)
- Help screen now displays when running `lt` with no arguments

### Fixed
- `lt` command with no arguments now properly displays help screen instead of silently exiting

## [0.1.2] - 2025-11-07

### Added
- GPU packages (`nvidia-cublas`, `nvidia-cudnn`) now included as default dependencies
- Installation script `install_with_gpu.sh` for easy pipx installation with GPU support
- Comprehensive installation guide in README.md for pipx and git clone methods
- Support for installing from GitHub via `pipx install git+https://github.com/draeician/local_transcribe.git`

### Fixed
- Fixed subcommand detection in smart callback - `lt doctor`, `lt status`, etc. now work correctly
- Fixed doctor command to properly detect `nvidia.cu13` (CUDA 13 version of cublas)
- Updated entry point to use `main()` function for better pipx compatibility

### Changed
- GPU packages moved from optional dependencies to default dependencies
- Updated README.md with detailed pipx installation instructions
- Updated START_HERE.md with pipx installation options
- Updated requirements.txt to include CUDA packages

## [0.1.1] - 2025-11-07

### Fixed
- Fixed subcommand execution when using smart detection callback
- Subcommands (doctor, status, etc.) now work correctly with `invoke_without_command=True`

## [0.1.0] - 2025-11-07

### Added
- Initial library-first refactoring
- Unified CLI with `lt` command
- Smart detection for URLs vs file paths
- Default values for common options (model, device, compute_type, output-dir)
- Batch processing with resume capability
- Status tracking and reconciliation
- Environment diagnostics (`lt doctor`)

