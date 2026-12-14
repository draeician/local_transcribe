"""Filesystem-operation limits for queue status and explicit audit modes."""

from __future__ import annotations

import json
import multiprocessing as mp
import os
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from typer.testing import CliRunner

from local_transcribe.cli import app
from local_transcribe.services.queue_models import (
    STATE_DIRS,
    Execution,
    ExecutionError,
)
from local_transcribe.services.queue_paths import initialize_queue_layout
from local_transcribe.services.queue_reporting import (
    QueueDirectoryScan,
    _build_compat_statuses,
    _ExecutionCache,
    _TranscriptProbeCache,
    build_compat_batch_status,
    summarize_queue,
)
from local_transcribe.services.worker_slots import try_acquire_slot
from local_transcribe.services.worker_state import WorkerState, write_worker_state

runner = CliRunner()


def _queue(tmp_path: Path) -> Path:
    q = tmp_path / "q"
    initialize_queue_layout(q)
    return q


def _write_execution(
    queue: Path,
    *,
    execution_id: str,
    status: str,
    source_key: str = "youtube:dQw4w9WgXcQ",
    source: str = "https://youtu.be/dQw4w9WgXcQ",
    source_type: str = "youtube",
    generation: int = 1,
    updated_at: str = "2026-11-01T10:00:00+00:00",
    output_path: str | None = None,
    attempts: int = 0,
    error_message: str | None = None,
) -> Path:
    execution = Execution(
        execution_id=execution_id,
        source_key=source_key,
        generation=generation,
        source=source,
        source_type=source_type,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        created_at=updated_at,
        updated_at=updated_at,
        available_at=updated_at,
        output_path=output_path,
        attempts=attempts,
        error=(
            ExecutionError(category="internal_error", message=error_message)
            if error_message is not None
            else None
        ),
    )
    path = queue / status / f"{execution_id}.json"
    path.write_text(json.dumps(execution.to_dict()), encoding="utf-8")
    return path


def _under(path: str | os.PathLike[str], root: Path) -> bool:
    try:
        Path(path).relative_to(root)
    except ValueError:
        return False
    return True


@dataclass
class FsOps:
    """Record filesystem calls made by the code under test."""

    scandir_dirs: list[str] = field(default_factory=list)
    stat_paths: list[str] = field(default_factory=list)
    read_paths: list[str] = field(default_factory=list)
    write_paths: list[str] = field(default_factory=list)
    removed_paths: list[str] = field(default_factory=list)

    def execution_reads(self, queue: Path) -> list[str]:
        return [
            path
            for path in self.read_paths
            if _under(path, queue) and Path(path).parent.name in {
                "pending",
                "processing",
                "retry",
                "completed",
                "failed",
                "cancelled",
            }
        ]


@contextmanager
def _record_fs(monkeypatch: pytest.MonkeyPatch) -> Iterator[FsOps]:
    ops = FsOps()
    real_scandir = os.scandir
    real_stat = os.stat
    real_read_text = Path.read_text
    real_write_text = Path.write_text
    real_unlink = Path.unlink

    def scandir(path: str | os.PathLike[str]):  # type: ignore[no-untyped-def]
        ops.scandir_dirs.append(os.path.normpath(os.fspath(path)))
        return real_scandir(path)

    def stat(path: str | os.PathLike[str], *args, **kwargs):  # type: ignore[no-untyped-def]
        ops.stat_paths.append(os.path.normpath(os.fspath(path)))
        return real_stat(path, *args, **kwargs)

    def read_text(self: Path, *args, **kwargs):  # type: ignore[no-untyped-def]
        ops.read_paths.append(os.path.normpath(str(self)))
        return real_read_text(self, *args, **kwargs)

    def write_text(self: Path, *args, **kwargs):  # type: ignore[no-untyped-def]
        ops.write_paths.append(os.path.normpath(str(self)))
        return real_write_text(self, *args, **kwargs)

    def unlink(self: Path, *args, **kwargs):  # type: ignore[no-untyped-def]
        ops.removed_paths.append(os.path.normpath(str(self)))
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(os, "scandir", scandir)
    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(Path, "write_text", write_text)
    monkeypatch.setattr(Path, "unlink", unlink)
    yield ops


