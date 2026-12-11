# What's New

## 0.10.0 — Fast queue status and explicit audits (2026-12-11)

- **`lt status` is cheap again.** It counts execution JSON directory entries and opens no execution or transcript files. On the production NFS queue (11,575 records) the median run dropped from 21.18 s to 0.65 s.
- **Transcript checks are explicit.** `lt status --validate` reads each completed execution once and issues one `stat()` for its expected transcript. It reports present, missing, empty, non-regular, inaccessible, or unreadable-record cases. It checks file metadata only; `lt verify` still validates transcript contents.
- **Compatibility export is opt-in.** `lt status --write-compat` regenerates `batch_status.json`; `--no-write-compat` remains accepted. Combined `--validate --write-compat` shares one queue scan, one parse per record, and one lookup per transcript path.
- **Truthful directory reporting.** A missing or unreadable state directory is shown as `unavailable`, with a warning, instead of being counted as empty.
- **Migration:** add `--write-compat` to any script that assumed `lt status` wrote `batch_status.json`. `lt report` behavior is unchanged.

Docs: [CHANGELOG.md](../CHANGELOG.md) · [docs/QUEUE_OPERATOR.md](QUEUE_OPERATOR.md) · [SPEC-queue.md](../SPEC-queue.md)

---

## 0.9.0 — Concurrent NFSv3 workers (2026-11-14)

- **More than one worker.** `queue.max_workers` (default 1) is how many jobs the queue may run at once, across hosts. Extra workers stay in `--standby` until a slot frees. `worker.concurrency` (default 1) caps how many workers one host starts.
- **No shared jobs.** A worker claims a job by publishing it into `processing/` with `link()` and holding an NLM lock on `worker/claims/<id>.lock` until the job finishes. Another worker cannot take that lock, so it will not run or recover the job.
- **Crashes clear themselves.** `kill -9` and a host reboot drop the slot lock and the claim lock through NLM. The next worker requeues the in-flight job. The processing record stores hostname and pid.
- **Upgrade is exclusive.** 0.9 workers hold a shared lock on `worker/worker.lock`. A pre-0.9 worker's exclusive lock blocks them (they refuse to start, or wait in `--standby` and do not take jobs). Stop aether's `local-transcribe-worker.service`, upgrade, then start it again. Set the same `queue.max_workers` on each worker host.
- **Status.** `lt queue stats`, `lt queue doctor`, and `lt status` show the cap and each active worker (host, pid, current job).

Docs: [CHANGELOG.md](../CHANGELOG.md) · [docs/QUEUE_OPERATOR.md](QUEUE_OPERATOR.md)

---

## 0.8.1 — Queue wait and force-generation correctness (2026-11-07)

- **No premature completion.** `lt transcribe` waiting on a job can no longer print `completed` before the execution's `output_path` (or a failure's error record) is available. The terminal state file is published with its final metadata in one atomic step, and the waiter ignores a terminal directory entry whose embedded status does not match it.
- **Crash recovery still wins.** If a transition is interrupted after the destination is published but before the old state file is removed, recovery keeps the advanced state (`processing` over `pending`, `retry` or terminal over `processing`, `pending` over `retry`) instead of retrying a duplicate.
- **Unresolved recovery is excluded end to end.** A pending execution with a malformed or conflicting retry, processing, or terminal counterpart is never selected, never claimed, and never reaches the job runner. Blocked high-priority jobs no longer starve healthy ones, and a queue with only blocked jobs waits normally instead of spinning.
- **Concurrent `--force` is safe.** `keys/<source>.json` stays the sole reservation authority. A short-lived advisory lock serializes each advance, and a cooperating lost race is detected by the post-write readback. Concurrent force enqueues leave exactly one current generation; a slow writer cannot move the reservation backwards.
- **Mixed-version writer limit.** The readback cannot detect an older non-cooperating writer that writes after it. Direct key-file readers remain compatible, but older writers must not run concurrently with this version; that deployment constraint is unresolved.
- **Test-only ANSI correction.** CLI tests assert on plain captured text, so Rich styling cannot split expected substrings. No behavioural assertion was relaxed.

