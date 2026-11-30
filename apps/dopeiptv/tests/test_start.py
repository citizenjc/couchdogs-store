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
        "welcome_files_only=true\n"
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


def fake_bin(tmp_path: Path, height: int | None) -> str:
    """A PATH with a fake xwininfo (or none), and an app that prints its scale."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    if height is not None:
        x = bin_dir / "xwininfo"
        x.write_text(f"#!/bin/sh\necho '  Width: 1'\necho '  Height: {height}'\n")
        x.chmod(0o755)
    return f"{bin_dir}:{os.environ['PATH']}"


def scale_for(tmp_path: Path, height: int | None) -> str:
    home = tmp_path / "home"
    home.mkdir(parents=True)
    app = tmp_path / "app"
    app.write_text("#!/bin/sh\necho \"$QT_SCALE_FACTOR\"\n")
    app.chmod(0o755)
    env = {"PATH": fake_bin(tmp_path, height), "HOME": str(home), "DISPLAY": "x",
           "COUCHDOGS_DOPEIPTV_APP": str(app)}
    out = subprocess.run(["bash", str(START)], env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def test_scales_to_the_screen_as_if_1080p(tmp_path: Path):
    assert scale_for(tmp_path, 2160) == "2.00"


def test_scale_stays_1_on_1080p_or_without_xwininfo(tmp_path: Path):
    assert scale_for(tmp_path / "a", 1080) == "1.00"
    assert scale_for(tmp_path / "b", None) == "1.00"


def test_runs_the_fork_source_with_the_venv_python(tmp_path: Path):
    home = tmp_path / "home"
    home.mkdir()
    python = tmp_path / "python"
    python.write_text(
        "#!/bin/sh\n"
        "printf '%s\\n' \"$@\"\n"
        "printf 'LD=%s\\n' \"${LD_LIBRARY_PATH:-}\"\n"
    )
    python.chmod(0o755)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "DISPLAY": "x",
        "COUCHDOGS_DOPEIPTV_PYTHON": str(python),
    }
    out = subprocess.run(
        ["bash", str(START), "--self-check"], env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert lines[0] == "/opt/dopeiptv/dopeiptv.py"
    assert lines[1] == "--self-check"
    assert lines[2].startswith("LD=/opt/dopeiptv-mpv")


def test_app_hook_still_replaces_the_whole_launch(tmp_path: Path):
    home = tmp_path / "home"
    home.mkdir()
    python = tmp_path / "python"
    python.write_text("#!/bin/sh\necho python ran\n")
    python.chmod(0o755)
    app = tmp_path / "app"
    app.write_text("#!/bin/sh\nprintf 'app %s\\n' \"$*\"\n")
    app.chmod(0o755)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "DISPLAY": "x",
        "COUCHDOGS_DOPEIPTV_PYTHON": str(python),
        "COUCHDOGS_DOPEIPTV_APP": str(app),
    }
    out = subprocess.run(
        ["bash", str(START), "one", "two"], env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout == "app one two\n"
