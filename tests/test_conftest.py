"""The guard of tests/conftest.py refuses, and it covers every test."""

from __future__ import annotations

import contextlib
import os
import shutil
import socket
import sqlite3
import sys
import threading
import unittest
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from . import conftest

if TYPE_CHECKING:
    from collections.abc import Callable

# What each does to the folder `f`, which holds the file "old". Should the guard
# fail, only that throwaway folder is touched.
OUTSIDE: dict[str, Callable[[Path], object]] = {
    "socket": lambda _: socket.socket().close(),
    "database": lambda f: sqlite3.connect(f / "new").close(),
    "open w": lambda f: (f / "new").open("w").close(),
    "open x": lambda f: (f / "new").open("xb").close(),
    "open a": lambda f: (f / "old").open("a").close(),
    "open r+": lambda f: (f / "old").open("r+").close(),
    "os.open": lambda f: os.close(os.open(f / "new", os.O_WRONLY | os.O_CREAT)),
    "write_bytes": lambda f: (f / "new").write_bytes(b""),
    "touch": lambda f: (f / "new").touch(),
    "mkdir": lambda f: (f / "new").mkdir(),
    "remove": lambda f: (f / "old").unlink(),
    "rmdir": lambda f: (f / "empty").rmdir(),
    "rename": lambda f: (f / "old").rename(f / "new"),
    "replace": lambda f: (f / "old").replace(f / "new"),
    "symlink": lambda f: (f / "new").symlink_to(f / "old"),
    "link": lambda f: (f / "new").hardlink_to(f / "old"),
    "chmod": lambda f: (f / "old").chmod(0o600),
    "utime": lambda f: os.utime(f / "old"),
    "truncate": lambda f: os.truncate(f / "old", 0),
    "copy": lambda f: shutil.copyfile(f / "old", f / "new"),
}
# Only announced, not done: what one of these starts or reaches would be real if
# the guard let it through, and some exist on one system only.
STARTS = (
    "_posixsubprocess.fork_exec",
    "_winapi.CreateProcess",
    "os.exec",
    "os.fork",
    "os.forkpty",
    "os.posix_spawn",
    "os.spawn",
    "os.startfile",
    "os.system",
    "pty.spawn",
    "socket.bind",
    "socket.connect",
    "socket.getaddrinfo",
    "sqlite3.connect",
    "subprocess.Popen",
)


