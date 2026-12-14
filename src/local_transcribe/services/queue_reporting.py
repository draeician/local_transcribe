"""Queue-authoritative status/report helpers (SPEC §15.5, §19).

``batch_status.json`` is regenerated as a compatibility view only — never the
execution authority.

Routine status reporting must stay cheap on network filesystems. Default
counting uses one ``os.scandir()`` per state directory and never opens an
execution record. Transcript checks are an explicit, metadata-only audit and
compatibility export is opt-in.
"""

from __future__ import annotations

import contextlib
import errno
import json
import os
import stat as stat_module
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Literal

from local_transcribe.services.config import AppConfig, load_config
from local_transcribe.services.queue_models import STATE_DIRS, Execution
from local_transcribe.services.status_store import JsonStatusStore, TranscriptStatus
from local_transcribe.services.transcript_publish import transcript_filename
from local_transcribe.services.worker_slots import (
    WorkerInspection,
    format_worker_lines,
    inspect_workers,
)
from local_transcribe.services.worker_state import read_worker_state

TranscriptCheckState = Literal[
    "present",
    "missing",
    "empty",
    "not_regular",
    "inaccessible",
]

_COMPAT_RANK = {
    "pending": 1,
    "retry": 1,
    "processing": 2,
    "failed": 3,
    "cancelled": 3,
    "completed": 4,
}

# ``scandir()`` enumeration order is not defined. The historical compatibility
# builder iterated each state in ``STATE_DIRS`` order over a *sorted* filename
# list and replaced the selection on an equal rank with ``updated_at >=``. To
# reproduce that exact winner without sorting the directory, break a fully
# equal (rank, timestamp) tie in favour of the later state and the
# lexicographically greater filename.
_STATE_PRECEDENCE = {name: index for index, name in enumerate(STATE_DIRS)}


@dataclass(frozen=True)
class TranscriptProbe:
    """Result of a single metadata lookup for an expected transcript path."""

    path: Path
    state: TranscriptCheckState
    detail: str | None = None

    @property
    def present(self) -> bool:
        return self.state == "present"


@dataclass
class QueueDirectoryScan:
    """Counts and optional execution paths from one traversal of the queue."""

    counts: dict[str, int]
    paths: dict[str, list[Path]]
    errors: dict[str, str]
    total: int


@dataclass
class QueueStatusSummary:
    """Snapshot of queue + worker for ``lt status``."""

    counts: dict[str, int] = field(default_factory=dict)
    total: int = 0
    transcript_validation: str = "not_performed"
    completed_transcript_present: int = 0
    completed_transcript_missing: int = 0
    completed_transcript_empty: int = 0
    completed_transcript_not_regular: int = 0
    completed_transcript_inaccessible: int = 0
    completed_execution_unreadable: int = 0
    completed_execution_disappeared: int = 0
    execution_records_skipped: int = 0
    execution_records_disappeared: int = 0
    directory_errors: dict[str, str] = field(default_factory=dict)
    compat_statuses: dict[str, TranscriptStatus] | None = None
    worker_lock: str = "unknown"
    worker_state_active: bool = False
    worker_current_execution_id: str | None = None
    queue_dir: Path | None = None
    max_workers: int = 1
    legacy_lock: str = "unknown"
    worker_lines: list[str] = field(default_factory=list)
    active_workers: list[dict[str, object]] = field(default_factory=list)

    @property
    def scan_complete(self) -> bool:
        return not self.directory_errors


@dataclass(frozen=True)
class _ExecutionLoad:
    execution: Execution | None
    reason: Literal["ok", "disappeared", "unreadable"]


class _ExecutionCache:
    """Parse each required execution record at most once per invocation."""

    def __init__(self) -> None:
        self._loaded: dict[str, _ExecutionLoad] = {}
        self.skipped = 0
        self.disappeared = 0

    def get(self, path: Path) -> _ExecutionLoad:
        key = os.path.normpath(str(path))
        cached = self._loaded.get(key)
        if cached is not None:
            return cached
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            execution = Execution.from_dict(data)
        except FileNotFoundError:
            result = _ExecutionLoad(execution=None, reason="disappeared")
        except OSError as exc:
            if exc.errno == errno.ENOENT:
                result = _ExecutionLoad(execution=None, reason="disappeared")
            else:
                self.skipped += 1
                result = _ExecutionLoad(execution=None, reason="unreadable")
        except (json.JSONDecodeError, KeyError, TypeError, ValueError, AttributeError):
            self.skipped += 1
            result = _ExecutionLoad(execution=None, reason="unreadable")
        else:
            result = _ExecutionLoad(execution=execution, reason="ok")
        if result.reason == "disappeared":
            self.disappeared += 1
        self._loaded[key] = result
        return result


