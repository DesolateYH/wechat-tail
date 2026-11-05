"""Command line entry point for wechat-tail."""

from __future__ import annotations

import argparse
import difflib
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

from . import ax, wechat
from .diff import Tracker
from .parse import IGNORED_GROUPS, Row, parse_row
from .render import Renderer

CONFIG_PATHS = (
    Path("config.yaml"),
    Path.home() / ".config" / "wechat-tail" / "config.yaml",
)

WATCHDOG_COOLDOWN = 30.0

PERMISSION_HELP = """\
wechat-tail needs the macOS Accessibility permission.

Open System Settings -> Privacy & Security -> Accessibility and enable the
application you run this from (Terminal, iTerm2, ...), then start it again.
"""


@dataclass
class Config:
    groups: list[str] = field(default_factory=list)
    interval: float = 1.0
    detail: bool = True
    color: bool = True
    show_unread: bool = True
    watchdog: bool = True


def load_config(path: Path | None = None) -> Config:
    candidates = [path] if path else list(CONFIG_PATHS)
    for candidate in candidates:
        if candidate and candidate.exists():
            data = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            return Config(
                groups=list(data.get("groups") or []),
                interval=float(data.get("interval", 1.0)),
                detail=bool(data.get("detail", True)),
                color=bool(data.get("color", True)),
                show_unread=bool(data.get("show_unread", True)),
                watchdog=bool(data.get("watchdog", True)),
            )
    return Config()


def _collect() -> list[Row]:
    ignored = set(IGNORED_GROUPS)
    rows = []
    for raw in wechat.sidebar_rows():
        row = parse_row(raw)
        if row and row.group not in ignored:
            rows.append(row)
    return rows


def _monitor(rows: list[Row], config: Config) -> list[Row]:
    if not config.groups:
        return rows
    wanted = set(config.groups)
    return [row for row in rows if row.group in wanted]


def _warn_missing(rows: list[Row], config: Config) -> None:
    if not config.groups:
        return
    present = {row.group for row in rows}
    for name in config.groups:
        if name in present:
            continue
        hint = difflib.get_close_matches(name, present, n=1)
        suggestion = f"  did you mean {hint[0]!r}?" if hint else ""
        print(f"warn: group {name!r} is not in the sidebar.{suggestion}", file=sys.stderr)


def _print_table(rows: list[Row]) -> None:
    for row in rows:
        flags = []
        if row.unread:
            flags.append(f"{row.unread}条")
        if row.muted:
            flags.append("免打扰")
        if row.pinned:
            flags.append("置顶")
        print(
            f"{row.group}\n"
            f"    time={row.time or '-'}  flags={','.join(flags) or '-'}  "
            f"sender={row.sender or '-'}  system={row.is_system}\n"
            f"    text={row.text}"
        )


def _run_loop(config: Config, once: bool = False) -> int:
    renderer = Renderer(color=config.color, show_unread=config.show_unread)
    tracker = Tracker()
    first = True
    last_chat: str | None = None
    warned_window = False
    warned_missing = False
    last_error = ""
    next_watchdog = 0.0
    suppress_detail_until = 0.0

    while True:
        try:
            rows = _monitor(_collect(), config)
        except wechat.WeChatNotRunning:
            if last_error != "not-running":
                print("waiting for WeChat to start...", file=sys.stderr)
                last_error = "not-running"
            time.sleep(max(config.interval, 2.0))
            continue

        if not rows and not wechat.window_open():
            if config.watchdog and not once and time.monotonic() >= next_watchdog:
                next_watchdog = time.monotonic() + WATCHDOG_COOLDOWN
                if wechat.reopen_and_minimize():
                    print(
                        "WeChat's window was closed; reopened and minimised it.",
                        file=sys.stderr,
                    )
                    warned_window = False
                    # Restoring the window can also restore a different chat,
                    # which must not look like the user opening one.
                    last_chat = wechat.current_chat()
                    suppress_detail_until = time.monotonic() + 3.0
                    continue
            if not warned_window:
                print(
                    "WeChat's main window is closed; open it (minimising is fine) "
                    "and this will resume.",
                    file=sys.stderr,
                )
                warned_window = True
            if once:
                return 1
            time.sleep(max(config.interval, 2.0))
            continue

        warned_window = False
        last_error = ""

        if not warned_missing:
            _warn_missing(rows, config)
            warned_missing = True

        if first:
            tracker.seed(rows)
            last_chat = wechat.current_chat()
            first = False
            if once:
                _print_table(rows)
                return 0
        else:
            for row in tracker.update(rows):
                print(renderer.line(row), flush=True)

        if config.detail:
            chat = wechat.current_chat()
            worth_showing = (
                chat is not None
                and chat != last_chat
                and time.monotonic() >= suppress_detail_until
                and (not config.groups or chat in config.groups)
            )
            if worth_showing:
                texts = wechat.bubbles()
                if texts:
                    for line in renderer.detail_block(chat, texts):
                        print(line, flush=True)
            last_chat = chat

        if once:
            return 0
        time.sleep(config.interval)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wechat-tail",
        description="Stream new messages from selected WeChat groups into a terminal.",
    )
    parser.add_argument("--config", type=Path, help="path to config.yaml")
    parser.add_argument("--groups", help="comma separated group names (overrides config)")
    parser.add_argument("--interval", type=float, help="poll interval in seconds")
    parser.add_argument("--list", action="store_true", help="print parsed sidebar rows and exit")
    parser.add_argument("--dump-ax", action="store_true", help="print the accessibility tree and exit")
    parser.add_argument("--once", action="store_true", help="read one cycle and exit")
    parser.add_argument("--no-detail", action="store_true", help="do not print bubbles when you open a chat")
    parser.add_argument(
        "--no-watchdog",
        action="store_true",
        help="do not reopen WeChat's window when you close it",
    )
    parser.add_argument("--no-color", action="store_true", help="disable colours")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if not ax.is_trusted():
        print(PERMISSION_HELP, file=sys.stderr)
        return 2

    if args.dump_ax:
        try:
            for line in wechat.dump_tree():
                print(line)
        except wechat.WeChatNotRunning:
            print("WeChat is not running.", file=sys.stderr)
            return 1
        return 0

    config = load_config(args.config)
    if args.groups:
        config.groups = [name.strip() for name in args.groups.split(",") if name.strip()]
    if args.interval:
        config.interval = args.interval
    if args.no_detail:
        config.detail = False
    if args.no_color:
        config.color = False
    if args.no_watchdog:
        config.watchdog = False

    if args.list:
        try:
            rows = _collect()
        except wechat.WeChatNotRunning:
            print("WeChat is not running.", file=sys.stderr)
            return 1
        if not rows:
            print("No rows found. Is WeChat's main window open?", file=sys.stderr)
            return 1
        _print_table(rows)
        return 0

    try:
        return _run_loop(config, once=args.once)
    except KeyboardInterrupt:
        print()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