def _status(tmp_path: Path, queue: Path, *extra: str):  # type: ignore[no-untyped-def]
    return runner.invoke(
        app,
        [
            "status",
            "--queue-dir",
            str(queue),
            "--output-dir",
            str(tmp_path / "compat-out"),
            *extra,
        ],
    )


def test_default_status_counts_directory_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    expected = {
        "pending": 2,
        "processing": 1,
        "retry": 1,
        "completed": 3,
        "failed": 2,
        "cancelled": 1,
    }
    for status, count in expected.items():
        for index in range(count):
            _write_execution(
                q,
                execution_id=f"{status}-{index}",
                status=status,
                source_key=f"youtube:{status}{index:08d}",
            )

    summary = summarize_queue(q)
    assert summary.total == sum(expected.values())
    assert summary.counts == expected
    assert summary.scan_complete

    result = _status(tmp_path, q)
    assert result.exit_code == 0, result.output
    assert "Total" in result.output
    assert str(sum(expected.values())) in result.output
    for status in expected:
        assert status in result.output


def test_default_status_ignores_non_file_json_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    _write_execution(q, execution_id="completed-0", status="completed")
    (q / "completed" / "not-an-execution.json").mkdir()

    summary = summarize_queue(q)
    assert summary.counts["completed"] == 1
    assert summary.total == 1

    result = _status(tmp_path, q)
    assert result.exit_code == 0, result.output
    assert "Total" in result.output


def test_default_status_opens_no_execution_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    for index in range(5):
        _write_execution(q, execution_id=f"completed-{index}", status="completed")

    with _record_fs(monkeypatch) as ops:
        result = _status(tmp_path, q)
    assert result.exit_code == 0, result.output
    assert ops.execution_reads(q) == []


def test_default_status_performs_zero_transcript_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    expected = transcripts / "dQw4w9WgXcQ.json"
    expected.write_text('{"transcript": "x"}', encoding="utf-8")
    _write_execution(
        q,
        execution_id="completed-0",
        status="completed",
        output_path=str(expected),
    )

    with _record_fs(monkeypatch) as ops:
        result = _status(tmp_path, q)
    assert result.exit_code == 0, result.output
    assert not [path for path in ops.stat_paths if _under(path, transcripts)]
    assert "Transcript validation: not performed" in result.output


def test_default_status_never_creates_or_rewrites_compat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    _write_execution(q, execution_id="pending-0", status="pending")
    compat = tmp_path / "compat-out" / "batch_status.json"
    compat.parent.mkdir()
    compat.write_text('{"keep": true}\n', encoding="utf-8")

    result = _status(tmp_path, q)
    assert result.exit_code == 0, result.output
    assert compat.read_text(encoding="utf-8") == '{"keep": true}\n'

    other = tmp_path / "other-out"
    result = runner.invoke(
        app, ["status", "--queue-dir", str(q), "--output-dir", str(other)]
    )
    assert result.exit_code == 0, result.output
    assert not (other / "batch_status.json").exists()


def test_validate_detects_present_missing_and_empty(
    tmp_path: Path,
) -> None:
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    present = transcripts / "present.json"
    present.write_text('{"transcript": "ok"}', encoding="utf-8")
    empty = transcripts / "empty.json"
    empty.write_bytes(b"")

    _write_execution(
        q,
        execution_id="present",
        status="completed",
        source_key="youtube:present0001",
        output_path=str(present),
    )
    _write_execution(
        q,
        execution_id="missing",
        status="completed",
        source_key="youtube:missing0001",
        output_path=str(transcripts / "missing.json"),
    )
    _write_execution(
        q,
        execution_id="empty",
        status="completed",
        source_key="youtube:empty000001",
        output_path=str(empty),
    )
    _write_execution(
        q,
        execution_id="not-regular",
        status="completed",
        source_key="youtube:notregular1",
        output_path=str(transcripts),
    )

    summary = summarize_queue(q, validate=True, transcripts_root=transcripts)
    assert summary.transcript_validation == "metadata_only"
    assert summary.completed_transcript_present == 1
    assert summary.completed_transcript_missing == 1
    assert summary.completed_transcript_empty == 1
    assert summary.completed_transcript_not_regular == 1

    result = _status(tmp_path, q, "--validate")
    assert result.exit_code == 0, result.output
    assert "completed (transcript file present)" in result.output
    assert "transcript missing" in result.output
    assert "transcript empty" in result.output
    assert "transcript not a regular file" in result.output
    assert "Contents were not validated" in result.output