class _TranscriptProbeCache:
    """Issue at most one metadata lookup per unique transcript path."""

    def __init__(self) -> None:
        self._probes: dict[str, TranscriptProbe] = {}

    def probe(self, path: Path) -> TranscriptProbe:
        key = os.path.normpath(str(path))
        cached = self._probes.get(key)
        if cached is not None:
            return cached
        probe = _probe_transcript(Path(path))
        self._probes[key] = probe
        return probe


def _probe_transcript(path: Path) -> TranscriptProbe:
    """Check regular-file type and nonzero size with one ``stat()`` call."""
    try:
        metadata = os.stat(path)
    except FileNotFoundError:
        return TranscriptProbe(path=path, state="missing")
    except OSError as exc:
        if exc.errno == errno.ENOENT:
            return TranscriptProbe(path=path, state="missing")
        return TranscriptProbe(
            path=path,
            state="inaccessible",
            detail=exc.strerror or exc.__class__.__name__,
        )
    if not stat_module.S_ISREG(metadata.st_mode):
        return TranscriptProbe(
            path=path,
            state="not_regular",
            detail="path is not a regular file",
        )
    if metadata.st_size == 0:
        return TranscriptProbe(path=path, state="empty", detail="file is empty")
    return TranscriptProbe(path=path, state="present")


def _resolve_transcripts_root(config: AppConfig | None) -> Path:
    """Mirror ``job_runner.resolve_transcripts_root`` without the Whisper import."""
    if config is not None and isinstance(config.raw, dict):
        raw = config.raw.get("transcripts")
        if isinstance(raw, Mapping) and raw.get("root"):
            return Path(str(raw["root"])).expanduser()
    return Path.home() / "references" / "transcripts"


def resolve_expected_transcript(
    execution: Execution,
    *,
    transcripts_root: Path,
) -> Path:
    """Resolve the transcript path using authority first, then naming rules."""
    recorded = execution.output_path
    if recorded is not None and str(recorded).strip():
        return Path(str(recorded)).expanduser()
    return Path(transcripts_root) / transcript_filename(execution.source_key)


def scan_queue_directories(
    queue_dir: Path,
    *,
    collect_states: Iterable[str] = (),
) -> QueueDirectoryScan:
    """Count ``*.json`` entries with one ``scandir()`` per state directory.

    Directory entries are counted by name only. No execution record is opened
    and no per-entry metadata request is made. A missing or inaccessible state
    directory is recorded in ``errors`` rather than silently reported as empty.
    """
    root = Path(queue_dir)
    wanted = frozenset(collect_states)
    unknown = wanted.difference(STATE_DIRS)
    if unknown:
        raise ValueError(f"Unknown queue states: {sorted(unknown)}")

    counts = {name: 0 for name in STATE_DIRS}
    paths: dict[str, list[Path]] = {name: [] for name in wanted}
    errors: dict[str, str] = {}
    total = 0

    for status_name in STATE_DIRS:
        directory = root / status_name
        count = 0
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if not entry.name.endswith(".json"):
                        continue
                    try:
                        is_file = entry.is_file()
                    except OSError:
                        # Keep the entry counted if the filesystem cannot
                        # classify it; dropping it would silently undercount.
                        is_file = True
                    if not is_file:
                        continue
                    count += 1
                    if status_name in wanted:
                        paths[status_name].append(Path(entry.path))
        except FileNotFoundError:
            errors[status_name] = "directory is missing"
            continue
        except OSError as exc:
            errors[status_name] = exc.strerror or exc.__class__.__name__
            continue
        counts[status_name] = count
        total += count

    return QueueDirectoryScan(
        counts=counts,
        paths=paths,
        errors=errors,
        total=total,
    )