Docs: [CHANGELOG.md](../CHANGELOG.md) · [docs/QUEUE_DESIGN_DECISIONS.md](QUEUE_DESIGN_DECISIONS.md)

---

## 0.8.0 — Queue list reporting and download-path Deno checks (2026-11-04)

- **`lt queue list [STATUS|UUID]`** now accepts a status or execution UUID positionally, with `--limit`, `--offset`, and `--sort oldest|newest`. Output includes enqueue time (local timezone), age, status, priority, source, origin, and the displayed range.
- **New defaults:** all execution states, oldest first, limit 60 (was pending-only, limit 50). Pagination is deterministic — sorted after filtering, with the execution ID as a stable secondary key.
- **No silently ignored filters:** `lt queue list <UUID>` rejects a nonzero `--offset` and honours `--origin`; an unknown-but-valid UUID renders an empty result (exit 0).
- **Deno is probed only where this process downloads YouTube audio.** `lt queue *`, `lt version`, help output, local-file transcription, and all queue-mode producers/waiters (`lt transcribe <URL> --no-wait`, `lt transcribe <URL>` while waiting, `lt batch` and `--wait`) are quiet on hosts without Deno. Only `--direct` transcribe/batch still show the prerequisite warning; `lt doctor` keeps Deno as an optional diagnostic. Worker download failures surface through the wait outcome (`category: detail`).
- No queue transition, worker scheduling, ROCm, or transcription behaviour changed.

Docs: [README.md](../README.md) · [CHANGELOG.md](../CHANGELOG.md) · [docs/QUEUE_DESIGN_DECISIONS.md](QUEUE_DESIGN_DECISIONS.md)

---

## 0.7.0 — AMD ROCm GPU acceleration (2026-10-19)

- **AMD ROCm acceleration** via CTranslate2's official ROCm/HIP build. `--device auto` picks it up automatically; `--device rocm` requires it.
- New installer profile: `./install_local_transcribe.py --rocm` downloads the pinned, hash-verified CTranslate2 ROCm wheel and the matching TheRock ROCm SDK wheels into the pipx venv. `--auto` now also detects supported AMD GPUs.
- **No root, no global library changes**: ROCm SDK libraries ship in the venv and are preloaded at runtime, so the systemd worker resolves them with no `LD_LIBRARY_PATH` editing.
- `lt doctor` reports one of three backends (AMD ROCm / NVIDIA CUDA / CPU) with the GPU architecture and compute types.
- CPU and NVIDIA CUDA installs are unchanged; existing queue jobs with `device=auto` need no modification.

Docs: [README.md](../README.md) · [CHANGELOG.md](../CHANGELOG.md)

---

## 0.6.0 — Portable CPU/CUDA installation (2026-10-19)

- `pipx install git+https://github.com/draeician/local_transcribe.git` now works on **CPU-only Linux**: the core dependencies no longer pull `nvidia-cublas`, `nvidia-cudnn`, or PyTorch. CTranslate2 + faster-whisper run CPU inference directly.
- New portable installer `install_local_transcribe.py`:
  - `--auto` (default) installs the CUDA profile only when a **working** NVIDIA GPU + driver (>= 525.60) is detected, else CPU;
  - `--cpu` forces CPU; `--cuda` forces CUDA and fails clearly when CUDA is unusable;
  - everything goes into a pipx venv (never system-wide) and re-runs are safe.
- GPU acceleration is opt-in via the `cuda` extra / `pipx inject local-transcribe -r requirements-cuda.txt`.
- `--device`/`--compute-type` default to `auto` and resolve on the machine that runs the job: CUDA + best compute type when usable, otherwise CPU `int8`. Queue producers and GPU-less workers interoperate.
- `lt doctor` reports CPU-only mode as healthy and exits 0; CUDA/GPU/Deno are optional.
- No command installs packages automatically anymore (including `lt doctor` and `lt worker install`).

