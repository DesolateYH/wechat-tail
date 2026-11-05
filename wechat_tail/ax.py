"""Thin wrappers over the macOS Accessibility (AX) API.

Nothing in here knows anything about WeChat. Keeping the WeChat-specific
assumptions out of this module is what makes ``wechat.py`` the only file to
touch when Tencent changes the UI.
"""

from __future__ import annotations

from typing import Any, Iterator

from ApplicationServices import (
    AXIsProcessTrusted,
    AXUIElementCopyAttributeNames,
    AXUIElementCopyAttributeValue,
    AXUIElementCreateApplication,
    AXUIElementSetAttributeValue,
    kAXChildrenAttribute,
    kAXErrorSuccess,
    kAXMinimizedAttribute,
    kAXParentAttribute,
    kAXRoleAttribute,
    kAXTitleAttribute,
    kAXValueAttribute,
    kAXWindowsAttribute,
)


def is_trusted() -> bool:
    """True when this process is allowed to inspect other apps."""
    return bool(AXIsProcessTrusted())


def app(pid: int) -> Any:
    return AXUIElementCreateApplication(pid)


def get(el: Any, name: str) -> Any:
    """Read one attribute, returning None when it is missing or unreadable."""
    err, value = AXUIElementCopyAttributeValue(el, name, None)
    return value if err == kAXErrorSuccess else None


def attribute_names(el: Any) -> list[str]:
    err, names = AXUIElementCopyAttributeNames(el, None)
    return list(names) if err == kAXErrorSuccess and names else []


def role_of(el: Any) -> str:
    value = get(el, kAXRoleAttribute)
    return value if isinstance(value, str) else ""


def title_of(el: Any) -> str:
    value = get(el, kAXTitleAttribute)
    return value if isinstance(value, str) else ""


def value_of(el: Any) -> str:
    value = get(el, kAXValueAttribute)
    return value if isinstance(value, str) else ""


def children(el: Any) -> list:
    value = get(el, kAXChildrenAttribute)
    return list(value) if value else []


def parent(el: Any) -> Any:
    return get(el, kAXParentAttribute)


def set_attr(el: Any, name: str, value: Any) -> bool:
    return AXUIElementSetAttributeValue(el, name, value) == kAXErrorSuccess


def minimize(el: Any) -> bool:
    return set_attr(el, kAXMinimizedAttribute, True)


def ancestor(el: Any, role: str, max_hops: int = 8) -> Any:
    """First ancestor with the given role, or None."""
    node = el
    for _ in range(max_hops):
        node = parent(node)
        if node is None:
            return None
        if role_of(node) == role:
            return node
    return None


def windows(el: Any) -> list:
    value = get(el, kAXWindowsAttribute)
    return list(value) if value else []


def walk(el: Any, max_depth: int = 20, _depth: int = 0) -> Iterator[tuple[int, Any]]:
    yield _depth, el
    if _depth >= max_depth:
        return
    for child in children(el):
        yield from walk(child, max_depth, _depth + 1)


def find(
    root: Any,
    *,
    role: str | None = None,
    title: str | None = None,
    max_depth: int = 20,
) -> list:
    """Every descendant matching the given role and/or title."""
    found: list = []
    for _, el in walk(root, max_depth):
        if role is not None and role_of(el) != role:
            continue
        if title is not None and title_of(el) != title:
            continue
        found.append(el)
    return found