def _video_id_from_execution(execution: Execution) -> str:
    if execution.source_key.startswith("youtube:"):
        return execution.source_key.split(":", 1)[1]
    return execution.source_key.replace(":", "_")


def transcript_is_validated(execution: Execution) -> bool:
    """Deprecated compatibility helper: true when the expected file is present.

    This is a metadata check only. It does not validate transcript contents.
    """
    if not execution.output_path:
        return False
    return _probe_transcript(Path(execution.output_path)).present


def _probe_worker_lock(legacy_lock: str) -> str:
    """Map the lock probe to the historical ``lt status`` compat string."""
    if legacy_lock == "free":
        return "available"
    if legacy_lock in {"shared", "exclusive"}:
        return "held_elsewhere"
    return "unavailable"


def _diagnostic_execution_id(queue_dir: Path) -> str | None:
    """Current job from diagnostic worker state; never opens a queue record.

    Only safe for the pre-0.9 exclusive worker, which is the sole writer of the
    shared diagnostic state while it holds ``worker.lock``. Modern slots must
    treat their own lock metadata as authoritative: ``worker/state.json`` may
    describe a different worker.
    """
    with contextlib.suppress(Exception):
        state = read_worker_state(queue_dir)
        if state is not None and state.active:
            return state.current_execution_id
    return None


def _with_fallback_execution(
    report: WorkerInspection, execution_id: str
) -> WorkerInspection:
    """Return ``report`` with the fallback id visible in its active workers.

    Slot or legacy lock metadata can be missing ``current_execution_id`` while
    the diagnostic worker state still knows it. Filling the first such worker
    keeps ``format_worker_lines()`` and the active-worker payload consistent
    with the reported current execution instead of hiding it.
    """
    updated = list(report.active)
    index = next(
        (i for i, worker in enumerate(updated) if worker.current_execution_id is None),
        None,
    )
    if index is None:
        return report
    updated[index] = replace(updated[index], current_execution_id=execution_id)
    return replace(report, active=tuple(updated))


def _active_worker_payload(report: WorkerInspection) -> list[dict[str, object]]:
    return [
        {
            "slot": worker.slot,
            "hostname": worker.hostname,
            "pid": worker.pid,
            "current_execution_id": worker.current_execution_id,
            "kind": worker.kind,
        }
        for worker in report.active
    ]


def _validate_completed(
    scan: QueueDirectoryScan,
    executions: _ExecutionCache,
    probes: _TranscriptProbeCache,
    *,
    transcripts_root: Path,
    summary: QueueStatusSummary,
) -> None:
    for path in scan.paths["completed"]:
        load = executions.get(path)
        if load.execution is None:
            if load.reason == "disappeared":
                summary.completed_execution_disappeared += 1
            else:
                summary.completed_execution_unreadable += 1
            continue
        execution = load.execution
        expected = resolve_expected_transcript(
            execution, transcripts_root=transcripts_root
        )
        probe = probes.probe(expected)
        if probe.state == "present":
            summary.completed_transcript_present += 1
        elif probe.state == "missing":
            summary.completed_transcript_missing += 1
        elif probe.state == "empty":
            summary.completed_transcript_empty += 1
        elif probe.state == "not_regular":
            summary.completed_transcript_not_regular += 1
        else:
            summary.completed_transcript_inaccessible += 1
    summary.transcript_validation = "metadata_only"


def _compat_status_for_execution(execution: Execution, state_dir: str) -> str:
    if state_dir in {"pending", "retry"}:
        return "pending"
    if state_dir == "processing":
        return "processing"
    if state_dir == "completed":
        return "completed"
    # failed / cancelled
    return "failed"


def _compat_error_for_probe(probe: TranscriptProbe) -> str:
    if probe.state == "empty":
        return "completed execution transcript file is empty"
    if probe.state == "not_regular":
        return "completed execution transcript path is not a regular file"
    if probe.state == "inaccessible":
        return "completed execution transcript file is inaccessible"
    return "completed execution transcript file is missing"


