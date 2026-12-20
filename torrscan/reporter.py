"""Renderização de relatórios do torrscan (rich e JSON)."""

from __future__ import annotations

import json
import sys
from typing import TextIO

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from torrscan import __version__
from torrscan.models import Finding, IntelReport, ScanReport, TorrentMeta

RISK_BADGE_STYLES: dict[str, str] = {
    "SEGURO": "bold black on green",
    "ATENÇÃO": "bold black on yellow",
    "ALTO_RISCO": "bold white on red",
}

RISK_TEXT_STYLES: dict[str, str] = {
    "SEGURO": "bold green",
    "ATENÇÃO": "bold yellow",
    "ALTO_RISCO": "bold red",
}

PATH_MAX_WIDTH = 24


def format_size(num_bytes: int) -> str:
    """Formata um tamanho em bytes de forma legível."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    value = float(num_bytes)
    for unit in ("KiB", "MiB", "GiB", "TiB", "PiB"):
        value /= 1024.0
        if value < 1024.0 or unit == "PiB":
            return f"{value:.1f} {unit}"
    return f"{num_bytes} B"


def truncate_path(path: str, max_length: int = PATH_MAX_WIDTH) -> str:
    """Encurta caminhos longos preservando o início e o final."""
    if len(path) <= max_length:
        return path
    if max_length <= 3:
        return path[:max_length]
    keep = max_length - 3
    head = max(1, keep // 3)
    tail = keep - head
    suffix = path[-tail:] if tail > 0 else ""
    return f"{path[:head]}...{suffix}"


def risk_badge(risk_level: str) -> Text:
    """Cria o badge colorido do nível de risco."""
    style = RISK_BADGE_STYLES.get(risk_level, "bold")
    return Text(f" {risk_level} ", style=style)


def render_report(report: ScanReport, *, console: Console | None = None) -> None:
    """Renderiza o relatório em texto com layout compacto para 80-100 colunas."""
    output = console if console is not None else Console()

    if report.meta is None or report.error is not None:
        _render_error(report, output)
        return

    _render_header(report.meta, output)
    _render_risk_line(report, output)
    if report.intel is not None:
        _render_intel(report.intel, output)
    _render_findings(report.findings, output)


def report_to_dict(report: ScanReport) -> dict[str, object]:
    """Converte o relatório para uma estrutura JSON determinística."""
    is_error = report.error is not None
    payload: dict[str, object] = {
        "tool": "torrscan",
        "version": __version__,
        "ok": not is_error,
        "torrent_path": report.torrent_path,
        "exit_code": int(report.exit_code),
        "risk_level": None if is_error else report.risk_level,
        "score": report.score,
        "error": report.error,
        "torrent": (
            None
            if is_error or report.meta is None
            else _meta_to_dict(report.meta)
        ),
        "findings": (
            [] if is_error else [_finding_to_dict(finding) for finding in report.findings]
        ),
    }
    if not is_error and report.intel is not None:
        payload["intel"] = _intel_to_dict(report.intel)
    return payload


def report_to_json(report: ScanReport) -> str:
    """Serializa o relatório em JSON ordenado e estável."""
    return json.dumps(
        report_to_dict(report),
        ensure_ascii=True,
        indent=2,
        sort_keys=True,
    )


def write_json(report: ScanReport, *, stream: TextIO | None = None) -> None:
    """Escreve o relatório JSON em um stream."""
    target = stream if stream is not None else sys.stdout
    target.write(report_to_json(report) + "\n")


def _meta_to_dict(meta: TorrentMeta) -> dict[str, object]:
    return {
        "name": meta.name,
        "info_hash": meta.info_hash,
        "info_hash_v2": meta.info_hash_v2,
        "total_size": meta.total_size,
        "piece_length": meta.piece_length,
        "pieces": meta.pieces,
        "file_count": meta.file_count,
        "multi_file": meta.is_multi_file,
        "meta_version": meta.meta_version,
        "is_hybrid": meta.is_hybrid,
        "private": meta.private,
        "comment": meta.comment,
        "created_by": meta.created_by,
        "creation_date": meta.creation_date,
        "announce_urls": list(meta.announce_urls),
        "path_issues": [
            {"path": issue.path, "reason": issue.reason} for issue in meta.path_issues
        ],
        "warnings": list(meta.warnings),
    }


def _finding_to_dict(finding: Finding) -> dict[str, object]:
    return {
        "rule_id": finding.rule_id,
        "risk_level": finding.risk_level,
        "score": finding.score,
        "path": finding.path,
        "reason": finding.reason,
        "details": finding.details,
    }


def _intel_to_dict(intel: IntelReport) -> dict[str, object]:
    return {
        "vt_enabled": intel.vt_enabled,
        "vt_status": intel.vt_status,
        "lookups": [
            {
                "hash": lookup.query_hash,
                "hash_kind": lookup.hash_kind,
                "status": lookup.status,
                "malicious": lookup.malicious,
                "suspicious": lookup.suspicious,
                "undetected": lookup.undetected,
                "harmless": lookup.harmless,
                "timeout": lookup.timeout,
                "detection_ratio": lookup.detection_ratio,
                "message": lookup.message,
            }
            for lookup in intel.lookups
        ],
        "warnings": list(intel.warnings),
    }


def _render_header(meta: TorrentMeta, console: Console) -> None:
    grid = Table.grid(padding=(0, 1))
    grid.add_column(style="bold cyan", no_wrap=True)
    grid.add_column(overflow="fold")

    grid.add_row("Nome", Text(meta.name, overflow="ellipsis", no_wrap=True))
    grid.add_row("Info hash", Text(meta.info_hash, overflow="ellipsis", no_wrap=True))
    grid.add_row(
        "Tamanho",
        f"{format_size(meta.total_size)} ({meta.total_size:,} bytes)",
    )

    structure = (
        f"{meta.file_count} arquivo(s)" if meta.is_multi_file else "arquivo único"
    )
    if meta.is_hybrid:
        structure += " · híbrido"
    grid.add_row("Estrutura", f"{structure} · meta v{meta.meta_version}")

    panel = Panel(
        grid,
        box=box.ROUNDED,
        title="[bold]torrscan[/bold]",
        title_align="left",
        subtitle=f"v{__version__}",
        subtitle_align="right",
        padding=(0, 1),
        expand=True,
    )
    console.print(panel)


def _render_risk_line(report: ScanReport, console: Console) -> None:
    console.print(
        Text.assemble(
            risk_badge(report.risk_level),
            "  ",
            Text(f"score {report.score}/100", style="bold"),
            "  ",
            Text(f"exit {report.exit_code}", style="dim"),
        )
    )


def _render_intel(intel: IntelReport, console: Console) -> None:
    console.print(
        Text.assemble(
            Text("VirusTotal: ", style="bold cyan"),
            Text(intel.vt_status),
        )
    )
    for lookup in intel.lookups:
        short_hash = f"{lookup.hash_kind} {lookup.query_hash[:12]}..."
        if lookup.status == "found":
            detail = (
                f"{short_hash} {lookup.status} "
                f"maliciosos={lookup.malicious} suspeitos={lookup.suspicious} "
                f"ratio={lookup.detection_ratio}"
            )
        else:
            detail = f"{short_hash} {lookup.status}"
        console.print(Text(f"  {detail}"))
    for warning in intel.warnings:
        console.print(Text(f"  aviso: {warning}", style="yellow"))


def _render_findings(findings: tuple[Finding, ...], console: Console) -> None:
    if not findings:
        console.print(Text("Nenhum achado suspeito.", style="green"))
        return

    table = Table(
        box=box.SIMPLE,
        show_edge=False,
        pad_edge=False,
        expand=True,
        padding=(0, 1),
        header_style="bold",
    )
    table.add_column("Risco", no_wrap=True, width=14)
    table.add_column("Regra", no_wrap=True, overflow="ellipsis", max_width=21)
    table.add_column(
        "Caminho",
        no_wrap=True,
        overflow="ellipsis",
        max_width=PATH_MAX_WIDTH,
    )
    table.add_column("Motivo", overflow="fold")

    for finding in findings:
        risk_style = RISK_TEXT_STYLES.get(finding.risk_level, "bold")
        risk_cell = Text(
            f"{finding.risk_level} {finding.score}",
            style=risk_style,
            no_wrap=True,
        )
        raw_path = finding.file_path if finding.file_path else "-"
        table.add_row(
            risk_cell,
            Text(finding.rule_id, no_wrap=True, overflow="ellipsis"),
            Text(truncate_path(raw_path), no_wrap=True, overflow="ellipsis"),
            Text(finding.reason, overflow="fold"),
        )

    console.print(table)


def _render_error(report: ScanReport, console: Console) -> None:
    grid = Table.grid(padding=(0, 1))
    grid.add_column(style="bold cyan", no_wrap=True)
    grid.add_column(overflow="fold")
    grid.add_row(
        "Arquivo",
        Text(report.torrent_path or "-", overflow="ellipsis", no_wrap=True),
    )
    grid.add_row(
        "Erro",
        Text(report.error or "metadados indisponíveis", style="bold red"),
    )

    panel = Panel(
        grid,
        box=box.ROUNDED,
        title="[bold red]torrscan — erro[/bold red]",
        title_align="left",
        border_style="red",
        padding=(0, 1),
        expand=True,
    )
    console.print(panel)
    console.print(
        Text.assemble(
            Text(" ERRO ", style="bold white on red"),
            "  ",
            Text(f"exit {report.exit_code}", style="dim"),
        )
    )
