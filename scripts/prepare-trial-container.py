#!/usr/bin/env python3
"""Stage an isolated trial copy of the installed Apple Container 1.7.1 runtime.

Stock binaries are copied out of /opt/homebrew, never modified in place. Their
service-namespace string literals are renamed to com.apple.containex.* so the
trial apiserver/plugins/CLI can coexist with the installed com.apple.container.*
services on the same user account. The trial runtime plugin is Darwin/mu's own
darwin-mu-runtime binary, with only its Mach-service label literal renamed.

This is a test harness for the integrated CLI E2E experiment; it does not
modify the installed runtime, and all trial state lives under the target root.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

STOCK = Path("/opt/homebrew/Cellar/container/1.7.1_3")
RELEASE = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = Path.home() / ".hermes/cache/scratch/darwin-mu-e2e"

# Same-length string replacements: stock container -> containex.
CONTAINER_PAIRS = [
    (b"com.apple.container\x00", b"com.apple.containex\x00"),
    (b"com.apple.container.\x00", b"com.apple.containex.\x00"),
    (b"com.apple.container.apiserver\x00", b"com.apple.containex.apiserver\x00"),
    (b"com.apple.container.runtime.\x00", b"com.apple.containex.runtime.\x00"),
    (b"com.apple.container.network.\x00", b"com.apple.containex.network.\x00"),
    (b"com.apple.container.core.container-core-images\x00", b"com.apple.containex.core.container-core-images\x00"),
    (b"com.apple.container.core.machine-apiserver\x00", b"com.apple.containex.core.machine-apiserver\x00"),
    (b"com.apple.container.core.container-core-clusters\x00", b"com.apple.containex.core.container-core-clusters\x00"),
]

PLUGIN_PAIRS = [
    (b"com.apple.container.runtime.darwin-mu-runtime.\x00", b"com.apple.containex.runtime.darwin-mu-runtime.\x00"),
]


def patch(src: Path, dst: Path, pairs, require_all=False):
    data = src.read_bytes()
    for old, new in pairs:
        count = data.count(old)
        if count == 0:
            if require_all:
                raise SystemExit(f"required literal missing in {src.name}: {old!r}")
            continue
        if len(old) != len(new):
            raise SystemExit(f"replacement length mismatch for {old!r}")
        data = data.replace(old, new)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    dst.chmod(0o755)
    ent = subprocess.run(["codesign", "-d", "--entitlements", ":-", str(src)],
                         capture_output=True)
    if b"<dict" in ent.stdout and b"<key>" in ent.stdout:
        with tempfile.NamedTemporaryFile(suffix=".plist", delete=False) as fh:
            fh.write(ent.stdout)
            ent_path = fh.name
        try:
            subprocess.run(["codesign", "--force", "--sign", "-", "--entitlements", ent_path, str(dst)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        finally:
            Path(ent_path).unlink(missing_ok=True)
    else:
        subprocess.run(["codesign", "--force", "--sign", "-", str(dst)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def stage_plugin(root: Path):
    plugin_src = RELEASE / "experiments/apple-container-runtime/darwin-mu-runtime"
    dest = root / "libexec/container-plugins/darwin-mu-runtime"
    (dest / "bin").mkdir(parents=True, exist_ok=True)
    shutil.copy2(plugin_src / "config.toml", dest / "config.toml")
    patch(plugin_src / "bin/darwin-mu-runtime", dest / "bin/darwin-mu-runtime", PLUGIN_PAIRS)
    # The runtime plugin resolves build/ and host/ relative to its install root.
    for name in ("build", "host"):
        link = root / name
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(RELEASE / name)


def stage_plugin_dir(root: Path, name: str, binary: str, require_all=False):
    src = STOCK / "libexec/container/plugins" / name
    dst = root / "libexec/container/plugins" / name
    shutil.copytree(src, dst, dirs_exist_ok=True, symlinks=True)
    patch(src / "bin" / binary, dst / "bin" / binary, CONTAINER_PAIRS, require_all=require_all)


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ROOT
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    app = root / "app"
    app.mkdir()
    (root / "bin").mkdir()

    patch(STOCK / "bin/container", root / "bin/container", CONTAINER_PAIRS)
    patch(STOCK / "bin/container-apiserver", root / "bin/container-apiserver", CONTAINER_PAIRS)
    stage_plugin(root)
    stage_plugin_dir(root, "container-core-images", "container-core-images")
    stage_plugin_dir(root, "machine-apiserver", "machine-apiserver")
    stage_plugin_dir(root, "container-core-clusters", "container-core-clusters")
    stage_plugin_dir(root, "container-network-vmnet", "container-network-vmnet")
    # Keep a small real kernel present so system start does not prompt to fetch one.
    src_kernels = Path.home() / "Library/Application Support/com.apple.container/kernels"
    if src_kernels.is_dir():
        shutil.copytree(src_kernels, app / "kernels", symlinks=True)
    print(root)


if __name__ == "__main__":
    main()