def test_validate_uses_explicit_output_dir_for_fallback_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    output = tmp_path / "compat-out"
    output.mkdir()
    (output / "fallback0001.json").write_text(
        '{"transcript": "ok"}', encoding="utf-8"
    )
    _write_execution(
        q,
        execution_id="completed-0",
        status="completed",
        source_key="youtube:fallback0001",
    )

    summary = summarize_queue(q, validate=True, transcripts_root=output)
    assert summary.completed_transcript_present == 1

    result = _status(tmp_path, q, "--validate")
    assert result.exit_code == 0, result.output
    assert "completed (transcript file present)" in result.output


def test_validation_uses_direct_lookup_not_directory_enumeration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    expected = transcripts / "expected0001.json"
    expected.write_text('{"transcript": "ok"}', encoding="utf-8")
    for index in range(10):
        (transcripts / f"unrelated-{index}.json").write_text("{}", encoding="utf-8")
    _write_execution(
        q,
        execution_id="completed-0",
        status="completed",
        source_key="youtube:expected0001",
        output_path=str(expected),
    )

    with _record_fs(monkeypatch) as ops:
        summary = summarize_queue(q, validate=True, transcripts_root=transcripts)
    assert summary.completed_transcript_present == 1
    assert str(transcripts) not in ops.scandir_dirs
    transcript_stats = [path for path in ops.stat_paths if _under(path, transcripts)]
    assert transcript_stats == [os.path.normpath(str(expected))]


def test_combined_validate_and_compat_scan_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    for index in range(3):
        output = transcripts / f"video{index:07d}.json"
        output.write_text('{"transcript": "ok"}', encoding="utf-8")
        _write_execution(
            q,
            execution_id=f"completed-{index}",
            status="completed",
            source_key=f"youtube:video{index:07d}",
            output_path=str(output),
        )
    _write_execution(q, execution_id="pending-0", status="pending")

    with _record_fs(monkeypatch) as ops:
        result = _status(tmp_path, q, "--validate", "--write-compat")
    assert result.exit_code == 0, result.output
    assert (tmp_path / "compat-out" / "batch_status.json").is_file()

    state_dirs = {
        "pending",
        "processing",
        "retry",
        "completed",
        "failed",
        "cancelled",
    }
    scanned = Counter(
        Path(path).name for path in ops.scandir_dirs if Path(path).name in state_dirs
    )
    assert scanned == Counter({name: 1 for name in state_dirs})


def test_combined_parses_each_execution_at_most_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    for index in range(4):
        output = transcripts / f"video{index:07d}.json"
        output.write_text('{"transcript": "ok"}', encoding="utf-8")
        _write_execution(
            q,
            execution_id=f"completed-{index}",
            status="completed",
            source_key=f"youtube:video{index:07d}",
            output_path=str(output),
        )
    _write_execution(q, execution_id="failed-0", status="failed")

    with _record_fs(monkeypatch) as ops:
        result = _status(tmp_path, q, "--validate", "--write-compat")
    assert result.exit_code == 0, result.output
    reads = Counter(ops.execution_reads(q))
    assert reads
    assert all(count == 1 for count in reads.values()), reads


