"""A guard for every test: no network, no program, no write outside `tmp_path`.

adbguest only builds bytes, so no test needs more than that. The guard is one
audit hook, armed from the setup of a test to its teardown. It refuses by
default, on every thread: an event of the network or of a new process, and
every file event that changes something outside the `tmp_path` of the test. A
test that does not ask for `tmp_path` may change nothing at all.

A refused action raises `RefusedError`. It is also written down, and a test that
swallowed the error fails at its end. Reading files is not judged. The hook
sees what Python announces as audit events; it is an aid against mistakes and
no sandbox.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator

# An event that starts with one of these is refused, whatever its arguments.
REFUSED = (
    "socket.",
    "subprocess.",
    "os.system",
    "os.exec",
    "os.fork",  # os.forkpty too
    "os.posix_spawn",
    "os.spawn",
    "os.startfile",
    "pty.spawn",
    "_winapi.CreateProcess",
    "sqlite3.connect",  # creates its file without an "open" event
)
# File event -> the positions of the paths it changes, and of the folder
# descriptors that a relative path would be taken against.
CHANGES: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {
    "os.chmod": ((0,), (2,)),
    "os.chown": ((0,), (3,)),
    "os.link": ((0, 1), (2, 3)),
    "os.mkdir": ((0,), (2,)),
    "os.remove": ((0,), (1,)),
    "os.rename": ((0, 1), (2, 3)),
    "os.rmdir": ((0,), (1,)),
    "os.symlink": ((1,), (2,)),
    "os.truncate": ((0,), ()),
    "os.utime": ((0,), (3,)),
}
# These act on the file behind a link; the others act on the link itself.
FOLLOWS_LINKS = frozenset({"open", "os.chmod", "os.chown", "os.truncate", "os.utime"})
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


class RefusedError(RuntimeError):
    """The test tried something that no test here needs."""


class _Guard:
    """What the audit hook knows about the running test."""

    armed = False
    folder: Path | None = None
    refusals: list[str]


def _opens_for_writing(mode: object, flags: object) -> bool:
    if isinstance(mode, str) and set(mode) & set("wax+"):
        return True
    return isinstance(flags, int) and bool(flags & WRITE_FLAGS)


def _is_inside(path: object, folder: Path | None, *, follow: bool) -> bool:
    """Whether `path` lies below `folder`; anything unclear does not."""
    if folder is None or not isinstance(path, str | bytes | os.PathLike):
        return False  # a descriptor, for example
    name = os.path.abspath(os.fsdecode(path))  # noqa: PTH100 - keeps a last link
    if follow:
        real = os.path.realpath(name)
    else:
        parent, last = os.path.split(name)
        real = os.path.join(os.path.realpath(parent), last)  # noqa: PTH118
    return Path(real).is_relative_to(folder)


def _refusal(event: str, args: tuple[object, ...], folder: Path | None) -> str | None:
    """Say why `event` is refused, or return None."""
    if event.startswith(REFUSED):
        return event
    follow = event in FOLLOWS_LINKS
    if event == "open":
        path, mode, flags = args
        if not _opens_for_writing(mode, flags) or _is_inside(
            path, folder, follow=follow
        ):
            return None
        return f"open {path!r} for writing"
    if event in CHANGES:
        paths, descriptors = CHANGES[event]
        for position in paths:
            if not _is_inside(args[position], folder, follow=follow):
                return f"{event} {args[position]!r}"
        if any(args[position] != -1 for position in descriptors):
            return f"{event} relative to a descriptor"
    return None


def _audit(event: str, args: tuple[object, ...]) -> None:
    if not _Guard.armed:
        return
    if (why := _refusal(event, args, _Guard.folder)) is not None:
        _Guard.refusals.append(why)
        msg = f"a test may not do this: {why}"
        raise RefusedError(msg)


sys.addaudithook(_audit)  # it cannot be removed, so it is added once, here


@pytest.fixture(autouse=True)
def refusals(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> Iterator[list[str]]:
    """Arm the guard for this test; what it refused is in the list.

    A test of the guard itself empties the list after looking at it.
    """
    folder = None
    if "tmp_path" in request.fixturenames:
        folder = Path(os.path.realpath(request.getfixturevalue("tmp_path")))
    # A module imported during a test would write its bytecode.
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    _Guard.folder, _Guard.refusals = folder, []
    _Guard.armed = True
    try:
        yield _Guard.refusals
    finally:
        _Guard.armed = False
    assert _Guard.refusals == [], "the test did what no test may do"
