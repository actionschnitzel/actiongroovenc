#!/usr/bin/env python3
"""Build a relocatable release archive using universal Python wheels."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 packaging/build-portable.py OUTPUT_DIR")

    source = Path(__file__).resolve().parent.parent
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="actiongroovenc-portable-") as tmp:
        tmp = Path(tmp)
        build = tmp / "build"
        bundle = tmp / "actiongroovenc"
        run("meson", "setup", str(build), str(source), "--prefix=/usr")
        run("meson", "compile", "-C", str(build))
        run("meson", "install", "-C", str(build), "--destdir", str(bundle))
        run("glib-compile-schemas", str(bundle / "usr/share/glib-2.0/schemas"))
        run(
            sys.executable, "-m", "pip", "install",
            "--target", str(bundle / "python"),
            "--require-hashes", "--only-binary=:all:", "--no-compile",
            "--ignore-installed",
            "--platform", "any", "--implementation", "py",
            "--python-version", "3.14", "--abi", "none",
            "-r", str(source / "packaging/portable-requirements.txt"),
        )
        launcher = bundle / "actiongroovenc"
        shutil.copyfile(source / "packaging/portable-launcher.sh", launcher)
        launcher.chmod(0o755)
        info = subprocess.check_output(
            ["meson", "introspect", "--projectinfo", str(build)], text=True
        )
        version = json.loads(info)["version"]
        archive = output / f"actiongroovenc-{version}-linux-any.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(bundle, arcname="actiongroovenc")
        print(f"Created {archive}", flush=True)


if __name__ == "__main__":
    main()
