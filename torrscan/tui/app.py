"""TUI do torrscan para selecionar um arquivo ``.torrent``."""

from __future__ import annotations

from pathlib import Path

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Input, Label, ListItem, ListView, Static

SLANT_BANNER = r"""  ______    ____      ____      ____      _____     ______      ___    _   __
 /_  __/   / __ \    / __ \    / __ \    / ___/    / ____/     /   |  | \ | /
  / /     / /  \ \  / /_/ /   / /_/ /    \___ \   / /         / /| |  |  \|/
 / /      \ \__/ /  / _, _/   / _, _/     ___) |  / /___     / ___ |  | |\  |
/_/        \____/   /_/ |_|   /_/ |_|    |____/   \____/    /_/  |_|  |_| \_|"""

COMPACT_BANNER = (
    "[#39FF14]TORRSCAN[/]\n"
    "[#758075]TORRENT SECURITY ANALYZER[/]\n"
    "[#39FF14][ OFFLINE READY - STRICT-OFFLINE ][/]"
)

BANNER_MIN_WIDTH = 100


def _resolve_start_dir(start_dir: Path | None) -> Path:
    if start_dir is not None:
        return start_dir.expanduser()
    downloads = Path.home() / "Downloads"
    if downloads.is_dir():
        return downloads
    return Path.cwd()


class TorrentListItem(ListItem):
    """Item da lista que carrega o caminho do ``.torrent`` associado."""

    def __init__(self, path: Path, size_kb: float) -> None:
        super().__init__(
            Horizontal(
                Label(path.name, classes="item-name", markup=False),
                Label(f"{size_kb:.1f} KB", classes="item-size", markup=False),
                classes="item-row",
            )
        )
        self.path = path
        self.size_kb = size_kb


class TorrentListView(ListView):
    """ListView com ``Enter`` visível no rodapé."""

    BINDINGS = [Binding("enter", "select_cursor", "Selecionar", key_display="Enter")]


class SearchInput(Input):
    """Input com ``Enter`` visível no rodapé."""

    BINDINGS = [Binding("enter", "submit", "Selecionar", key_display="Enter")]


