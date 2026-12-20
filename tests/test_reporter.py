"""Testes do reporter (rich e JSON)."""

from __future__ import annotations

from io import StringIO

from rich.console import Console

from torrscan.models import Finding, ScanReport, TorrentFileEntry, TorrentMeta
from torrscan.reporter import (
    format_size,
    render_report,
    report_to_dict,
    report_to_json,
    truncate_path,
)
from torrscan.rules import scan_meta


def _console(width: int) -> tuple[Console, StringIO]:
    buffer = StringIO()
    console = Console(
        file=buffer,
        width=width,
        force_terminal=False,
        color_system=None,
    )
    return console, buffer


def _long_path_meta() -> TorrentMeta:
    path = "downloads/" * 20 + "setup.exe"
    entry = TorrentFileEntry(path=path, length=100)
    return TorrentMeta(
        name="pacote",
        info_hash="a" * 40,
        total_size=100,
        piece_length=16384,
        pieces=1,
        files=(entry,),
    )


def test_format_size() -> None:
    assert format_size(0) == "0 B"
    assert format_size(1023) == "1023 B"
    assert format_size(1024) == "1.0 KiB"
    assert format_size(1536) == "1.5 KiB"
    assert format_size(1024**2) == "1.0 MiB"
    assert format_size(10 * 1024**2) == "10.0 MiB"


def test_truncate_path() -> None:
    assert truncate_path("curto.txt") == "curto.txt"

    long_path = "pasta/" * 10 + "dropper.exe"
    shortened = truncate_path(long_path, 24)

    assert len(shortened) == 24
    assert "..." in shortened
    assert shortened.endswith("dropper.exe")
    assert truncate_path(long_path, 3) == long_path[:3]


def test_render_at_80_columns_truncates_path() -> None:
    meta = _long_path_meta()
    report = scan_meta(meta)

    console, buffer = _console(80)
    render_report(report, console=console)
    text = buffer.getvalue()

    assert "torrscan" in text
    assert "pacote" in text
    assert "a" * 40 in text
    assert "ALTO_RISCO" in text
    assert "EXECUTABLE_FILE" in text
    assert "..." in text
    assert meta.files[0].path not in text
    assert all(len(line) <= 80 for line in text.splitlines())


def test_render_at_100_columns() -> None:
    meta = _long_path_meta()
    report = scan_meta(meta)

    console, buffer = _console(100)
    render_report(report, console=console)
    text = buffer.getvalue()

    assert "ALTO_RISCO" in text
    assert all(len(line) <= 100 for line in text.splitlines())


def test_render_error() -> None:
    report = ScanReport(
        torrent_path="arquivo.torrent",
        meta=None,
        error="falha de teste",
        exit_code=3,
    )

    console, buffer = _console(80)
    render_report(report, console=console)
    text = buffer.getvalue()

    assert "ERRO" in text
    assert "falha de teste" in text
    assert "exit 3" in text


def test_report_json_is_stable() -> None:
    report = scan_meta(_long_path_meta())

    assert report_to_json(report) == report_to_json(report)
    payload = report_to_dict(report)
    assert payload["tool"] == "torrscan"
    assert payload["exit_code"] == 2
    assert payload["torrent"]["name"] == "pacote"
    assert payload["findings"][0]["rule_id"] == "EXECUTABLE_FILE"


def test_render_does_not_interpret_markup() -> None:
    meta = TorrentMeta(
        name="pacote",
        info_hash="a" * 40,
        total_size=1,
        piece_length=16384,
        files=(TorrentFileEntry(path="[red]evil.exe", length=1),),
    )
    report = scan_meta(meta)

    console, buffer = _console(80)
    render_report(report, console=console)
    text = buffer.getvalue()

    assert "[red]evil.exe" in text


def test_error_report_hides_torrent_and_findings_in_json() -> None:
    meta = _long_path_meta()
    finding = Finding(
        code="EXECUTABLE_FILE",
        message="extensão executável perigosa: .exe",
        risk_level="ALTO_RISCO",
        score=55,
        file_path="setup.exe",
    )
    report = ScanReport(
        torrent_path="arquivo.torrent",
        meta=meta,
        findings=(finding,),
        risk_level="ALTO_RISCO",
        score=55,
        exit_code=3,
        error="falha de teste",
    )

    payload = report_to_dict(report)
    assert payload["ok"] is False
    assert payload["risk_level"] is None
    assert payload["torrent"] is None
    assert payload["findings"] == []

    console, buffer = _console(80)
    render_report(report, console=console)
    text = buffer.getvalue()
    assert "ERRO" in text
    assert "falha de teste" in text
