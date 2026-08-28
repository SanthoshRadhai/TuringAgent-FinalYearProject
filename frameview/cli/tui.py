"""Interactive Textual TUI for FrameView."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Footer, Header, Input, ListItem, ListView, Markdown, Static

from frameview.query import FrameQuery


class FrameViewApp(App[None]):
    """Three-pane browser: frameworks | results | detail."""

    CSS = """
    Screen {
        layout: vertical;
    }
    #body {
        height: 1fr;
    }
    #frameworks {
        width: 18;
        border: solid $accent;
    }
    #results {
        width: 2fr;
        border: solid $primary;
    }
    #detail {
        width: 3fr;
        border: solid $secondary;
        padding: 0 1;
    }
    #detail-scroll {
        height: 1fr;
        scrollbar-gutter: stable;
    }
    #detail-md {
        height: auto;
        padding-bottom: 1;
    }
    #search {
        dock: bottom;
        height: 3;
    }
    .title {
        text-style: bold;
        padding: 0 1;
        background: $surface;
    }
    ListItem {
        padding: 0 1;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("slash", "focus_search", "Search"),
        Binding("r", "refresh", "Refresh"),
        Binding("d", "focus_detail", "Detail"),
        Binding("enter", "open_selected", "Open", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.query = FrameQuery()
        self._current_framework: str | None = None
        self._result_ids: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="body"):
            with Vertical(id="frameworks"):
                yield Static("Frameworks", classes="title")
                yield ListView(id="fw-list")
            with Vertical(id="results"):
                yield Static("Results", classes="title", id="results-title")
                yield ListView(id="result-list")
            with Vertical(id="detail"):
                yield Static("Detail", classes="title")
                with VerticalScroll(id="detail-scroll"):
                    yield Markdown("_Select a document_", id="detail-md")
        yield Input(placeholder="Search… (/ to focus)", id="search")
        yield Footer()

    def on_mount(self) -> None:
        self.title = "FrameView"
        self.sub_title = "Pentesting framework viewer"
        self._load_frameworks()
        self._load_results()

    def _load_frameworks(self) -> None:
        fw_list = self.query_one("#fw-list", ListView)
        fw_list.clear()
        fw_list.append(ListItem(Static("★ all"), name="__all__"))
        for name, count in self.query.frameworks():
            fw_list.append(ListItem(Static(f"{name} ({count})"), name=name))

    def _load_results(self, docs=None) -> None:
        if docs is None:
            docs = self.query.list(framework=self._current_framework, limit=200)
        result_list = self.query_one("#result-list", ListView)
        result_list.clear()
        self._result_ids = []
        for d in docs:
            self._result_ids.append(d.id)
            label = f"{d.id}  {d.title[:60]}"
            result_list.append(ListItem(Static(label), name=d.id))
        title = self.query_one("#results-title", Static)
        scope = self._current_framework or "all"
        title.update(f"Results ({scope}) — {len(docs)}")

    def _show_detail(self, doc_id: str) -> None:
        doc = self.query.show(doc_id)
        md = self.query_one("#detail-md", Markdown)
        if not doc:
            md.update(f"_Not found: `{doc_id}`_")
            return
        _, rels = self.query.related(doc.id, limit=30)
        rel_lines = []
        for link, target in rels:
            tid = target.id if target else link.target_id
            title = target.title if target else ""
            rel_lines.append(f"- **{link.rel}** `{tid}` {title}")
        rel_block = "\n".join(rel_lines) if rel_lines else "_No related links_"
        content = "\n".join(
            [
                f"# {doc.title}",
                "",
                f"`{doc.id}` · **{doc.framework}** · {doc.kind}",
                "",
                f"Tags: {', '.join(doc.tags) if doc.tags else '—'}",
                "",
                doc.body or doc.summary or "_empty_",
                "",
                "## Related",
                "",
                rel_block,
            ]
        )
        md.update(content)
        scroll = self.query_one("#detail-scroll", VerticalScroll)
        scroll.scroll_home(animate=False)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        name = item.name if item else None
        if event.list_view.id == "fw-list":
            self._current_framework = None if name in (None, "__all__") else str(name)
            self._load_results()
        elif event.list_view.id == "result-list" and name:
            self._show_detail(str(name))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        q = event.value.strip()
        if not q:
            self._load_results()
            return
        fws = [self._current_framework] if self._current_framework else None
        docs = self.query.search(q, frameworks=fws, limit=200)
        self._load_results(docs)

    def action_focus_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_focus_detail(self) -> None:
        self.query_one("#detail-scroll", VerticalScroll).focus()

    def action_refresh(self) -> None:
        self._load_frameworks()
        self._load_results()

    def action_open_selected(self) -> None:
        result_list = self.query_one("#result-list", ListView)
        if result_list.index is not None and 0 <= result_list.index < len(self._result_ids):
            self._show_detail(self._result_ids[result_list.index])


def run_tui() -> None:
    FrameViewApp().run()
