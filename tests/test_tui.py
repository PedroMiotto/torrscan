"""Testes da TUI (seleção, resultado e navegação)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import bencodepy
import pytest

pytest.importorskip("textual")

from textual.widgets import Static  # noqa: E402

from torrscan import DEFAULT_MAX_SIZE  # noqa: E402
from torrscan.tui.app import (  # noqa: E402
    ResultScreen,
    SelectorScreen,
    TorrscanApp,
    _build_findings_renderable,
    _build_security_renderable,
    _resolve_start_dir,
    _risk_badge,
    run_tui,
    scan_torrent,
)

PIECES = b"\x00" * 20


def _build(info: dict) -> bytes:
    return bencodepy.encode({b"info": info})


def _safe_torrent() -> bytes:
    info = {
        b"name": b"filme.mkv",
        b"length": 1024,
        b"piece length": 16384,
        b"pieces": PIECES,
    }
    return _build(info)


def _risky_torrent() -> bytes:
    info = {
        b"name": b"pacote",
        b"piece length": 16384,
        b"pieces": PIECES,
        b"files": [{b"length": 10, b"path": [b"setup.exe"]}],
    }
    return _build(info)


def _attention_torrent() -> bytes:
    info = {
        b"name": b"disco.iso",
        b"length": 10,
        b"piece length": 16384,
        b"pieces": PIECES,
    }
    return _build(info)


def _write(tmp_path: Path, name: str, data: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _panel_title(screen, selector: str) -> str:
    content = screen.query_one(selector, Static).content
    return content.title.plain


def test_default_start_dir_resolves_to_existing_directory() -> None:
    start_dir = _resolve_start_dir(None)

    assert start_dir.is_dir()


def test_app_without_start_dir_opens_selector(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.chdir(tmp_path)
    app = TorrscanApp()

    async def scenario() -> None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen, SelectorScreen)

    asyncio.run(scenario())


def test_run_tui_defaults_to_strict_offline_and_default_max_bytes(
    monkeypatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeApp:
        def __init__(self, start_dir=None, *, mode, max_bytes):
            captured.update(
                {"start_dir": start_dir, "mode": mode, "max_bytes": max_bytes}
            )

        def run(self) -> int:
            return 2

    monkeypatch.setattr("torrscan.tui.app.TorrscanApp", FakeApp)

    assert run_tui() == 2
    assert captured == {
        "start_dir": None,
        "mode": "strict-offline",
        "max_bytes": DEFAULT_MAX_SIZE,
    }


def test_selecting_torrent_opens_result_screen_with_blocks(tmp_path: Path) -> None:
    _write(tmp_path, "risky.torrent", _risky_torrent())
    app = TorrscanApp(tmp_path)

    async def scenario() -> None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen, SelectorScreen)
            await pilot.press("enter")
            await pilot.pause()

            assert isinstance(app.screen, ResultScreen)
            assert _panel_title(app.screen, "#result-info") == "INFORMAÇÕES"
            assert (
                _panel_title(app.screen, "#result-security")
                == "AVALIAÇÃO DE SEGURANÇA"
            )
            assert _panel_title(app.screen, "#result-findings") == "ACHADOS"
            assert _panel_title(app.screen, "#result-summary") == "RESUMO"
            findings_panel = app.screen.query_one(
                "#result-findings", Static
            ).content
            table_cells = [
                str(cell)
                for column in findings_panel.renderable.columns
                for cell in column.cells
            ]
            assert any("EXECUTABLE_FILE" in cell for cell in table_cells)

    asyncio.run(scenario())


def test_result_screen_back_navigation_with_b_and_escape(tmp_path: Path) -> None:
    _write(tmp_path, "safe.torrent", _safe_torrent())
    app = TorrscanApp(tmp_path)

    async def scenario() -> None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, ResultScreen)

            await pilot.press("b")
            await pilot.pause()
            assert isinstance(app.screen, SelectorScreen)

            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, ResultScreen)

            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, SelectorScreen)

    asyncio.run(scenario())


def test_result_screen_rescan_updates_exit_code(tmp_path: Path) -> None:
    path = _write(tmp_path, "scan.torrent", _safe_torrent())
    app = TorrscanApp(tmp_path)

    async def scenario() -> int | None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, ResultScreen)
            assert app.screen.report.exit_code == 0

            path.write_bytes(_risky_torrent())
            await pilot.press("r")
            await pilot.pause()
            assert isinstance(app.screen, ResultScreen)
            assert app.screen.report.exit_code == 2

            await pilot.press("q")
            await pilot.pause()
        return app.return_value

    assert asyncio.run(scenario()) == 2


def test_result_screen_quit_preserves_exit_code_for_error(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "broken.torrent", b"not bencode")
    app = TorrscanApp(tmp_path)

    async def scenario() -> int | None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, ResultScreen)
            assert app.screen.report.exit_code == 3
            assert _panel_title(app.screen, "#result-info") == "ERRO"

            await pilot.press("q")
            await pilot.pause()
        return app.return_value

    assert asyncio.run(scenario()) == 3


def test_result_palette_uses_green_panels_and_red_attention(
    tmp_path: Path,
) -> None:
    path = _write(tmp_path, "iso.torrent", _attention_torrent())
    report = scan_torrent(path)
    assert report.risk_level == "ATENÇÃO"

    security = _build_security_renderable(report)
    assert security.border_style == "#168A32"
    assert security.title.style == "bold #39FF14"

    security_content = security.renderable
    assert "██░░░░░░░░" in security_content.plain
    assert "##--------" not in security_content.plain
    assert any("#FF3030" in str(span.style) for span in security_content.spans)
    assert not any("#FFB000" in str(span.style) for span in security_content.spans)

    badge = _risk_badge("ATENÇÃO")
    assert "#FF3030" in badge.style
    assert " on " not in badge.style

    findings = _build_findings_renderable(report)
    assert findings.border_style == "#168A32"
    assert findings.title.style == "bold #39FF14"