@pytest.fixture(scope="module")
def outside(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder that is not the `tmp_path` of any test."""
    folder = tmp_path_factory.mktemp("outside")
    (folder / "old").write_bytes(b"old")
    (folder / "empty").mkdir()
    return folder


def _state(folder: Path) -> list[tuple[str, bytes]]:
    return sorted(
        (p.name, p.read_bytes() if p.is_file() else b"") for p in folder.iterdir()
    )


@pytest.mark.parametrize("name", OUTSIDE)
def test_each_of_these_is_refused(
    name: str, outside: Path, refusals: list[str]
) -> None:
    before = _state(outside)
    with pytest.raises(conftest.RefusedError):
        OUTSIDE[name](outside)
    assert len(refusals) == 1
    refusals.clear()
    assert _state(outside) == before


@pytest.mark.parametrize("name", OUTSIDE)
def test_a_test_with_tmp_path_is_refused_them_too(
    name: str, outside: Path, tmp_path: Path, refusals: list[str]
) -> None:
    assert tmp_path.is_dir()
    with pytest.raises(conftest.RefusedError):
        OUTSIDE[name](outside)
    refusals.clear()


@pytest.mark.parametrize("event", STARTS)
def test_each_of_these_events_is_refused(event: str, refusals: list[str]) -> None:
    with pytest.raises(conftest.RefusedError):
        sys.audit(event)
    assert refusals == [event]
    refusals.clear()


@pytest.mark.parametrize("event", STARTS)
def test_they_are_refused_outside_a_test_too(event: str, refusals: list[str]) -> None:
    # As while tests are collected, or in a fixture.
    conftest._Guard.armed = False
    with pytest.raises(conftest.RefusedError):
        sys.audit(event)
    refusals.clear()


@pytest.mark.parametrize("name", ["multiprocessing", "multiprocessing.spawn"])
def test_importing_multiprocessing_is_refused(name: str, refusals: list[str]) -> None:
    # Announced only: the module may be loaded already.
    with pytest.raises(conftest.RefusedError):
        sys.audit("import", name, None, None, None, None)
    refusals.clear()
    sys.audit("import", "multiprocessingx", None, None, None, None)


def test_the_name_of_this_machine_may_be_asked_for() -> None:
    sys.audit("socket.gethostname")


def test_events_that_the_calls_above_do_not_send_are_refused(
    outside: Path, tmp_path: Path
) -> None:
    # C code that opens a file by its mode alone sends no flags; and changing
    # the owner is not possible on every system.
    for path, refused in ((outside / "old", True), (tmp_path / "a", False)):
        opened = conftest._changes("open", (path, "wb", 0), tmp_path)
        owned = conftest._changes("os.chown", (path, 0, 0, -1), tmp_path)
        assert (opened is not None, owned is not None) == (refused, refused)
        for event in ("os.setxattr", "os.removexattr"):  # Linux only
            changed = conftest._changes(event, (path, "user.x"), tmp_path)
            assert (changed is not None) == refused
        copied = conftest._changes("_winapi.CopyFile2", ("a", path, 0), tmp_path)
        assert (copied is not None) == refused
    assert conftest._changes("open", (outside / "old", "rb", 0), tmp_path) is None


def test_files_below_tmp_path_can_be_changed(tmp_path: Path) -> None:
    folder = tmp_path / "folder"
    folder.mkdir()
    path = folder / "a"
    path.write_text("text", encoding="utf-8")
    path.chmod(0o600)
    os.utime(path)
    os.truncate(path, 1)
    path = path.rename(folder / "b")
    assert path.read_text(encoding="utf-8") == "t"
    path.unlink()
    folder.rmdir()


def test_a_path_cannot_leave_tmp_path(tmp_path: Path, refusals: list[str]) -> None:
    beside = tmp_path / ".." / f"{tmp_path.name}-beside"
    with pytest.raises(conftest.RefusedError):
        beside.write_bytes(b"")
    with pytest.raises(conftest.RefusedError):
        (tmp_path / "a").rename(beside)
    with pytest.raises(conftest.RefusedError):
        beside.rename(tmp_path / "a")
    refusals.clear()


@pytest.mark.skipif(sys.platform == "win32", reason="links need a right on Windows")
def test_a_link_does_not_lead_out_of_tmp_path(
    outside: Path, tmp_path: Path, refusals: list[str]
) -> None:
    link = tmp_path / "link"
    link.symlink_to(outside / "old")
    with pytest.raises(conftest.RefusedError):
        link.write_bytes(b"")
    with pytest.raises(conftest.RefusedError):
        link.chmod(0o600)
    assert len(refusals) == 2
    refusals.clear()
    link.unlink()  # the link itself lies inside
    link.symlink_to(outside)
    with pytest.raises(conftest.RefusedError):
        (link / "new").write_bytes(b"")
    refusals.clear()
    assert not (outside / "new").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="no folder descriptors")
def test_a_name_relative_to_a_descriptor_is_refused(
    tmp_path: Path, refusals: list[str]
) -> None:
    descriptor = os.open(tmp_path, os.O_RDONLY)
    try:
        with pytest.raises(conftest.RefusedError):
            os.mkdir(tmp_path / "a", dir_fd=descriptor)
    finally:
        os.close(descriptor)
    refusals.clear()


@pytest.mark.skipif(sys.platform == "win32", reason="links need a right on Windows")
def test_the_folder_above_a_link_is_the_one_above_its_target(
    outside: Path, tmp_path: Path, refusals: list[str]
) -> None:
    (tmp_path / "link").symlink_to(outside / "empty")
    with pytest.raises(conftest.RefusedError):
        # Written with `..`: this is a file in `outside`, not in `tmp_path`.
        os.mkdir(f"{tmp_path}/link/../new")  # noqa: PTH102
    with pytest.raises(conftest.RefusedError):
        os.truncate(f"{tmp_path}/link/../old", 0)
    refusals.clear()


def test_a_relative_name_is_not_opened_for_writing(
    tmp_path: Path, refusals: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # `os.open` with a `dir_fd` sends the same event as without one.
    monkeypatch.chdir(tmp_path)
    with pytest.raises(conftest.RefusedError):
        os.close(os.open("new", os.O_WRONLY | os.O_CREAT))
    refusals.clear()


def test_pytest_can_capture_the_output_of_a_test(
    capfd: pytest.CaptureFixture[str],
) -> None:
    os.write(1, b"text")
    assert capfd.readouterr().out == "text"


def test_pytest_can_capture_the_bytes_of_a_test(
    capfdbinary: pytest.CaptureFixture[bytes],
) -> None:
    os.write(1, b"text")
    assert capfdbinary.readouterr().out == b"text"


def test_reading_is_not_judged(outside: Path) -> None:
    assert (outside / "old").read_bytes()
    os.close(os.open(outside / "old", os.O_RDONLY))


def test_another_thread_is_refused_too(outside: Path, refusals: list[str]) -> None:
    caught: list[Exception] = []

    def run() -> None:
        try:
            (outside / "new").write_bytes(b"")
        except conftest.RefusedError as error:
            caught.append(error)

    thread = threading.Thread(target=run)
    thread.start()
    thread.join()
    assert len(caught) == len(refusals) == 1
    refusals.clear()


def test_a_swallowed_refusal_is_reported(outside: Path, refusals: list[str]) -> None:
    with contextlib.suppress(conftest.RefusedError):
        (outside / "new").write_bytes(b"")
    assert refusals == [f"open {str(outside / 'new')!r} for writing"]
    refusals.clear()


@pytest.mark.xfail(
    strict=True,
    # The refusal of this test, and not one that a fixture left before it.
    raises=pytest.RaisesExc(
        pytest.fail.Exception, match="^the test did what no test may do:"
    ),
    reason="a swallowed refusal",
)
def test_a_test_that_swallows_a_refusal_fails_at_its_end(outside: Path) -> None:
    # Strict: this test passes only by failing in that way.
    with contextlib.suppress(conftest.RefusedError):
        (outside / "new").write_bytes(b"")


@pytest.mark.parametrize(
    "end",
    [pytest.skip.Exception, pytest.xfail.Exception, unittest.SkipTest, ValueError],
)
def test_no_other_end_of_a_test_hides_a_refusal(
    end: type[BaseException], request: pytest.FixtureRequest, refusals: list[str]
) -> None:
    call = conftest.pytest_pyfunc_call(request.node)
    next(call)
    with pytest.raises(end):
        call.throw(end("nothing was refused"))
    call = conftest.pytest_pyfunc_call(request.node)
    next(call)
    refusals.append("a trial")
    with pytest.raises(pytest.fail.Exception, match="a trial"):
        call.throw(end("after a refusal"))
    assert refusals == []


@pytest.mark.parametrize("stop", [KeyboardInterrupt, pytest.exit.Exception])
def test_a_stop_of_the_run_stays_one(
    stop: type[BaseException], request: pytest.FixtureRequest, refusals: list[str]
) -> None:
    call = conftest.pytest_pyfunc_call(request.node)
    next(call)
    refusals.append("a trial")
    with pytest.raises(stop):
        call.throw(stop("stop"))
    assert refusals == ["a trial"]  # reported at the end of the run
    refusals.clear()


def test_the_guard_ends_with_the_run(refusals: list[str]) -> None:
    refusals.append("a trial")
    conftest.pytest_unconfigure()
    try:
        assert refusals == []
        sys.audit("subprocess.Popen")
    finally:
        conftest.pytest_configure()
    with pytest.raises(conftest.RefusedError):
        sys.audit("subprocess.Popen")
    refusals.clear()


def test_subtests_can_be_used(
    subtests: pytest.Subtests,
    capsys: pytest.CaptureFixture[str],  # noqa: ARG001 - for a run with --capture=fd
) -> None:
    with subtests.test("one"):
        assert True


def test_a_refusal_after_the_last_test_fails_the_run(refusals: list[str]) -> None:
    quiet = conftest.pytest_sessionfinish()
    next(quiet)
    with pytest.raises(StopIteration):
        quiet.send(None)
    late = conftest.pytest_sessionfinish()
    next(late)
    refusals.append("a trial")
    with pytest.raises(pytest.exit.Exception, match="a trial") as caught:
        late.send(None)
    assert caught.value.returncode == 1
    refusals.clear()


def test_another_kind_of_test_is_not_collected(request: pytest.FixtureRequest) -> None:
    conftest.pytest_collection_modifyitems(request.session.items)

    class Other(pytest.Function):
        """As pytest makes one for a method of a `unittest.TestCase`."""

    other = Other.from_parent(request.node.parent, name="x", callobj=lambda: None)
    with pytest.raises(pytest.UsageError, match="plain test functions"):
        conftest.pytest_collection_modifyitems([request.node, other])


def test_what_was_refused_fails_a_test(refusals: list[str]) -> None:
    conftest._fail_on_refusals("nothing")
    refusals.append("a trial")
    with pytest.raises(pytest.fail.Exception, match="a trial"):
        conftest._fail_on_refusals("this test")
    assert refusals == []


def test_the_guard_is_on_and_every_test_passes_through_it(
    request: pytest.FixtureRequest,
) -> None:
    assert conftest._Guard.armed
    # The hook that arms it is called for plain functions, and no others are
    # collected (see above).
    items = request.session.items
    assert request.node in items
    assert [
        item.nodeid for item in items if not isinstance(item, pytest.Function)
    ] == []
    # A conftest.py in a folder below could take the call away from the hook.
    assert list(Path(__file__).parent.rglob("conftest.py")) == [Path(conftest.__file__)]