def _compat_selection_key(
    state: str,
    execution: Execution,
    path: Path,
) -> tuple[int, str, int, str]:
    """Total order matching the historical sorted traversal's winner.

    Rank is primary. Among equal ranks the newest ``updated_at`` wins, exactly
    as before. Because ``scandir()`` order is arbitrary, a remaining tie is
    resolved deterministically by state precedence and then by the execution
    filename — the same order produced by iterating ``STATE_DIRS`` over
    ``sorted(directory.glob("*.json"))`` with ``updated_at >=`` replacement.
    """
    return (
        _COMPAT_RANK.get(state, 0),
        execution.updated_at,
        _STATE_PRECEDENCE.get(state, -1),
        path.name,
    )


def _build_compat_statuses(
    scan: QueueDirectoryScan,
    executions: _ExecutionCache,
    probes: _TranscriptProbeCache,
    *,
    transcripts_root: Path,
) -> dict[str, TranscriptStatus]:
    best: dict[str, tuple[tuple[int, str, int, str], str, Execution]] = {}
    for state in STATE_DIRS:
        for path in scan.paths[state]:
            load = executions.get(path)
            if load.execution is None:
                continue
            execution = load.execution
            vid = _video_id_from_execution(execution)
            key = _compat_selection_key(state, execution, path)
            previous = best.get(vid)
            if previous is None or key > previous[0]:
                best[vid] = (key, state, execution)

    by_video: dict[str, TranscriptStatus] = {}
    for vid, (_key, state, execution) in best.items():
        compat_status = _compat_status_for_execution(execution, state)
        error: str | None
        if compat_status == "completed":
            expected = resolve_expected_transcript(
                execution, transcripts_root=transcripts_root
            )
            probe = probes.probe(expected)
            if not probe.present:
                compat_status = "failed"
                error = _compat_error_for_probe(probe)
            else:
                error = execution.error.message if execution.error else None
        else:
            error = execution.error.message if execution.error else None
            if state == "cancelled":
                error = error or "cancelled"
        by_video[vid] = TranscriptStatus(
            url=execution.source,
            video_id=vid,
            status=compat_status,
            attempts=execution.attempts,
            last_attempt=execution.updated_at,
            error_message=error,
            output_file=execution.output_path,
        )
    return by_video


def summarize_queue(
    queue_dir: Path,
    *,
    validate: bool = False,
    write_compat: bool = False,
    transcripts_root: Path | None = None,
) -> QueueStatusSummary:
    """Count executions by state directory; optionally validate/export compat.

    Default mode performs one directory enumeration per state and opens no
    execution or transcript file. ``validate`` adds one metadata-only lookup per
    completed execution's expected transcript. ``write_compat`` builds the
    compatibility view from the same traversal and cached records.
    """
    collect: Iterable[str] = ()
    if validate:
        collect = ("completed",)
    if write_compat:
        collect = STATE_DIRS
    scan = scan_queue_directories(queue_dir, collect_states=collect)

    config: AppConfig | None = None
    with contextlib.suppress(Exception):
        config = load_config()
    max_workers = config.queue.max_workers if config is not None else 1
    if transcripts_root is None:
        transcripts_root = _resolve_transcripts_root(config)

    summary = QueueStatusSummary(
        counts=dict(scan.counts),
        total=scan.total,
        directory_errors=dict(scan.errors),
        queue_dir=Path(queue_dir),
        max_workers=max_workers,
    )

    executions = _ExecutionCache()
    probes = _TranscriptProbeCache()
    if validate:
        _validate_completed(
            scan,
            executions,
            probes,
            transcripts_root=transcripts_root,
            summary=summary,
        )
    if write_compat:
        summary.compat_statuses = _build_compat_statuses(
            scan,
            executions,
            probes,
            transcripts_root=transcripts_root,
        )
        summary.execution_records_skipped = executions.skipped
        summary.execution_records_disappeared = executions.disappeared

    report = inspect_workers(
        queue_dir,
        max_workers,
        processing_owner_fallback=False,
    )
    worker_state_active = report.active_count > 0
    current_id: str | None = None
    if report.active:
        current_id = report.active[0].current_execution_id
        if current_id is None and report.legacy_lock == "exclusive":
            # Only the pre-0.9 exclusive lock guarantees that the shared
            # diagnostic state belongs to this single worker. Modern slots
            # keep their own lock metadata as authority; shared state may
            # belong to another worker, so an absent id stays unknown.
            fallback_id = _diagnostic_execution_id(queue_dir)
            if fallback_id is not None:
                current_id = fallback_id
                report = _with_fallback_execution(report, fallback_id)
    elif report.legacy_lock not in {"exclusive", "shared"}:
        with contextlib.suppress(Exception):
            state = read_worker_state(queue_dir)
            if state is not None and state.active:
                worker_state_active = True
                current_id = state.current_execution_id

    summary.worker_lock = _probe_worker_lock(report.legacy_lock)
    summary.worker_state_active = worker_state_active
    summary.worker_current_execution_id = current_id
    summary.legacy_lock = report.legacy_lock
    summary.worker_lines = format_worker_lines(report)
    summary.active_workers = _active_worker_payload(report)
    return summary