def test_combined_stats_each_unique_transcript_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    shared = transcripts / "shared00001.json"
    shared.write_text('{"transcript": "ok"}', encoding="utf-8")
    other = transcripts / "other000001.json"
    other.write_text('{"transcript": "ok"}', encoding="utf-8")

    _write_execution(
        q,
        execution_id="completed-a",
        status="completed",
        source_key="youtube:shared00001",
        output_path=str(shared),
        updated_at="2026-11-01T10:00:00+00:00",
    )
    _write_execution(
        q,
        execution_id="completed-b",
        status="completed",
        source_key="youtube:shared00001",
        output_path=str(shared),
        updated_at="2026-11-02T10:00:00+00:00",
    )
    _write_execution(
        q,
        execution_id="completed-c",
        status="completed",
        source_key="youtube:other000001",
        output_path=str(other),
    )

    with _record_fs(monkeypatch) as ops:
        result = _status(tmp_path, q, "--validate", "--write-compat")
    assert result.exit_code == 0, result.output
    transcript_stats = Counter(
        os.path.normpath(path)
        for path in ops.stat_paths
        if _under(path, transcripts)
    )
    assert transcript_stats[os.path.normpath(str(shared))] == 1
    assert transcript_stats[os.path.normpath(str(other))] == 1
    assert all(count == 1 for count in transcript_stats.values())


def test_compat_schema_and_selection_semantics(tmp_path: Path) -> None:
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    completed_output = transcripts / "samevideo001.json"
    completed_output.write_text('{"transcript": "ok"}', encoding="utf-8")

    _write_execution(
        q,
        execution_id="completed-old",
        status="completed",
        source_key="youtube:samevideo001",
        output_path=str(completed_output),
        updated_at="2026-11-01T10:00:00+00:00",
    )
    _write_execution(
        q,
        execution_id="failed-new",
        status="failed",
        source_key="youtube:samevideo001",
        updated_at="2026-11-03T10:00:00+00:00",
    )
    _write_execution(
        q,
        execution_id="completed-newer",
        status="completed",
        source_key="youtube:samevideo001",
        output_path=str(completed_output),
        updated_at="2026-11-02T10:00:00+00:00",
    )

    statuses = build_compat_batch_status(q)
    entry = statuses["samevideo001"]
    assert set(entry.__dict__) == {
        "url",
        "video_id",
        "status",
        "attempts",
        "last_attempt",
        "error_message",
        "output_file",
        "duration_seconds",
    }
    assert entry.status == "completed"
    assert entry.last_attempt == "2026-11-02T10:00:00+00:00"


def test_worker_reporting_remains_lock_backed(tmp_path: Path) -> None:
    q = _queue(tmp_path)
    held = try_acquire_slot(
        q,
        0,
        extra={
            "hostname": "worker-test",
            "pid": 4242,
            "current_execution_id": "exec-1",
        },
    )
    assert held is not None
    try:
        summary = summarize_queue(q)
        assert summary.max_workers == 1
        assert summary.active_workers
        lines = "\n".join(summary.worker_lines)
        assert "Worker cap: 1" in lines
        assert "Active workers: 1/1" in lines
        assert "host=worker-test" in lines
        assert "pid=4242" in lines
        assert "job=exec-1" in lines
    finally:
        held.release()


