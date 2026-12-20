"""Interface de linha de comando do torrscan."""

from __future__ import annotations

import argparse
import sys
from typing import NoReturn

from torrscan import DEFAULT_MAX_SIZE, __version__
from torrscan.intel import query_virustotal
from torrscan.models import ERROR_EXIT_CODE, ScanReport
from torrscan.parser import TorrentParseError, parse_torrent_file
from torrscan.reporter import render_report, write_json
from torrscan.rules import report_from_findings, scan_meta


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(int(ERROR_EXIT_CODE), f"{self.prog}: erro: {message}\n")


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("deve ser um número inteiro") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("deve ser maior que zero")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="torrscan",
        description=(
            "Análise estática e strict-offline por padrão de arquivos .torrent "
            "(consulta VirusTotal apenas com --vt)."
        ),
    )
    parser.add_argument("path", help="caminho do arquivo .torrent")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="emite o relatório em JSON determinístico",
    )
    parser.add_argument(
        "--max-bytes",
        type=_positive_int,
        default=DEFAULT_MAX_SIZE,
        metavar="N",
        help=f"tamanho máximo do .torrent em bytes (padrão: {DEFAULT_MAX_SIZE})",
    )
    network_group = parser.add_mutually_exclusive_group()
    network_group.add_argument(
        "--vt",
        action="store_true",
        help=(
            "consulta opcional de reputação no VirusTotal usando apenas os hashes "
            "(requer VT_API_KEY; implica acesso à rede)"
        ),
    )
    network_group.add_argument(
        "--strict-offline",
        action="store_true",
        dest="strict_offline",
        help="mantido por compatibilidade; strict-offline já é o padrão",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _system_exit_code(exc: SystemExit) -> int:
    if exc.code is None:
        return 0
    if isinstance(exc.code, int):
        return exc.code
    return int(ERROR_EXIT_CODE)


def _execution_mode(args: argparse.Namespace) -> str:
    if args.vt:
        return "vt"
    return "strict-offline"


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return _system_exit_code(exc)

    mode = _execution_mode(args)

    try:
        meta = parse_torrent_file(args.path, max_size=args.max_bytes)
        report = scan_meta(meta, torrent_path=args.path)
        if args.vt:
            vt_findings, intel_report = query_virustotal(meta)
            report = report_from_findings(
                [*report.findings, *vt_findings],
                meta,
                torrent_path=args.path,
                intel=intel_report,
            )
    except (TorrentParseError, OSError, ValueError) as exc:
        report = ScanReport(
            torrent_path=args.path,
            meta=None,
            error=str(exc),
            exit_code=ERROR_EXIT_CODE,
        )
    except Exception as exc:
        report = ScanReport(
            torrent_path=args.path,
            meta=None,
            error=f"erro inesperado: {exc}",
            exit_code=ERROR_EXIT_CODE,
        )

    if args.json_output:
        write_json(report)
    else:
        render_report(report, mode=mode)

    return int(report.exit_code)


if __name__ == "__main__":
    raise SystemExit(main())