class SelectorScreen(Screen[Path | None]):
    """Tela inicial: escolhe um ``.torrent`` e devolve o caminho."""

    BINDINGS = [
        Binding("r", "refresh", "Atualizar"),
        Binding("d", "downloads", "Downloads"),
        Binding("c", "current", "Pasta atual"),
        Binding("slash", "focus_search", "Pesquisar", key_display="/"),
        Binding("enter", "select", "Selecionar", key_display="Enter"),
        Binding("escape", "blur_search", "Voltar", show=False),
        Binding("q", "quit", "Sair"),
    ]

    def __init__(self, start_dir: Path) -> None:
        super().__init__()
        self._directory = start_dir
        self._entries: list[tuple[Path, float, float]] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="main"):
            yield Static(SLANT_BANNER, id="banner")
            with Horizontal(id="header-bar"):
                yield Static(
                    self._directory_title(),
                    id="directory",
                    markup=False,
                )
                yield Static("0 .torrent", id="count", markup=False)
            with Horizontal(id="search-bar"):
                yield Static(">", id="search-prompt", markup=False)
                yield SearchInput(placeholder="find file torrent", id="search")
            yield TorrentListView(id="file-list")
            with Horizontal(id="cards"):
                with Vertical(id="selected-card", classes="card"):
                    yield Static("SELECTED FILE", classes="card-title", markup=False)
                    yield Static(
                        "No file selected",
                        id="selected-value",
                        classes="card-body empty",
                        markup=False,
                    )
                with Vertical(id="engine-card", classes="card"):
                    yield Static("SCAN ENGINE", classes="card-title", markup=False)
                    yield Static(
                        "TORRSCAN CORE\nSTRICT-OFFLINE",
                        id="engine-value",
                        classes="card-body",
                        markup=False,
                    )
        yield Footer(show_command_palette=False)

    async def on_mount(self) -> None:
        self._update_banner()
        await self._populate()
        self.query_one("#file-list", ListView).focus()

    def on_resize(self, event: events.Resize) -> None:
        if self.is_mounted:
            self._update_banner()

    async def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search":
            await self._populate(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search":
            self._select_current()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if isinstance(event.item, TorrentListItem):
            self.dismiss(event.item.path)

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        self._update_selected_card(event.item)

    async def action_refresh(self) -> None:
        await self._populate()

    async def action_downloads(self) -> None:
        await self._change_directory(Path.home() / "Downloads")

    async def action_current(self) -> None:
        await self._change_directory(Path.cwd())

    def action_focus_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_blur_search(self) -> None:
        self.query_one("#file-list", ListView).focus()

    def action_select(self) -> None:
        self._select_current()

    def action_quit(self) -> None:
        self.dismiss(None)

    def _directory_title(self) -> str:
        name = self._directory.name or str(self._directory)
        return f"FILE EXPLORER - {name.upper()}"

    def _update_banner(self) -> None:
        banner = self.query_one("#banner", Static)
        if self.app.size.width >= BANNER_MIN_WIDTH:
            banner.update(SLANT_BANNER)
        else:
            banner.update(COMPACT_BANNER)

    def _scan_directory(self) -> list[tuple[Path, float, float]]:
        entries: list[tuple[Path, float, float]] = []
        try:
            candidates = list(self._directory.iterdir())
        except OSError:
            return entries
        for candidate in candidates:
            try:
                if not candidate.is_file() or candidate.suffix.lower() != ".torrent":
                    continue
                stat = candidate.stat()
            except OSError:
                continue
            entries.append((candidate, stat.st_size / 1024, stat.st_mtime))
        entries.sort(key=lambda item: item[2], reverse=True)
        return entries

    async def _populate(self, query: str | None = None) -> None:
        if query is None:
            query = self.query_one("#search", Input).value
        needle = query.strip().lower()
        self._entries = self._scan_directory()

        list_view = self.query_one("#file-list", ListView)
        await list_view.clear()
        shown = 0
        for path, size_kb, _mtime in self._entries:
            if needle and needle not in path.name.lower():
                continue
            await list_view.append(TorrentListItem(path, size_kb))
            shown += 1
        list_view.index = 0 if shown else None
        self._update_header(shown)
        self._update_selected_card(list_view.highlighted_child)

    def _update_header(self, shown: int) -> None:
        directory_label = self.query_one("#directory", Static)
        count_label = self.query_one("#count", Static)
        total = len(self._entries)
        directory_label.update(self._directory_title())
        if shown == total:
            count_label.update(f"{shown} .torrent")
        else:
            count_label.update(f"{shown}/{total} .torrent")

    def _update_selected_card(self, item: ListItem | None) -> None:
        selected_label = self.query_one("#selected-value", Static)
        if isinstance(item, TorrentListItem):
            selected_label.remove_class("empty")
            selected_label.update(f"{item.path.name}\n{item.size_kb:.1f} KB")
        else:
            selected_label.add_class("empty")
            selected_label.update("No file selected")

    def _select_current(self) -> None:
        list_view = self.query_one("#file-list", ListView)
        children = list_view.children
        if not children:
            return
        index = list_view.index if list_view.index is not None else 0
        if 0 <= index < len(children):
            item = children[index]
            if isinstance(item, TorrentListItem):
                self.dismiss(item.path)

    async def _change_directory(self, directory: Path) -> None:
        if not directory.is_dir():
            return
        self._directory = directory
        self.query_one("#search", Input).value = ""
        await self._populate("")
        self.query_one("#file-list", ListView).focus()


class TorrscanApp(App[Path | None]):
    """Aplicação Textual que abre direto na tela de seleção."""

    CSS_PATH = "styles/main.tcss"
    TITLE = "torrscan"

    def __init__(self, start_dir: Path | None = None) -> None:
        super().__init__()
        self._start_dir = _resolve_start_dir(start_dir)

    def on_mount(self) -> None:
        self.push_screen(SelectorScreen(self._start_dir), callback=self._on_result)

    def _on_result(self, result: Path | None) -> None:
        self.exit(result)


def run_tui(start_dir: Path | None = None) -> Path | None:
    """Executa a TUI e retorna o ``.torrent`` escolhido (ou ``None``)."""

    return TorrscanApp(start_dir).run()
