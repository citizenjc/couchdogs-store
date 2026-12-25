"""The Plex start script restarts a live app whose QtWebEngine UI died.

A live Plex tree showed what the earlier check missed: the renderer keeps the
zygote's command line (--type=zygote), so a type label cannot tell it apart.
The renderer is the QtWebEngineProc whose parent is another QtWebEngineProc;
the idle zygotes' parent is plex-bin. These tests fake that tree with flatpak,
a zygote and a renderer in a temporary PATH. The zygote is Python so a killed
renderer stays a zombie until the zygote is stopped.
"""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
START = REPO / "apps/plex/image/start.sh"


def write(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(0o755)


FAKE_FLATPAK = """#!/bin/bash
set -u
echo "run $*" >> "$FAKE_LOG"
count=0
[ -f "$FAKE_STATE/count" ] && count=$(cat "$FAKE_STATE/count")
count=$((count + 1))
echo "$count" > "$FAKE_STATE/count"
if [ "$FAKE_SCENARIO" = exit ]; then
    exit "${FAKE_EXIT:-0}"
fi
if [ "$FAKE_SCENARIO" = stubborn ]; then
    if [ "$count" -eq 1 ]; then
        "$FAKE_BIN/stubborn" &
        echo $! > "$FAKE_STATE/stubborn_pid"
        trap 'exit 0' TERM
    else
        if [ -f "$FAKE_STATE/stubborn_pid" ] && kill -0 "$(cat "$FAKE_STATE/stubborn_pid")" 2>/dev/null; then
            echo 1 > "$FAKE_STATE/run2_saw_stubborn"
        else
            echo 0 > "$FAKE_STATE/run2_saw_stubborn"
        fi
    fi
fi
"$FAKE_BIN/QtWebEngineProcess" --type=zygote &
zygote=$!
echo "$zygote" > "$FAKE_ZYGOTE_PID"
if { [ "$FAKE_SCENARIO" = ui ] || [ "$FAKE_SCENARIO" = stubborn ]; } && [ "$count" -ge 2 ]; then
    sleep 0.3
    kill "$zygote" 2>/dev/null || true
    [ -f "$FAKE_UI_PID" ] && kill "$(cat "$FAKE_UI_PID")" 2>/dev/null || true
    exit 0
fi
if [ "$FAKE_SCENARIO" = limit ]; then
    sleep 0.3
    [ -f "$FAKE_UI_PID" ] && kill "$(cat "$FAKE_UI_PID")" 2>/dev/null || true
fi
while :; do sleep 1; done
"""

FAKE_ZYGOTE = """#!PYTHON
import os
import subprocess
import sys
import time

if "--type=renderer" in sys.argv:
    while True:
        time.sleep(1)

child = subprocess.Popen([
    os.path.join(os.environ["FAKE_BIN"], "QtWebEngineProcess"),
    "--type=renderer",
])
with open(os.environ["FAKE_UI_PID"], "w") as f:
    f.write(str(child.pid))
while True:
    time.sleep(1)
"""

FAKE_STUBBORN = """#!/bin/bash
trap '' TERM
while :; do sleep 1; done
"""


class Plex:
    def __init__(self, tmp_path: Path):
        self.tmp = tmp_path
        self.bin = tmp_path / "bin"
        self.state = tmp_path / "state"
        self.bin.mkdir()
        self.state.mkdir()
        self.log = tmp_path / "out"
        self.ui_pid = self.state / "ui_pid"
        self.zygote_pid = self.state / "zygote_pid"
        self.stubborn_pid = self.state / "stubborn_pid"
        write(self.bin / "flatpak", FAKE_FLATPAK)
        write(self.bin / "QtWebEngineProcess", FAKE_ZYGOTE.replace("PYTHON", sys.executable))
        write(self.bin / "stubborn", FAKE_STUBBORN)
        self.conf = tmp_path / ".var/app/tv.plex.PlexHTPC/data/plex/mpv.conf"
        self.proc: subprocess.Popen | None = None

    def start(self, scenario: str, max_recoveries: int = 2, exit_code: int = 0,
              poll: str = "0.05") -> subprocess.Popen:
        env = os.environ.copy()
        env.update({
            "PATH": f"{self.bin}:{env['PATH']}",
            "DISPLAY": ":0",
            "HOME": str(self.tmp),
            "FAKE_BIN": str(self.bin),
            "FAKE_STATE": str(self.state),
            "FAKE_LOG": str(self.log),
            "FAKE_UI_PID": str(self.ui_pid),
            "FAKE_ZYGOTE_PID": str(self.zygote_pid),
            "FAKE_SCENARIO": scenario,
            "FAKE_EXIT": str(exit_code),
            "COUCHDOGS_PLEX_POLL": poll,
            "COUCHDOGS_PLEX_MISSING_CHECKS": "3",
            "COUCHDOGS_PLEX_RECOVER_WINDOW": "60",
            "COUCHDOGS_PLEX_MAX_RECOVERIES": str(max_recoveries),
            "COUCHDOGS_PLEX_STOP_GRACE": "1",
        })
        self.proc = subprocess.Popen(
            ["bash", str(START)],
            cwd=self.tmp,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return self.proc

    def wait_for(self, path: Path, timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if path.exists():
                return
            time.sleep(0.01)
        raise AssertionError(f"timed out waiting for {path}")

    def output(self) -> str:
        assert self.proc is not None
        out, _ = self.proc.communicate(timeout=15)
        return out

    def cleanup(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        for path in (self.ui_pid, self.zygote_pid, self.stubborn_pid):
            if not path.exists():
                continue
            try:
                os.kill(int(path.read_text()), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass


@pytest.fixture
def plex(tmp_path):
    runner = Plex(tmp_path)
    try:
        yield runner
    finally:
        runner.cleanup()


def test_normal_exit_keeps_the_exit_code(plex):
    plex.start("exit", exit_code=7)
    out = plex.output()
    assert plex.proc.returncode == 7
    assert "restarting Plex" not in out


def test_killed_renderer_restarts_once_then_exits(plex):
    plex.start("ui")
    plex.wait_for(plex.ui_pid)
    time.sleep(0.3)
    os.kill(int(plex.ui_pid.read_text()), signal.SIGKILL)
    out = plex.output()
    assert plex.proc.returncode == 0
    assert out.count("restarting Plex") == 1
    assert "1/2" in out
    assert (plex.state / "count").read_text().strip() == "2"


def test_zombie_renderer_counts_as_missing(plex):
    plex.start("ui")
    plex.wait_for(plex.ui_pid)
    time.sleep(0.3)
    renderer = int(plex.ui_pid.read_text())
    os.kill(renderer, signal.SIGKILL)
    time.sleep(0.1)
    stat = Path(f"/proc/{renderer}/stat").read_text()
    assert stat.rsplit(")", 1)[1].split()[0] == "Z"
    out = plex.output()
    assert plex.proc.returncode == 0
    assert out.count("restarting Plex") == 1


def test_sigterm_stops_plex_promptly(plex):
    plex.start("sigterm")
    plex.wait_for(plex.ui_pid)
    time.sleep(0.2)
    renderer = int(plex.ui_pid.read_text())
    started = time.monotonic()
    plex.proc.send_signal(signal.SIGTERM)
    out = plex.output()
    elapsed = time.monotonic() - started
    assert plex.proc.returncode == 143
    assert elapsed < 5
    assert "restarting Plex" not in out
    with pytest.raises(ProcessLookupError):
        os.kill(renderer, 0)


def test_restart_limit_gives_up(plex):
    plex.start("limit", max_recoveries=2)
    out = plex.output()
    assert plex.proc.returncode == 1
    assert out.count("restarting Plex") == 2
    assert "giving up" in out


def test_recovery_waits_for_stubborn_child(plex):
    plex.start("stubborn")
    plex.wait_for(plex.state / "stubborn_pid")
    plex.wait_for(plex.ui_pid)
    stubborn = int((plex.state / "stubborn_pid").read_text())
    time.sleep(0.3)
    os.kill(int(plex.ui_pid.read_text()), signal.SIGKILL)
    out = plex.output()
    assert plex.proc.returncode == 0
    assert out.count("restarting Plex") == 1
    assert (plex.state / "run2_saw_stubborn").read_text().strip() == "0"
    with pytest.raises(ProcessLookupError):
        os.kill(stubborn, 0)


def test_stop_waits_for_stubborn_child(plex):
    plex.start("stubborn")
    plex.wait_for(plex.state / "stubborn_pid")
    plex.wait_for(plex.ui_pid)
    stubborn = int((plex.state / "stubborn_pid").read_text())
    plex.proc.send_signal(signal.SIGTERM)
    out = plex.output()
    assert plex.proc.returncode == 143
    assert "restarting Plex" not in out
    with pytest.raises(ProcessLookupError):
        os.kill(stubborn, 0)
    assert (plex.state / "count").read_text().strip() == "1"


def test_sigterm_production_poll_finishes_under_two_seconds(plex):
    plex.start("sigterm", poll="5")
    plex.wait_for(plex.ui_pid)
    started = time.monotonic()
    plex.proc.send_signal(signal.SIGTERM)
    out = plex.output()
    elapsed = time.monotonic() - started
    assert plex.proc.returncode == 143
    assert elapsed < 2
    assert "restarting Plex" not in out


def test_normal_exit_production_poll_returns_quickly(plex):
    plex.start("exit", exit_code=7, poll="5")
    started = time.monotonic()
    out = plex.output()
    elapsed = time.monotonic() - started
    assert plex.proc.returncode == 7
    assert elapsed < 2
    assert "restarting Plex" not in out


SAMPLE = "# This is a sample mpv.conf file."


def options(text: str) -> list[str]:
    return [line for line in text.splitlines() if line and not line.startswith("#")]


def run_with_conf(plex, text: str | None) -> str:
    if text is not None:
        plex.conf.parent.mkdir(parents=True, exist_ok=True)
        plex.conf.write_text(text)
    plex.start("exit")
    plex.output()
    assert plex.proc.returncode == 0
    return plex.conf.read_text()


@pytest.mark.parametrize("before, added", [
    (None, ["pulse-buffer=500", "audio-buffer=1.0"]),
    (SAMPLE, ["pulse-buffer=500", "audio-buffer=1.0"]),
    ("pulse-buffer = 80\n", ["audio-buffer=1.0"]),
    ("--audio-buffer=0.5\n", ["pulse-buffer=500"]),
    ("#pulse-buffer=500\n", ["audio-buffer=1.0"]),
    ("volume=50\n[loud]\nvolume=90", ["pulse-buffer=500", "audio-buffer=1.0"]),
    ("pulse-buffer=80\naudio-buffer=0.3\n", []),
])
def test_sound_buffers_go_first_and_keep_the_users_lines(plex, before, added):
    after = run_with_conf(plex, before)
    assert after.endswith(before or "")
    assert options(after.removesuffix(before or "")) == added
    assert run_with_conf(plex, None) == after


def test_sound_buffers_keep_the_file_mode(plex):
    plex.conf.parent.mkdir(parents=True)
    plex.conf.write_text(SAMPLE)
    plex.conf.chmod(0o600)
    run_with_conf(plex, None)
    assert plex.conf.stat().st_mode & 0o777 == 0o600
    assert [p.name for p in plex.conf.parent.iterdir()] == ["mpv.conf"]


def test_unwritable_and_symlinked_conf_still_start_plex(plex):
    plex.conf.parent.mkdir(parents=True)
    target = plex.tmp / "mine.conf"
    target.write_text(SAMPLE)
    plex.conf.symlink_to(target)
    assert run_with_conf(plex, None) == SAMPLE
    plex.conf.unlink()
    plex.conf.write_text(SAMPLE)
    plex.conf.parent.chmod(0o500)
    try:
        assert run_with_conf(plex, None) == SAMPLE
    finally:
        plex.conf.parent.chmod(0o700)
    assert (plex.state / "count").read_text().strip() == "2"
