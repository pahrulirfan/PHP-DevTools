"""Activity panel: every running, waiting, and recently finished task, so none of them gets lost."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from ..core.progress import Progress
from . import theme
from .icons import icon
from .tasks import DONE, FAILED, QUEUED, RUNNING, TaskInfo, Tasks
from .widgets import button, clear_layout, icon_button, label

AUTO_DISMISS_MS = 10_000   # finished tasks leave the list by themselves; failed ones stay until dismissed


def describe(p: Progress) -> str:
    """One line about a running task: its step, how far the download is, and about how long it still takes."""
    parts = [f"Step {p.step} of {p.steps}: {p.title}" if p.steps else p.title, p.detail]
    mb = 1024 * 1024
    if p.size:
        parts += [f"{100 * p.done // p.size}%", f"{p.done / mb:.0f} of {p.size / mb:.0f} MB"]
    elif p.done:
        parts.append(f"{p.done / mb:.0f} MB downloaded")
    if p.seconds_left is not None and p.done < p.size:
        parts.append("less than a minute left" if p.seconds_left < 60
                     else f"about {round(p.seconds_left / 60)} min left")
    return "  ·  ".join(x for x in parts if x)


class ActivityPanel(QWidget):
    def __init__(self, tasks: Tasks, show_details):
        super().__init__()
        self.setObjectName("activity")
        self.setAttribute(Qt.WA_StyledBackground, True)   # a plain QWidget ignores QSS backgrounds otherwise
        self.tasks, self.show_details = tasks, show_details
        self._scheduled: set[int] = set()
        self._live: dict[int, tuple[QLabel, QProgressBar]] = {}   # running rows: their detail line and bar
        self.rows = QVBoxLayout(self)
        self.rows.setContentsMargins(12, 8, 12, 8)
        self.rows.setSpacing(6)
        tasks.changed.connect(self.rebuild)
        tasks.updated.connect(self.show_progress)
        theme.bus.changed.connect(self._theme_changed)   # a bound method is disconnected when the panel is deleted
        self.setVisible(False)

    def _theme_changed(self, _t) -> None:
        self.rebuild()

    def rebuild(self) -> None:
        clear_layout(self.rows)
        self._live.clear()
        infos = list(self.tasks.infos.values())
        self.setVisible(bool(infos))
        for info in infos:
            self.rows.addLayout(self._row(info))
            if info.state == DONE and info.id not in self._scheduled:
                self._scheduled.add(info.id)
                QTimer.singleShot(AUTO_DISMISS_MS, self, lambda i=info.id: self._auto_dismiss(i))   # not after deletion

    def _auto_dismiss(self, jid: int) -> None:
        self._scheduled.discard(jid)
        info = self.tasks.infos.get(jid)
        if info and info.state == DONE:
            self.tasks.dismiss(jid)

    def show_progress(self, jid: int) -> None:
        """Update a row in place: rebuilding the list several times a second would flicker."""
        info = self.tasks.infos.get(jid)
        if info is None or info.progress is None or jid not in self._live:
            return
        detail, bar = self._live[jid]
        p = info.progress
        detail.setText(describe(p))
        detail.setVisible(bool(detail.text()))
        bar.setRange(0, 100 if p.size else 0)   # 0..0: busy, nothing to measure
        if p.size:
            bar.setValue(100 * p.done // p.size)

    def _row(self, info: TaskInfo) -> QHBoxLayout | QVBoxLayout:
        t = theme.tokens()
        row = QHBoxLayout()
        row.setSpacing(10)
        row.setAlignment(Qt.AlignVCenter)
        mark = QLabel()
        mark.setFixedWidth(18)
        text = label(info.label.rstrip("…").rstrip("."))
        status = label("", "muted")
        if info.state == RUNNING:
            bar = QProgressBar()
            bar.setRange(0, 0)
            bar.setTextVisible(False)
            bar.setFixedWidth(160)
            row.addWidget(mark)    # empty slot keeps the text aligned with the other rows
            row.addWidget(text)
            row.addStretch(1)
            row.addWidget(status)
            status.setText("Running")
            row.addWidget(bar, 0, Qt.AlignVCenter)
            detail = label("", "muted", wrap=True)
            detail.setContentsMargins(28, 0, 0, 0)
            detail.setVisible(False)
            both = QVBoxLayout()
            both.setSpacing(2)
            both.addLayout(row)
            both.addWidget(detail)
            self._live[info.id] = (detail, bar)
            self.show_progress(info.id)
            return both
        if info.state == QUEUED:
            mark.setPixmap(icon("refresh", t["text-muted"], 14).pixmap(14, 14))
            status.setText("Waiting for another installation to finish")
        elif info.state == DONE:
            mark.setPixmap(icon("check", t["success-text"], 16).pixmap(16, 16))
            status.setText("Done")
        else:
            mark.setPixmap(icon("alert", t["danger-text"], 16).pixmap(16, 16))
            status.setText("Failed")
        row.insertWidget(0, mark)
        row.addWidget(text)
        row.addStretch(1)
        row.addWidget(status)
        if info.state == FAILED and info.message:
            row.addWidget(button("Details", "link", on_click=lambda m=info.message, n=info.label: self.show_details(
                f"{n.rstrip('…')} failed:\n\n{m}")))
        if info.state in (DONE, FAILED):
            b = icon_button("x", "Dismiss", lambda i=info.id: self.tasks.dismiss(i))
            b.setFixedSize(26, 26)
            row.addWidget(b)
        return row
