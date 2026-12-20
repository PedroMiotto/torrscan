"""torrscan — analisador de segurança para arquivos .torrent."""

from __future__ import annotations

from torrscan.models import Finding, PathIssue, ScanReport, TorrentFileEntry, TorrentMeta
from torrscan.parser import (
    DEFAULT_MAX_SIZE,
    TorrentParseError,
    parse_torrent_bytes,
    parse_torrent_file,
)
from torrscan.rules import scan_meta

__all__ = [
    "DEFAULT_MAX_SIZE",
    "Finding",
    "PathIssue",
    "ScanReport",
    "TorrentFileEntry",
    "TorrentMeta",
    "TorrentParseError",
    "parse_torrent_bytes",
    "parse_torrent_file",
    "scan_meta",
]

__version__ = "0.1.0"