Docs: [CHANGELOG.md](../CHANGELOG.md) · [README.md](../README.md) · [QUEUE_OPERATOR.md](QUEUE_OPERATOR.md)

---

## 0.5.1 — worker releases the Whisper model when idle (2026-10-08)

- The background worker now **unloads the cached Whisper model after 5 minutes of real idleness** (`model_idle_unload_seconds: 300`), so an idle queue stops holding GPU/CPU memory. The next job reloads the model automatically.
- Idleness is counted from the **end** of the last transcription, so long jobs are not evicted the moment they finish and jobs that arrive within the window still reuse the loaded model.
- `lt cookies refresh` (Brave by default) refreshes the YouTube cookies the worker uses; `lt queue retry` with no arguments re-enqueues every failed source.
- Worker downloads use the pipx/venv `yt-dlp` (not a stale `/usr/bin/yt-dlp`); the systemd unit pins `PATH`.

Docs: [CHANGELOG.md](../CHANGELOG.md) · [QUEUE_OPERATOR.md](QUEUE_OPERATOR.md)

---

## 0.5.0 — NFSv3 background transcription queue (2026-07-30)

Default execution is now **queue-first**:

- `lt transcribe` / `lt batch` **enqueue** into a durable NFSv3 queue and (for transcribe) wait for the worker unless `--no-wait`.
- One host runs `lt worker` (systemd user unit) holding an **NLM exclusive lock**.
- Use `lt queue stats` to watch backlog; `lt queue list` shows all states by default (limit 60, oldest first) and accepts a status or execution UUID positional.
- Configure cookies with `queue.default_auth_profile` + `auth_profiles` (not a YouTube Data API key).
- Escape hatch: `--direct` for legacy in-process `BatchPipeline` / single-shot runs.
- Logs: `~/.local/state/local-transcribe/logs/`.

Docs: [QUEUE_OPERATOR.md](QUEUE_OPERATOR.md) · [../START_HERE.md](../START_HERE.md) · [../QUICK_REFERENCE.md](../QUICK_REFERENCE.md) · [../CHANGELOG.md](../CHANGELOG.md)

---

## Historical: Transcription System Upgrade (pre-queue)

The sections below describe the earlier migration from shell scripts to the Python `lt` / `BatchPipeline` app. That path remains available via `--direct`.

## 🎯 Your Questions Answered

### Q: "Does it detect a failure?"
**A:** ❌ **Old shell script**: Only checks exit code  
**A:** ✅ **New Python app**: 
- Detects failures with detailed error messages
- Verifies output files actually exist
- Validates JSON structure
- Tracks error messages in status file
- Generates failure reports

### Q: "Does it log or keep a status file?"
**A:** ❌ **Old shell script**: Only terminal output  
**A:** ✅ **New Python app**:
- Timestamped log files: `logs/batch_transcribe_YYYYMMDD_HHMMSS.log`
- Status file: `batch_status.json` (tracks every video)
- Failure reports: `logs/failed_videos.txt`
- Complete audit trail

### Q: "Can it resume if interrupted?"
**A:** ❌ **Old shell script**: NO - starts from beginning  
**A:** ✅ **New Python app**: YES - resumes exact position
```bash
python batch_transcribe.py --resume  # Picks up exactly where left off
```

### Q: "Should we keep with a shell script, or start creating an actual application?"
**A:** ✅ **Create the application** (and I did!)

---

## 📦 What Was Created

### 1. **`batch_transcribe.py`** - The Main Application
A production-ready batch transcription system with:
- Resume capability
- File verification
- Retry logic
- Detailed logging
- Status tracking
- Failure handling
- Progress reporting

