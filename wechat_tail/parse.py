"""Turn one raw sidebar row into structured fields.

A row from WeChat's accessibility tree is a single string with line breaks:

    SG氪佬格外猛
    [2条] 三国雨: 那我来一个吧
    19:04
    消息免打扰

Layout is not fixed. Flags ("已置顶", "消息免打扰") may appear on their own
line, the preview may wrap onto a second line, and system notices have no
sender at all:

    服务号
    [28条]
    深圳万象前海: 前海漫游接住城市松弛时刻
    18:52

Everything here is pure; ``tests/fixtures`` holds real captured rows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

FLAGS = ("已置顶", "消息免打扰")

TIME_PATTERNS = (
    re.compile(r"^\d{1,2}:\d{2}$"),
    re.compile(r"^昨天(\s+\d{1,2}:\d{2})?$"),
    re.compile(r"^星期[一二三四五六日天]$"),
    re.compile(r"^\d{4}[/-]\d{1,2}[/-]\d{1,2}$"),
    re.compile(r"^\d{1,2}[/-]\d{1,2}$"),
    re.compile(r"^\d{1,2}月\d{1,2}日(\s+\d{1,2}:\d{2})?$"),
)

UNREAD = re.compile(r"^\[(\d+)条\]\s*")
SENDER = re.compile(r"^([^:：\n]{1,24})[:：]\s*(.*)$", re.DOTALL)

SYSTEM_HINTS = (
    "邀请",
    "加入了群聊",
    "退出了群聊",
    "移出群聊",
    "撤回了一条消息",
    "修改群名为",
    "开启了朋友验证",
    "以上是打招呼的内容",
    "你已添加了",
    "不是朋友关系",
    "请注意隐私安全",
    "以下是新消息",
)

MEDIA_TOKENS = (
    "[图片]",
    "[视频]",
    "[语音]",
    "[文件]",
    "[表情]",
    "[动画表情]",
    "[位置]",
    "[链接]",
    "[小程序]",
    "[转账]",
    "[红包]",
    "[音乐]",
    "[名片]",
    "[聊天记录]",
    "[引用]",
    "动画表情",
    "图片",
    "视频",
    "语音",
    "文件",
    "位置",
    "链接",
    "小程序",
    "转账",
    "红包",
    "音乐",
    "名片",
    "聊天记录",
)

# Rows that look like chats but are folders or aggregate entries.
IGNORED_GROUPS = ("折叠的聊天",)



@dataclass(frozen=True)
class Row:
    group: str
    time: str = ""
    unread: int = 0
    muted: bool = False
    pinned: bool = False
    body: str = ""
    sender: str | None = None
    text: str = ""
    is_system: bool = False

    @property
    def is_media(self) -> bool:
        return self.text.strip() in MEDIA_TOKENS


def is_time_label(line: str) -> bool:
    return any(p.match(line) for p in TIME_PATTERNS)


def parse_row(raw: str) -> Row | None:
    """Parse one raw row. Returns None for empty input."""
    lines = [line.strip() for line in raw.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    if not lines:
        return None

    group = lines[0]
    rest = lines[1:]

    muted = "消息免打扰" in rest
    pinned = "已置顶" in rest
    rest = [line for line in rest if line not in FLAGS]

    time_label = ""
    if rest and is_time_label(rest[-1]):
        time_label = rest.pop()

    body = " ".join(line for line in rest if line).strip()

    unread = 0
    if match := UNREAD.match(body):
        unread = int(match.group(1))
        body = body[match.end():]

    sender: str | None = None
    text = body
    is_system = False
    if body:
        match = SENDER.match(body)
        if match and not match.group(1).isdigit():
            sender, text = match.group(1), match.group(2)
        elif any(hint in body for hint in SYSTEM_HINTS):
            is_system = True

    return Row(
        group=group,
        time=time_label,
        unread=unread,
        muted=muted,
        pinned=pinned,
        body=body,
        sender=sender,
        text=text,
        is_system=is_system,
    )
