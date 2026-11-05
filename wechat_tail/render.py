"""Render rows as coloured, one-per-line terminal output."""

from __future__ import annotations

import hashlib
import unicodedata
from datetime import datetime

from .parse import Row

RESET = "\033[0m"

# SGR parameters, not full escape sequences: ``_paint`` wraps them itself.
DIM = 2
BOLD = 1
YELLOW = 33

# 256-colour-safe foreground codes; picked to stay readable on dark terminals.
PALETTE = (36, 33, 35, 32, 34, 31, 96, 95)

GROUP_WIDTH = 14
SENDER_WIDTH = 9

_SYSTEM_LABEL = "·系统·"
_MEDIA_HINT = "·媒体·"


class Renderer:
    def __init__(self, color: bool = True, show_unread: bool = True) -> None:
        self.color = color
        self.show_unread = show_unread

    # -- helpers ---------------------------------------------------------

    def _paint(self, text: str, code: int | str) -> str:
        if not self.color:
            return text
        return f"\033[{code}m{text}{RESET}"

    def _group_color(self, name: str) -> int:
        digest = hashlib.md5(name.encode("utf-8")).digest()
        return PALETTE[digest[0] % len(PALETTE)]

    @staticmethod
    def _width(text: str) -> int:
        return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)

    def _truncate(self, text: str, limit: int) -> str:
        if self._width(text) <= limit:
            return text
        out = ""
        used = 0
        for ch in text:
            step = 2 if unicodedata.east_asian_width(ch) in "WF" else 1
            if used + step > limit - 1:
                break
            out += ch
            used += step
        return out + "…"

    def _pad(self, text: str, width: int, truncate: bool = True) -> str:
        if truncate:
            text = self._truncate(text, width)
        return text + " " * max(0, width - self._width(text))

    # -- public ----------------------------------------------------------

    def line(self, row: Row, now: datetime | None = None) -> str:
        stamp = (now or datetime.now()).strftime("%H:%M:%S")
        group = self._paint(
            self._pad(row.group, GROUP_WIDTH, truncate=False), self._group_color(row.group)
        )

        if row.is_system:
            who = self._paint(self._pad(_SYSTEM_LABEL, SENDER_WIDTH), DIM)
            body = self._paint(row.text, DIM)
        else:
            who = self._paint(self._pad(row.sender or "", SENDER_WIDTH), DIM)
            body = self._paint(row.text, YELLOW) if row.is_media else row.text

        suffix = ""
        if self.show_unread and row.unread > 1:
            suffix = self._paint(f"  ({row.unread}条)", DIM)

        return f"{self._paint(stamp, DIM)}  {group}  {who}  {body}{suffix}".rstrip()

    def detail_block(self, chat: str, texts: list[str]) -> list[str]:
        """The block printed when the user opens a chat themselves."""
        header = self._paint(f"╭─ 打开：{chat} ", DIM)
        lines = [header]
        for text in texts:
            lines.append(f"  {self._paint(text, DIM)}")
        lines.append(self._paint("╰" + "─" * 20, DIM))
        return lines
