"""Everything that depends on WeChat's accessibility structure lives here.

If WeChat is updated and the tool stops finding things, this is the only file
that should need changing. Run ``wechat-tail --dump-ax`` to see what the tree
looks like on the new version.

Structure as of WeChat for Mac 4.1.13:

    AXWindow
      AXList "会话"              <- sidebar, one AXStaticText child per chat
      AXGroup
        AXStaticText value="群名(42)"   <- header of the open chat
        AXSplitGroup
          AXTextArea title="群名"
          AXList "消息"                <- one AXStaticText child per visible bubble

Both "lists" are text views: they advertise AXNumberOfCharacters and
AXVisibleCharacterRange, but their AXValue is empty, so the content has to be
read child by child.
"""

from __future__ import annotations

import re

from AppKit import NSRunningApplication

from . import ax
from .parse import is_time_label

BUNDLE_ID = "com.tencent.xinWeChat"

SIDEBAR_LIST_TITLE = "会话"
MESSAGE_LIST_TITLE = "消息"

# How far up from the message list the chat header sits (verified on 4.1.13).
_HEADER_HOPS = 3

_MEMBER_COUNT = re.compile(r"^(.*?)\s*\(\d+\)$")


class WeChatNotRunning(RuntimeError):
    """WeChat is not running at all."""


def pid() -> int | None:
    apps = NSRunningApplication.runningApplicationsWithBundleIdentifier_(BUNDLE_ID)
    return apps[0].processIdentifier() if apps else None


def _app_element():
    app_pid = pid()
    if app_pid is None:
        raise WeChatNotRunning("WeChat is not running")
    return ax.app(app_pid)


def _find_list(title: str):
    found = ax.find(_app_element(), role="AXList", title=title, max_depth=40)
    return found[0] if found else None


def window_open() -> bool:
    """The AX tree is empty when the main window is closed (minimising is fine)."""
    return _find_list(SIDEBAR_LIST_TITLE) is not None


def sidebar_rows() -> list[str]:
    """Raw multi-line strings, one per visible conversation, newest first."""
    sidebar = _find_list(SIDEBAR_LIST_TITLE)
    if sidebar is None:
        return []
    rows = []
    for child in ax.children(sidebar):
        text = ax.title_of(child)
        if text:
            rows.append(text)
    return rows


def current_chat() -> str | None:
    """Name of the chat currently displayed, or None when it cannot be read."""
    message_list = _find_list(MESSAGE_LIST_TITLE)
    if message_list is None:
        return None

    node = message_list
    for _ in range(_HEADER_HOPS):
        node = ax.parent(node)
        if node is None:
            return None
        for child in ax.children(node):
            if ax.role_of(child) != "AXStaticText":
                continue
            text = ax.value_of(child).strip()
            if not text:
                continue
            match = _MEMBER_COUNT.match(text)
            return match.group(1) if match else text
    return None


def bubbles() -> list[str]:
    """Text of the bubbles currently rendered in the open chat.

    WeChat exposes no sender and no timestamp on these nodes, and only what is
    actually rendered - this is a best-effort detail view, not history.
    """
    message_list = _find_list(MESSAGE_LIST_TITLE)
    if message_list is None:
        return []
    texts = []
    for child in ax.children(message_list):
        text = (ax.title_of(child) or ax.value_of(child)).strip()
        if not text or is_time_label(text):
            continue
        texts.append(text)
    return texts


def dump_tree(max_depth: int = 40, max_lines: int = 400) -> list[str]:
    """Flattened tree dump, for ``--dump-ax`` and post-upgrade debugging."""
    root = _app_element()
    lines = []
    for depth, el in ax.walk(root, max_depth=max_depth):
        if len(lines) >= max_lines:
            lines.append("... truncated")
            break
        bits = [ax.role_of(el)]
        if title := ax.title_of(el):
            bits.append(f'title="{title}"')
        if value := ax.value_of(el):
            bits.append(f'value="{value}"')
        lines.append("  " * depth + " ".join(bits))
    return lines
