from datetime import datetime

import re

from wechat_tail.parse import parse_row
from wechat_tail.render import Renderer

NOW = datetime(2026, 11, 4, 19, 4, 5)


def test_colour_mode_emits_well_formed_sequences():
    row = parse_row("产品迭代群\n[2条] 张三: 这个版本什么时候发\n19:04\n消息免打扰")
    line = Renderer(color=True).line(row, now=NOW)
    assert "\033[\033[" not in line
    for sequence in re.findall(r"\033\[[0-9;]*m", line):
        assert sequence in {"\033[0m"} or sequence.endswith("m")
    assert line.count("\033[0m") >= 3


def test_plain_line_has_no_escape_codes_when_colour_is_off():
    row = parse_row("产品迭代群\n[2条] 张三: 这个版本什么时候发\n19:04\n消息免打扰")
    line = Renderer(color=False).line(row, now=NOW)
    assert "\033[" not in line
    assert "19:04:05" in line
    assert "产品迭代群" in line
    assert "张三" in line
    assert "这个版本什么时候发" in line
    assert "(2条)" in line


def test_system_rows_are_labelled():
    row = parse_row("运营通知群\n\"李四\"邀请\"王五\"加入了群聊\n18:56")
    line = Renderer(color=False).line(row, now=NOW)
    assert "·系统·" in line
    assert "加入了群聊" in line


def test_cjk_width_padding():
    renderer = Renderer(color=False)
    assert renderer._width("中文ab") == 6
    assert renderer._pad("中文", 6) == "中文  "


def test_long_group_names_are_kept_whole():
    row = parse_row("非常非常非常非常长的群名\n压力给到后端\n18:44")
    line = Renderer(color=False).line(row, now=NOW)
    assert "非常非常非常非常长的群名" in line


def test_short_group_names_are_padded_to_the_column():
    renderer = Renderer(color=False)
    assert renderer._width(renderer._pad("群A", 14, truncate=False)) == 14


def test_truncation_helper_still_works_for_the_sender_column():
    renderer = Renderer(color=False)
    padded = renderer._pad("非常非常非常非常长的名字", 9)
    assert "…" in padded
    assert renderer._width(padded) == 9


def test_detail_block_lists_bubbles():
    lines = Renderer(color=False).detail_block("产品迭代群", ["第一条", "第二条"])
    assert any("产品迭代群" in line for line in lines)
    assert any("第一条" in line for line in lines)
    assert any("第二条" in line for line in lines)
