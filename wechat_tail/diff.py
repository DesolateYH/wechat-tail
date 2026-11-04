"""Decide which sidebar rows represent genuinely new activity.

WeChat gives us no message ids, so a row is compared against the last value
seen for that group. Three fields participate:

* ``body``   - the preview text, i.e. the message that is currently newest
* ``time``   - the row's time label (minute granularity)
* ``unread`` - the unread counter

A change counts as a new message when the preview changed, or when the unread
counter grew (which catches someone sending the same text twice inside one
minute). Counter *drops* are deliberately ignored: that is what happens when
you read a chat yourself.
"""

from __future__ import annotations

from dataclasses import dataclass

from .parse import Row


@dataclass(frozen=True)
class Snapshot:
    body: str
    time: str
    unread: int


def _snapshot(row: Row) -> Snapshot:
    return Snapshot(body=row.body, time=row.time, unread=row.unread)


class Tracker:
    """Per-group memory of the last seen snapshot.

    Groups that scroll out of the visible sidebar are kept in memory, so a
    group that comes back after being quiet does not replay its last message.
    """

    def __init__(self) -> None:
        self._seen: dict[str, Snapshot] = {}

    def seed(self, rows: list[Row]) -> None:
        """Absorb the current state without emitting anything."""
        for row in rows:
            self._seen[row.group] = _snapshot(row)

    def update(self, rows: list[Row]) -> list[Row]:
        """Return the rows that are new since the previous call."""
        fresh: list[Row] = []
        for row in rows:
            current = _snapshot(row)
            previous = self._seen.get(row.group)
            self._seen[row.group] = current

            if previous is None or current == previous:
                continue
            if current.body != previous.body or current.unread > previous.unread:
                fresh.append(row)
        return fresh

    def known_groups(self) -> set[str]:
        return set(self._seen)
