from wechat_tail.diff import Tracker
from wechat_tail.parse import parse_row


def rows(*raws):
    return [parse_row(raw) for raw in raws]


BASE = "群A\n[2条] 张三: 第一条\n19:04\n消息免打扰"
SAME = "群A\n[2条] 张三: 第一条\n19:04\n消息免打扰"
NEW_TEXT = "群A\n[3条] 李四: 第二条\n19:05\n消息免打扰"
SAME_TEXT_MORE_UNREAD = "群A\n[3条] 张三: 第一条\n19:05\n消息免打扰"
READ = "群A\n张三: 第一条\n19:04\n消息免打扰"


def test_seed_emits_nothing():
    tracker = Tracker()
    tracker.seed(rows(BASE))
    assert tracker.update(rows(SAME)) == []


def test_changed_preview_emits():
    tracker = Tracker()
    tracker.seed(rows(BASE))
    fresh = tracker.update(rows(NEW_TEXT))
    assert [row.sender for row in fresh] == ["李四"]
    assert [row.unread for row in fresh] == [3]


def test_identical_text_with_growing_unread_emits():
    tracker = Tracker()
    tracker.seed(rows(BASE))
    assert len(tracker.update(rows(SAME_TEXT_MORE_UNREAD))) == 1


def test_reading_a_chat_does_not_emit():
    tracker = Tracker()
    tracker.seed(rows(BASE))
    assert tracker.update(rows(READ)) == []


def test_group_seen_for_the_first_time_is_silent():
    tracker = Tracker()
    tracker.seed(rows(BASE))
    assert tracker.update(rows(BASE, "群B\n新群的第一条\n19:05")) == []


def test_group_that_scrolls_away_and_back_does_not_replay():
    tracker = Tracker()
    tracker.seed(rows(BASE))
    tracker.update(rows(SAME))
    tracker.update(rows())            # 群滚出可视区
    assert tracker.update(rows(SAME)) == []


def test_state_is_tracked_per_group():
    tracker = Tracker()
    tracker.seed(rows(BASE, "群B\n[1条] 王五: hello\n19:04"))
    fresh = tracker.update(rows(NEW_TEXT, "群B\n[1条] 王五: hello\n19:04"))
    assert [row.group for row in fresh] == ["群A"]