def test_legacy_cli_flags_remain_functional(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    _write_execution(q, execution_id="pending-0", status="pending")

    no_write = _status(tmp_path, q, "--no-write-compat")
    assert no_write.exit_code == 0, no_write.output
    assert not (tmp_path / "compat-out" / "batch_status.json").exists()

    write = _status(tmp_path, q, "--write-compat")
    assert write.exit_code == 0, write.output
    assert (tmp_path / "compat-out" / "batch_status.json").is_file()

    help_result = runner.invoke(app, ["status", "--help"])
    assert help_result.exit_code == 0
    assert "--validate" in help_result.output
    assert "--no-write-compat" in help_result.output


def test_write_compat_refuses_incomplete_scan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    _write_execution(q, execution_id="pending-0", status="pending")
    (q / "retry").rmdir()
    compat = tmp_path / "compat-out" / "batch_status.json"
    compat.parent.mkdir()
    compat.write_text('{"keep": true}\n', encoding="utf-8")

    result = _status(tmp_path, q, "--write-compat")
    assert result.exit_code == 1, result.output
    assert "Refusing to write compatibility" in result.output
    assert "queue scan is incomplete" in result.output
    assert compat.read_text(encoding="utf-8") == '{"keep": true}\n'


def test_write_compat_refuses_unreadable_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    (q / "completed" / "bad.json").write_text("{not valid json", encoding="utf-8")
    compat = tmp_path / "compat-out" / "batch_status.json"
    compat.parent.mkdir()
    compat.write_text('{"keep": true}\n', encoding="utf-8")

    result = _status(tmp_path, q, "--write-compat")
    assert result.exit_code == 1, result.output
    assert "Refusing to write compatibility" in result.output
    assert "unreadable" in result.output
    assert compat.read_text(encoding="utf-8") == '{"keep": true}\n'


def test_non_youtube_and_multiple_generations_supported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    for name in ("local_abc123.json", "audio-stem.json", "vid12345678.json"):
        (transcripts / name).write_text('{"transcript": "ok"}', encoding="utf-8")
    config_dir = tmp_path / "xdg" / "local-transcribe"
    config_dir.mkdir(parents=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    (config_dir / "config.yaml").write_text(
        f"transcripts:\n  root: {transcripts}\n", encoding="utf-8"
    )

    _write_execution(
        q,
        execution_id="local-0",
        status="completed",
        source_key="local:abc123",
        source="/tmp/audio.bin",
        source_type="local_file",
    )
    _write_execution(
        q,
        execution_id="file-0",
        status="completed",
        source_key="file:audio-stem",
        source="/tmp/audio-stem.m4a",
        source_type="local_file",
    )
    _write_execution(
        q,
        execution_id="youtube-gen1",
        status="completed",
        source_key="youtube:vid12345678",
        generation=1,
        updated_at="2026-11-01T10:00:00+00:00",
    )
    _write_execution(
        q,
        execution_id="youtube-gen2",
        status="completed",
        source_key="youtube:vid12345678",
        generation=2,
        updated_at="2026-11-02T10:00:00+00:00",
    )

    summary = summarize_queue(q, validate=True, transcripts_root=transcripts)
    assert summary.completed_transcript_present == 4

    statuses = build_compat_batch_status(q)
    assert statuses["vid12345678"].status == "completed"
    assert statuses["vid12345678"].last_attempt == "2026-11-02T10:00:00+00:00"


def test_concurrent_disappearance_does_not_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    q = _queue(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    output = transcripts / "vanish00001.json"
    output.write_text('{"transcript": "ok"}', encoding="utf-8")
    path = _write_execution(
        q,
        execution_id="vanishing",
        status="completed",
        source_key="youtube:vanish00001",
        output_path=str(output),
    )

    real_read_text = Path.read_text

    def vanishing_read_text(self: Path, *args, **kwargs):  # type: ignore[no-untyped-def]
        if self == path:
            path.unlink(missing_ok=True)
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", vanishing_read_text)

    summary = summarize_queue(q, validate=True, transcripts_root=transcripts)
    assert summary.counts["completed"] == 1
    assert summary.completed_execution_disappeared == 1
    assert summary.completed_execution_unreadable == 0
    assert summary.completed_transcript_present == 0


def test_malformed_records_and_inaccessible_dirs_are_truthful(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    malformed = q / "completed" / "malformed.json"
    malformed.write_text("{not valid json", encoding="utf-8")
    (q / "retry").rmdir()

    summary = summarize_queue(q, validate=True)
    assert summary.completed_execution_unreadable == 1
    assert "retry" in summary.directory_errors
    assert not summary.scan_complete

    failing_dir = q / "failed"
    real_scandir = os.scandir

    def failing_scandir(path: str | os.PathLike[str]):  # type: ignore[no-untyped-def]
        if Path(path) == failing_dir:
            raise PermissionError("permission denied")
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", failing_scandir)
    result = _status(tmp_path, q)
    assert result.exit_code == 0, result.output
    assert "failed/ unavailable" in result.output
    assert "unavailable" in result.output


def test_default_status_does_not_modify_queue_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    paths = [
        _write_execution(q, execution_id="pending-0", status="pending"),
        _write_execution(q, execution_id="completed-0", status="completed"),
        _write_execution(q, execution_id="failed-0", status="failed"),
    ]
    before = {
        path: (path.read_bytes(), path.stat().st_mtime_ns) for path in paths
    }

    with _record_fs(monkeypatch) as ops:
        result = _status(tmp_path, q)
    assert result.exit_code == 0, result.output

    after = {
        path: (path.read_bytes(), path.stat().st_mtime_ns) for path in paths
    }
    assert after == before
    assert not [path for path in ops.write_paths if _under(path, q)]
    assert not [path for path in ops.removed_paths if _under(path, q)]


def _compat_for_enumeration(
    queue: Path,
    paths_by_state: dict[str, list[Path]],
    transcripts_root: Path,
) -> dict[str, object]:
    scan = QueueDirectoryScan(
        counts={name: len(paths_by_state.get(name, [])) for name in STATE_DIRS},
        paths={name: list(paths_by_state.get(name, [])) for name in STATE_DIRS},
        errors={},
        total=sum(len(paths) for paths in paths_by_state.values()),
    )
    statuses = _build_compat_statuses(
        scan,
        _ExecutionCache(),
        _TranscriptProbeCache(),
        transcripts_root=transcripts_root,
    )
    return {vid: dict(status.__dict__) for vid, status in statuses.items()}


def test_compat_selection_is_deterministic_when_rank_and_timestamp_tie(
    tmp_path: Path,
) -> None:
    """Reversed scandir orders must select the same execution and result."""
    q = _queue(tmp_path)
    same_time = "2026-11-05T10:00:00+00:00"
    first = "youtube:tie00000001"
    second = "youtube:tie00000002"

    # Equal rank across states (failed and cancelled both rank 3) and equal
    # timestamps: the later state in STATE_DIRS must win, as before.
    _write_execution(
        q,
        execution_id="failed-a",
        status="failed",
        source_key=first,
        updated_at=same_time,
        attempts=1,
        error_message="failed-a",
    )
    _write_execution(
        q,
        execution_id="failed-z",
        status="failed",
        source_key=first,
        updated_at=same_time,
        attempts=2,
        error_message="failed-z",
    )
    _write_execution(
        q,
        execution_id="cancelled-a",
        status="cancelled",
        source_key=first,
        updated_at=same_time,
        attempts=3,
    )
    # Equal rank within one state and equal timestamps: the lexicographically
    # greater execution filename must win, matching sorted traversal.
    _write_execution(
        q,
        execution_id="failed-b",
        status="failed",
        source_key=second,
        updated_at=same_time,
        attempts=4,
        error_message="failed-b",
    )
    _write_execution(
        q,
        execution_id="failed-y",
        status="failed",
        source_key=second,
        updated_at=same_time,
        attempts=5,
        error_message="failed-y",
    )

    forward = {name: sorted((q / name).glob("*.json")) for name in STATE_DIRS}
    backward = {name: list(reversed(paths)) for name, paths in forward.items()}

    first_pass = _compat_for_enumeration(q, forward, tmp_path / "transcripts")
    second_pass = _compat_for_enumeration(q, backward, tmp_path / "transcripts")

    assert first_pass == second_pass
    assert first_pass["tie00000001"]["status"] == "failed"
    assert first_pass["tie00000001"]["attempts"] == 3
    assert first_pass["tie00000001"]["error_message"] == "cancelled"
    assert first_pass["tie00000002"]["attempts"] == 5
    assert first_pass["tie00000002"]["error_message"] == "failed-y"


def _hold_legacy_exclusive_lock(queue_dir: str, ready: str, stop: str) -> None:
    from local_transcribe.services.worker_lock import WorkerLock, worker_lock_path

    lock = WorkerLock.acquire(worker_lock_path(Path(queue_dir)))
    Path(ready).write_text("ready", encoding="utf-8")
    try:
        deadline = time.time() + 30
        while time.time() < deadline and not Path(stop).exists():
            time.sleep(0.02)
    finally:
        lock.release()


def test_legacy_lock_worker_state_execution_is_visible(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    plain,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    write_worker_state(
        q,
        WorkerState(
            worker_id="legacy-worker",
            hostname="legacy-host",
            pid=9999,
            queue_uuid="legacy-queue",
            started_at="2026-11-01T10:00:00+00:00",
            heartbeat_at="2026-11-01T10:00:00+00:00",
            current_execution_id="legacy-exec-7",
            active=True,
        ),
    )
    ready = tmp_path / "legacy-ready"
    stop = tmp_path / "legacy-stop"
    process = mp.Process(
        target=_hold_legacy_exclusive_lock,
        args=(str(q), str(ready), str(stop)),
        daemon=True,
    )
    process.start()
    try:
        deadline = time.time() + 10
        while time.time() < deadline and not ready.exists():
            time.sleep(0.02)
        assert ready.exists(), "legacy lock holder did not start"
        assert summarize_queue(q).legacy_lock == "exclusive"

        summary = summarize_queue(q)
        assert summary.worker_state_active
        assert summary.worker_current_execution_id == "legacy-exec-7"
        assert any(
            "job=legacy-exec-7" in line for line in summary.worker_lines
        ), summary.worker_lines
        assert summary.active_workers
        assert (
            summary.active_workers[0]["current_execution_id"] == "legacy-exec-7"
        )

        result = _status(tmp_path, q)
        assert result.exit_code == 0, result.output
        assert "legacy-exec-7" in plain(result.output)
    finally:
        stop.write_text("stop", encoding="utf-8")
        process.join(timeout=10)
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)


def test_modern_slot_metadata_execution_is_visible(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    plain,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    q = _queue(tmp_path)
    held = try_acquire_slot(
        q,
        0,
        extra={
            "hostname": "slot-host",
            "pid": 5555,
            "current_execution_id": "slot-exec-9",
        },
    )
    assert held is not None
    try:
        summary = summarize_queue(q)
        assert summary.worker_current_execution_id == "slot-exec-9"
        assert any(
            "job=slot-exec-9" in line for line in summary.worker_lines
        ), summary.worker_lines
        assert summary.active_workers
        assert summary.active_workers[0]["current_execution_id"] == "slot-exec-9"

        result = _status(tmp_path, q)
        assert result.exit_code == 0, result.output
        assert "slot-exec-9" in plain(result.output)
    finally:
        held.release()


def test_modern_slots_do_not_reuse_shared_diagnostic_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    plain,  # type: ignore[no-untyped-def]
) -> None:
    """Shared worker/state.json must never fill another slot's missing id."""
    config_dir = tmp_path / "xdg" / "local-transcribe"
    config_dir.mkdir(parents=True)
    (config_dir / "config.yaml").write_text(
        "queue:\n  max_workers: 2\n", encoding="utf-8"
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))

    q = _queue(tmp_path)
    slot0 = try_acquire_slot(
        q,
        0,
        extra={"hostname": "worker-a", "pid": 1111},
    )
    slot1 = try_acquire_slot(
        q,
        1,
        extra={
            "hostname": "worker-b",
            "pid": 2222,
            "current_execution_id": "other-worker-exec",
        },
    )
    assert slot0 is not None and slot1 is not None
    try:
        # The shared diagnostic file describes worker 1, not worker 0.
        write_worker_state(
            q,
            WorkerState(
                worker_id="worker-b",
                hostname="worker-b",
                pid=2222,
                queue_uuid="two-worker-queue",
                started_at="2026-11-01T10:00:00+00:00",
                heartbeat_at="2026-11-01T10:00:00+00:00",
                current_execution_id="other-worker-exec",
                active=True,
                slot=1,
            ),
        )

        summary = summarize_queue(q)
        assert summary.max_workers == 2
        assert summary.worker_current_execution_id is None
        by_slot = {
            worker["slot"]: worker["current_execution_id"]
            for worker in summary.active_workers
        }
        assert by_slot == {0: None, 1: "other-worker-exec"}

        slot0_line = next(
            line for line in summary.worker_lines if "slot 0 " in line
        )
        assert "job=-" in slot0_line
        assert "other-worker-exec" not in slot0_line

        result = _status(tmp_path, q)
        assert result.exit_code == 0, result.output
        text = plain(result.output)
        slot0_cli = next(line for line in text.splitlines() if "slot 0 " in line)
        assert "job=-" in slot0_cli
        assert "other-worker-exec" not in slot0_cli
        slot1_cli = next(line for line in text.splitlines() if "slot 1 " in line)
        assert "job=other-worker-exec" in slot1_cli
    finally:
        slot0.release()
        slot1.release()