def build_compat_batch_status(queue_dir: Path) -> dict[str, TranscriptStatus]:
    """Build a ``batch_status.json``-shaped view from queue authority."""
    scan = scan_queue_directories(queue_dir, collect_states=STATE_DIRS)
    config: AppConfig | None = None
    with contextlib.suppress(Exception):
        config = load_config()
    transcripts_root = _resolve_transcripts_root(config)
    executions = _ExecutionCache()
    probes = _TranscriptProbeCache()
    return _build_compat_statuses(
        scan,
        executions,
        probes,
        transcripts_root=transcripts_root,
    )


def write_compat_statuses(
    statuses: dict[str, TranscriptStatus], output_path: Path
) -> Path:
    """Publish a precomputed compatibility view to ``batch_status.json``."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    store = JsonStatusStore(output_path)
    store.save(statuses)
    return output_path


def write_compat_batch_status(queue_dir: Path, output_path: Path) -> Path:
    """Regenerate compatibility ``batch_status.json`` from the queue."""
    statuses = build_compat_batch_status(queue_dir)
    return write_compat_statuses(statuses, output_path)


def failed_executions_report(queue_dir: Path) -> list[Execution]:
    """Return failed (and cancelled) executions from queue authority."""
    from local_transcribe.services.queue_store import QueueStore

    store = QueueStore(queue_dir)
    failed = store.list_executions(status="failed")
    cancelled = store.list_executions(status="cancelled")
    return failed + cancelled


def write_failure_report(queue_dir: Path, output_path: Path) -> tuple[Path, int]:
    """Write a plain-text failure report from queue authority."""
    items = failed_executions_report(queue_dir)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"Failed / cancelled executions — {datetime.now().isoformat(timespec='seconds')}",
        "=" * 80,
        "",
    ]
    for ex in items:
        err = ex.error.message if ex.error else ""
        category = ex.error.category if ex.error else ex.status
        lines.extend(
            [
                f"Source: {ex.source}",
                f"Source key: {ex.source_key}",
                f"Execution ID: {ex.execution_id}",
                f"Status: {ex.status}",
                f"Attempts: {ex.attempts}",
                f"Category: {category}",
                f"Error: {err}",
                "-" * 80,
            ]
        )
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path, len(items)


def dump_summary_json(summary: QueueStatusSummary) -> str:
    payload = {
        "queue_dir": str(summary.queue_dir) if summary.queue_dir else None,
        "counts": summary.counts,
        "total": summary.total,
        "scan_complete": summary.scan_complete,
        "directory_errors": summary.directory_errors,
        "transcript_validation": summary.transcript_validation,
        "completed_transcript_present": summary.completed_transcript_present,
        "completed_transcript_missing": summary.completed_transcript_missing,
        "completed_transcript_empty": summary.completed_transcript_empty,
        "completed_transcript_not_regular": summary.completed_transcript_not_regular,
        "completed_transcript_inaccessible": summary.completed_transcript_inaccessible,
        "completed_execution_unreadable": summary.completed_execution_unreadable,
        "completed_execution_disappeared": summary.completed_execution_disappeared,
        "execution_records_skipped": summary.execution_records_skipped,
        "execution_records_disappeared": summary.execution_records_disappeared,
        "worker_lock": summary.worker_lock,
        "worker_state_active": summary.worker_state_active,
        "worker_current_execution_id": summary.worker_current_execution_id,
        "max_workers": summary.max_workers,
        "legacy_lock": summary.legacy_lock,
        "active_workers": summary.active_workers,
    }
    return json.dumps(payload, indent=2) + "\n"