### 2. **`reconcile.py`** (Enhanced)
Now performs **three-way reconciliation**:
- `inputfile.txt` (what you want)
- `finished.dat` (what's recorded)
- `out/*.json` (what actually exists) ⭐ **NEW**

Generates clean files:
- `inputfile_clean.txt` - Deduplicated, valid URLs
- `pending.txt` - Videos without transcripts
- `finished_corrected.dat` - Synced with actual files
- `missing_transcripts.txt` - Marked finished but files missing
- `orphaned_transcripts.txt` - Files not tracked

### 3. **Documentation**
- `BATCH_TRANSCRIBE_README.md` - Complete guide
- `UPGRADE_SUMMARY.md` - Why upgrade
- `QUICK_REFERENCE.md` - Common commands
- `WHATS_NEW.md` - This file

---

## 🆕 New Files Created by the System

### During Operation:
- `batch_status.json` - Resume state (tracks every video)
- `logs/batch_transcribe_YYYYMMDD_HHMMSS.log` - Detailed log per run
- `logs/failed_videos.txt` - Failure report

### Generated by reconcile.py:
- `inputfile_clean.txt` - Clean input
- `pending.txt` - Unprocessed videos
- `finished_corrected.dat` - Corrected ledger

---

## 🔍 What Your Test Run Revealed

Running `reconcile.py` on your system showed:

```
Input file unique videos:    522
Finished file unique videos: 603  ⚠️
Transcript files found:      2    🚨

According to finished.dat:
  Completed from input:      503 (96.4%)  ⚠️ WRONG!
  
According to actual files:
  Completed from input:      0 (0.0%)     ✅ TRUTH!
  Pending from input:        522 (100.0%)

Ledger sync status:
  Finished but no file:      603  🚨 Problem!
  File but not in finished:  2
```

**Translation:** Your `finished.dat` claims 96.4% done, but you have 0% done (only 2 orphaned files). This is why you need the new system!

---

## ✨ Key Improvements

### 1. **Resume Capability**
```bash
# Old way (shell script)
./run_transcribe.sh -i inputfile.txt
# Interrupted at video 300? START OVER!

# New way (Python app)
python batch_transcribe.py --input inputfile.txt
# Interrupted at video 300?
python batch_transcribe.py --resume
# Continues from video 301!
```

### 2. **Truth via File Verification**
```python
# Old: Trusts finished.dat blindly
if grep -q "$URL" finished.dat; then
  skip

# New: Checks actual files
if os.path.exists(f"out/{video_id}.json") and is_valid_json():
  skip
```

### 3. **Intelligent Retry**
```python
# Old: One attempt, mark finished even if failed
python local_transcribe.py --url $URL
echo $URL >> finished.dat  # Written even if failed!

# New: Retry with tracking
for attempt in range(max_retries):
  if transcribe(url):
    if verify_file_exists():
      mark_completed()
      break
  else:
    log_error(attempt, error_message)
    if attempt < max_retries:
      mark_pending_retry()
    else:
      mark_failed()
```

### 4. **Detailed Logging**
```
Old: Terminal only
  Processing: URL
  (disappears when terminal closes)

New: Persistent logs
  logs/batch_transcribe_20251024_143022.log:
  2025-10-24 14:30:22 - INFO - [1/522] Processing: VIDEO_ID (attempt 1)
  2025-10-24 14:30:45 - INFO - ✅ SUCCESS: VIDEO_ID (23.4s)
  2025-10-24 14:30:46 - INFO - [2/522] Processing: VIDEO_ID2 (attempt 1)
  2025-10-24 14:31:10 - ERROR - ❌ FAILED: VIDEO_ID2 - Network timeout
  2025-10-24 14:31:10 - INFO -    Will retry (attempt 2/2)
```

### 5. **Status Tracking**
```json
// batch_status.json
{
  "VIDEO_ID": {
    "url": "https://youtube.com/watch?v=VIDEO_ID",
    "status": "completed",
    "attempts": 1,
    "duration_seconds": 23.4,
    "output_file": "out/VIDEO_ID.json"
  },
  "VIDEO_ID2": {
    "url": "https://youtube.com/watch?v=VIDEO_ID2",
    "status": "pending",
    "attempts": 1,
    "last_attempt": "2025-10-24T14:31:10",
    "error_message": "Network timeout"
  }
}
```

---

## 🚀 How to Use the New System

### Step 1: Understand Your Current State
```bash
python reconcile.py
```

This shows you:
- What you THINK is done (finished.dat)
- What ACTUALLY is done (actual files)
- What's pending
- Duplicates and errors

### Step 2: Start Fresh or Resume
```bash
# Option A: Start fresh with clean input
python batch_transcribe.py --input inputfile_clean.txt

# Option B: Resume if you already started
python batch_transcribe.py --resume
```

### Step 3: Monitor Progress
```bash
# Watch the log
tail -f logs/batch_transcribe_*.log

# Check status anytime
jq '[.[] | .status] | group_by(.) | map({status: .[0], count: length})' batch_status.json
```

### Step 4: Handle Failures
```bash
# After completion, check failures
cat logs/failed_videos.txt

# Retry just the failures
jq -r '.[] | select(.status=="failed") | .url' batch_status.json > retry.txt
python batch_transcribe.py --input retry.txt --max-retries 5
```

---

## 📊 Expected Results

### Before (Shell Script):
```
Ran inputfile.txt → 648 URLs processed
finished.dat says: 603 videos done
Actual transcripts: 2 (99.7% failure!)
Can resume? NO
Know what failed? NO
```

### After (Python App):
```
Run inputfile_clean.txt → 521 unique URLs
batch_status.json: Tracks all 521
Actual transcripts: Verified before marking complete
Can resume? YES (exact position)
Know what failed? YES (with error messages)
```

---

## 🎯 Recommendations

### For Your 522 Videos:

1. **Start with reconciliation**
   ```bash
   python reconcile.py
   ```

2. **Use the clean input**
   ```bash
   python batch_transcribe.py --input inputfile_clean.txt
   ```

3. **If you get interrupted** (and you will with 522 videos):
   ```bash
   python batch_transcribe.py --resume
   ```

4. **Monitor in another terminal**
   ```bash
   tail -f logs/batch_transcribe_*.log
   ```

5. **After completion, handle failures**
   ```bash
   cat logs/failed_videos.txt
   ```

### Time Savings:
- **522 videos** × **30-60 seconds each** = **4.4-8.7 hours**
- With interruptions and retries: **Easily 10-12 hours**
- With resume capability: **Save hours** on each interruption

---

## 🆚 Before vs After

| Scenario | Shell Script | Python App |
|----------|-------------|------------|
| **Process 522 videos** | 10-12 hours | 10-12 hours |
| **Interrupted at video 300** | ❌ Restart (5 hours wasted) | ✅ Resume (0 seconds wasted) |
| **10 videos fail** | ❌ Unknown which/why | ✅ Detailed report |
| **Want to retry failures** | ❌ Manual extraction | ✅ One command |
| **Verify completion** | ❌ Count files manually | ✅ `reconcile.py` |
| **Audit trail** | ❌ None | ✅ Complete logs |

---

## 📚 Documentation Reference

1. **QUICK_REFERENCE.md** - Most common commands
2. **BATCH_TRANSCRIBE_README.md** - Complete feature guide
3. **UPGRADE_SUMMARY.md** - Detailed comparison
4. **This file (WHATS_NEW.md)** - What changed

---

## 🎉 Summary

**You asked the right question!** Yes, you needed a proper application, and now you have one.

The shell script was fine for:
- ✅ 10-20 videos
- ✅ Testing
- ✅ Prototyping

But for **500+ videos** with:
- Long processing times
- Network unreliability
- Need for resume
- Audit requirements

You **absolutely need** the Python application, which now gives you:

✅ Resume capability  
✅ File verification  
✅ Retry logic  
✅ Complete logging  
✅ Status tracking  
✅ Failure reports  
✅ Progress monitoring  
✅ Time savings  

**Start using it today!**

```bash
python batch_transcribe.py --input inputfile_clean.txt
```

