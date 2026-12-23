#!/usr/bin/env python3
"""Build and flash the firmware the way the GitHub Actions workflow of ZMK does."""

import argparse
import glob
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = ROOT / ".workspace"
BUILD = ROOT / "build"
MATRIX = ROOT / "build.yaml"
UF2_VOLUMES = ("/run/media/*/XIAO*", "/media/*/XIAO*", "/Volumes/XIAO*")
BOOTLOADER_DEVICE = Path("/dev/disk/by-label/XIAO-SENSE")
BOOTLOADER_TIMEOUT = 60.0
BOOTLOADER_POLL_INTERVAL = 0.5


def run(command: list[str], cwd: Path = ROOT) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def entries() -> dict[str, dict]:
    include = yaml.safe_load(MATRIX.read_text())["include"]
    return {e.get("artifact-name") or f"{e['shield']}-{e['board']}-zmk": e for e in include}


def sync_config() -> None:
    target = WORKSPACE / "config"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(ROOT / "config", target)


def setup() -> None:
    sync_config()
    if not (WORKSPACE / ".west").exists():
        run(["west", "init", "-l", str(WORKSPACE / "config")], WORKSPACE)
    run(["west", "update", "--fetch-opt=--filter=tree:0"], WORKSPACE)
    run(["west", "zephyr-export"], WORKSPACE)


def build(name: str) -> Path:
    entry = entries()[name]
    sync_config()
    build_dir = BUILD / name
    config = WORKSPACE / "config"
    command = ["west", "build", "-s", "zmk/app", "-d", str(build_dir), "-b", entry["board"]]
    for snippet in entry.get("snippet", "").split():
        command += ["-S", snippet]
    command += ["--", f"-DZMK_CONFIG={config}", f"-DSHIELD={entry['shield']}", f"-DZMK_EXTRA_MODULES={ROOT}"]
    command += entry.get("cmake-args", "").split()
    run(command, WORKSPACE)
    artifact = BUILD / f"{name}.uf2"
    shutil.copy(build_dir / "zephyr" / "zmk.uf2", artifact)
    print(f"-> {artifact}")
    return artifact


def mounted_volume() -> str | None:
    volumes = [v for pattern in UF2_VOLUMES for v in glob.glob(pattern)]
    return volumes[0] if volumes else None


def mount_bootloader() -> str | None:
    if not BOOTLOADER_DEVICE.exists():
        return None
    if not shutil.which("udisksctl"):
        sys.exit(f"{BOOTLOADER_DEVICE} is not mounted and udisksctl is missing: mount it by hand")
    subprocess.run(["udisksctl", "mount", "-b", str(BOOTLOADER_DEVICE.resolve())])
    volume = mounted_volume()
    if not volume:
        sys.exit(f"could not mount {BOOTLOADER_DEVICE}")
    return volume


def wait_for_bootloader(timeout: float = BOOTLOADER_TIMEOUT, interval: float = BOOTLOADER_POLL_INTERVAL) -> str:
    deadline = time.monotonic() + timeout
    announced = False
    while True:
        volume = mounted_volume() or mount_bootloader()
        if volume:
            return volume
        if time.monotonic() >= deadline:
            sys.exit(f"no XIAO bootloader found after {timeout:.0f} s")
        if not announced:
            print("XIAO bootloader not found: double-tap the reset button, waiting for the drive ...", flush=True)
            announced = True
        time.sleep(interval)


def flash(name: str) -> None:
    artifact = BUILD / f"{name}.uf2"
    if not artifact.exists():
        sys.exit(f"{artifact} does not exist, run the build first")
    volume = wait_for_bootloader()
    try:
        shutil.copy(artifact, volume)
    except OSError:
        if Path(volume).exists():
            raise
    print(f"copied {artifact.name} to {volume}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup")
    sub.add_parser("sync", help="copy config/ into the workspace, as the build does")
    build_parser = sub.add_parser("build")
    build_parser.add_argument("names", nargs="*", help="artifact names, default: every entry of build.yaml")
    flash_parser = sub.add_parser("flash")
    flash_parser.add_argument("name")
    args = parser.parse_args()
    if args.command == "setup":
        setup()
    elif args.command == "sync":
        sync_config()
    elif args.command == "build":
        for name in args.names or entries():
            build(name)
    else:
        flash(args.name)


if __name__ == "__main__":
    main()
