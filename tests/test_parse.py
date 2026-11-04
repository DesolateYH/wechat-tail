import json
from pathlib import Path

import pytest

from wechat_tail.parse import is_time_label, parse_row

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "sidebar_rows.json").read_text(encoding="utf-8")
)


def by_group(name: str):
    for raw in FIXTURES:
        row = parse_row(raw)
        if row and row.group == name:
            return row
    raise AssertionError(f"{name} missing from fixtures")


def test_plain_row():
    row = by_group("闲聊群")
    assert row.time == "18:44"
    assert row.unread == 0
    assert row.muted is False
    assert row.sender is None
    assert row.text == "压力给到后端"
    assert row.is_system is False


def test_unread_sender_and_mute_flag():
    row = by_group("产品迭代群")
    assert row.time == "19:04"
    assert row.unread == 2
    assert row.muted is True
    assert row.pinned is False
    assert row.sender == "张三"
    assert row.text == "这个版本什么时候发"


def test_pinned_row_with_wrapped_preview():
    row = by_group("客户对接群")
    assert row.pinned is True
    assert row.time == "17:09"
    assert row.body.startswith("本周排期")
    assert row.sender is None
    assert "联调来不及" in row.text


def test_system_notice_has_no_sender():
    row = by_group("运营通知群")
    assert row.sender is None
    assert row.is_system is True
    assert row.time == "18:56"
    assert "加入了群聊" in row.text


def test_preview_wrapped_onto_its_own_line():
    row = by_group("内部公告")
    assert row.unread == 28
    assert row.sender == "公告小助手"
    assert row.text.startswith("双十一活动规则")


def test_media_placeholder():
    row = by_group("图片群")
    assert row.sender == "赵六"
    assert row.text == "图片"
    assert row.is_media is True


def test_folder_row_parses_but_is_ignored_by_the_cli():
    row = by_group("折叠的聊天")
    assert row.time == ""
    assert row.unread == 2770
    assert row.sender == "破晓战歌"


def test_time_inside_text_is_not_mistaken_for_a_sender():
    row = by_group("两人小窗")
    assert row.sender is None
    assert row.text == "10:30 开个会吧"
    assert row.time == "昨天"


@pytest.mark.parametrize("raw", ["", "\n\n", "   "])
def test_empty_input(raw):
    assert parse_row(raw) is None


def test_multiline_body_is_joined():
    row = parse_row("群\n第一行\n第二行\n18:00")
    assert row.text == "第一行 第二行"


@pytest.mark.parametrize(
    "label,expected",
    [("19:04", True), ("昨天", True), ("星期三", True), ("10/12", True), ("2026/10/12", True), ("19:04 hello", False)],
)
def test_time_labels(label, expected):
    assert is_time_label(label) is expected
