import os
import subprocess
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
START = APP / "image/start.sh"


def run(tmp_path: Path, display: str | None = "x", home: Path | None = None) -> subprocess.CompletedProcess:
    home = home or tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    fake = tmp_path / "app"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "COUCHDOGS_DOPEIPTV_APP": str(fake),
    }
    if display is not None:
        env["DISPLAY"] = display
    return subprocess.run(["bash", str(START)], env=env, capture_output=True, text=True)


def conf(home: Path) -> Path:
    return home / ".config/dopeiptv/dopeiptv.conf"


def test_seeds_tv_mode_updates_and_remote_only_on_first_run(tmp_path: Path):
    home = tmp_path / "home"
    out = run(tmp_path, home=home)
    assert out.returncode == 0, out.stderr
    path = conf(home)
    assert path.read_text() == (
        "[General]\n"
        "tv_mode_start=true\n"
        "phone_remote=false\n"
        "check_updates=false\n"
    )
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700


def test_keeps_the_households_own_settings(tmp_path: Path):
    home = tmp_path / "home"
    path = conf(home)
    path.parent.mkdir(parents=True)
    path.write_text("[General]\ntv_mode_start=false\n")
    out = run(tmp_path, home=home)
    assert out.returncode == 0, out.stderr
    assert path.read_text() == "[General]\ntv_mode_start=false\n"


def test_honours_xdg_config_home(tmp_path: Path):
    home = tmp_path / "home"
    home.mkdir()
    fake = tmp_path / "app"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    xdg = tmp_path / "xdg"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(xdg),
        "DISPLAY": "x",
        "COUCHDOGS_DOPEIPTV_APP": str(fake),
    }
    out = subprocess.run(["bash", str(START)], env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert (xdg / "dopeiptv/dopeiptv.conf").is_file()
    assert not conf(home).exists()


def test_needs_the_screens_x_server(tmp_path: Path):
    home = tmp_path / "home"
    out = run(tmp_path, display=None, home=home)
    assert out.returncode == 1
    assert "DISPLAY is not set" in out.stderr
    assert not conf(home).exists()
