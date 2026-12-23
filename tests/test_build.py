import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build


class Device:
    def __init__(self, present: bool):
        self.present = present

    def exists(self) -> bool:
        return self.present

    def resolve(self) -> Path:
        return Path("/dev/sda")

    def __str__(self) -> str:
        return "/dev/disk/by-label/XIAO-SENSE"


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(build.time, "sleep", lambda _: None)


def test_mounted_volume_is_used_without_mounting(monkeypatch):
    monkeypatch.setattr(build, "mounted_volume", lambda: "/run/media/u/XIAO-SENSE")
    monkeypatch.setattr(build, "mount_bootloader", lambda: pytest.fail("must not mount"))
    assert build.wait_for_bootloader() == "/run/media/u/XIAO-SENSE"


def test_unmounted_device_is_mounted(monkeypatch):
    calls = []
    mounted = []
    monkeypatch.setattr(build, "BOOTLOADER_DEVICE", Device(True))
    monkeypatch.setattr(build, "mounted_volume", lambda: mounted[0] if mounted else None)
    monkeypatch.setattr(build.shutil, "which", lambda _: "/bin/udisksctl")

    def fake_run(command, **_):
        calls.append(command)
        mounted.append("/run/media/u/XIAO-SENSE")
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(build.subprocess, "run", fake_run)
    assert build.wait_for_bootloader() == "/run/media/u/XIAO-SENSE"
    assert calls == [["udisksctl", "mount", "-b", "/dev/sda"]]


def test_failed_mount_exits(monkeypatch):
    monkeypatch.setattr(build, "BOOTLOADER_DEVICE", Device(True))
    monkeypatch.setattr(build, "mounted_volume", lambda: None)
    monkeypatch.setattr(build.shutil, "which", lambda _: "/bin/udisksctl")
    monkeypatch.setattr(build.subprocess, "run", lambda *a, **k: None)
    with pytest.raises(SystemExit):
        build.wait_for_bootloader()


def test_waits_and_tells_the_user_to_enter_the_bootloader(monkeypatch, no_sleep, capsys):
    polls = iter([None, None, "/run/media/u/XIAO-SENSE"])
    monkeypatch.setattr(build, "mounted_volume", lambda: next(polls))
    monkeypatch.setattr(build, "BOOTLOADER_DEVICE", Device(False))
    assert build.wait_for_bootloader() == "/run/media/u/XIAO-SENSE"
    assert capsys.readouterr().out.count("double-tap the reset button") == 1


def test_gives_up_after_the_timeout(monkeypatch, no_sleep):
    monkeypatch.setattr(build, "mounted_volume", lambda: None)
    monkeypatch.setattr(build, "BOOTLOADER_DEVICE", Device(False))
    with pytest.raises(SystemExit):
        build.wait_for_bootloader(timeout=0)


def test_flash_requires_the_artifact(monkeypatch, tmp_path):
    monkeypatch.setattr(build, "BUILD", tmp_path)
    with pytest.raises(SystemExit):
        build.flash("missing")


def test_flash_copies_the_artifact(monkeypatch, tmp_path):
    volume = tmp_path / "XIAO-SENSE"
    volume.mkdir()
    (tmp_path / "fw.uf2").write_text("firmware")
    monkeypatch.setattr(build, "BUILD", tmp_path)
    monkeypatch.setattr(build, "wait_for_bootloader", lambda: str(volume))
    build.flash("fw")
    assert (volume / "fw.uf2").read_text() == "firmware"


def test_flash_accepts_a_volume_that_vanishes_after_the_copy(monkeypatch, tmp_path):
    (tmp_path / "fw.uf2").write_text("firmware")
    monkeypatch.setattr(build, "BUILD", tmp_path)
    monkeypatch.setattr(build, "wait_for_bootloader", lambda: str(tmp_path / "gone"))

    def vanishing_copy(*_):
        raise OSError("device gone")

    monkeypatch.setattr(build.shutil, "copy", vanishing_copy)
    build.flash("fw")


def test_every_snippet_gets_its_own_flag(monkeypatch, tmp_path):
    commands = []
    monkeypatch.setattr(build, "BUILD", tmp_path)
    monkeypatch.setattr(build, "sync_config", lambda: None)
    monkeypatch.setattr(build, "run", lambda command, cwd=build.ROOT: commands.append(command))
    monkeypatch.setattr(build.shutil, "copy", lambda *_: None)
    monkeypatch.setattr(
        build, "entries", lambda: {"fw": {"board": "b", "shield": "s", "snippet": "one two"}}
    )
    build.build("fw")
    command = commands[0]
    assert [command[i + 1] for i, arg in enumerate(command) if arg == "-S"] == ["one", "two"]
