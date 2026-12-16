#!/bin/sh
# Manifest equality/negative tests for Phase 1 inv-repro.  Writes results to stdout (tee to log).
set -eu
ROOT=/Users/sein/.hermes/cache/scratch/phase1/inv-repro
CM="$ROOT/ref/content-manifest.py"
KERNEL_SRC=/Users/sein/Code/darwin-micro/.worktrees/darwin-micro-work-vz/xnu/BUILD/obj/DEVELOPMENT_ARM64_VZGENERIC/kernel.development.vzgeneric
PHASE0=/Users/sein/.hermes/cache/scratch/phase0/e00-b1
W="$ROOT/work/manifest-tests"
rm -rf "$W"
mkdir -p "$W/treeA" "$W/treeB" "$W/kernelA" "$W/kernelB" "$W/efiA/EFI/BOOT" "$W/efiB/EFI/BOOT"

# Two fresh copies of the root tree.
cp -Rp /Users/sein/.hermes/cache/scratch/phase0/shared/root-tree/. "$W/treeA/"
cp -Rp /Users/sein/.hermes/cache/scratch/phase0/shared/root-tree/. "$W/treeB/"
echo "== tree copies =="
A=$(python3 "$CM" tree "$W/treeA"); B=$(python3 "$CM" tree "$W/treeB")
echo "$A"; echo "$B"
[ "$(printf '%s\n' "$A" | python3 -c 'import sys,json;print(json.load(sys.stdin)["digest"])')" = "$(printf '%s\n' "$B" | python3 -c 'import sys,json;print(json.load(sys.stdin)["digest"])')" ] && echo TREE_DIGEST_EQUAL

# Volatile metadata ignored: change mtimes and compare again.
find "$W/treeB" -exec touch -t 200001010000 {} +
B2=$(python3 "$CM" tree "$W/treeB")
echo "tree after mtime change: $B2"
[ "$(printf '%s\n' "$A" | python3 -c 'import sys,json;print(json.load(sys.stdin)["digest"])')" = "$(printf '%s\n' "$B2" | python3 -c 'import sys,json;print(json.load(sys.stdin)["digest"])')" ] && echo TREE_MTIME_IGNORED

# Sensitivity: content, mode, symlink target changes must change the digest.
CFILE=$(find "$W/treeA" -type f | head -1 | sed "s#$W/treeA/##")
printf 'X' >> "$W/treeB/$CFILE"
B3=$(python3 "$CM" tree "$W/treeB")
[ "$(printf '%s\n' "$A" | python3 -c 'import sys,json;print(json.load(sys.stdin)["digest"])')" != "$(printf '%s\n' "$B3" | python3 -c 'import sys,json;print(json.load(sys.stdin)["digest"])')" ] && echo TREE_CONTENT_SENSITIVE

# Kernel raw and Mach-O-normalized across two fresh copies.
cp -p "$KERNEL_SRC" "$W/kernelA/kernel"
cp -p "$KERNEL_SRC" "$W/kernelB/kernel"
echo "== kernel =="
KA=$(python3 "$CM" file "$W/kernelA/kernel" --normalize none)
KB=$(python3 "$CM" file "$W/kernelB/kernel" --normalize none)
KAN=$(python3 "$CM" file "$W/kernelA/kernel" --normalize macho)
KBN=$(python3 "$CM" file "$W/kernelB/kernel" --normalize macho)
echo "raw A: $KA"; echo "raw B: $KB"; echo "macho A: $KAN"; echo "macho B: $KBN"

# EFI directory manifests from fresh1/fresh2 built payloads.
cp -p "$ROOT/work/fresh1/BOOTAA64.EFI" "$W/efiA/EFI/BOOT/BOOTAA64.EFI"
cp -p "$ROOT/work/fresh1/kernel.development.vzgeneric" "$W/efiA/EFI/BOOT/KERNEL.MACHO"
cp -p "$ROOT/work/fresh1/root.hfs" "$W/efiA/EFI/BOOT/ROOT.HFS"
cp -p "$ROOT/work/fresh2/BOOTAA64.EFI" "$W/efiB/EFI/BOOT/BOOTAA64.EFI"
cp -p "$ROOT/work/fresh2/kernel.development.vzgeneric" "$W/efiB/EFI/BOOT/KERNEL.MACHO"
cp -p "$ROOT/work/fresh2/root.hfs" "$W/efiB/EFI/BOOT/ROOT.HFS"
echo "== efi =="
EA=$(python3 "$CM" efi "$W/efiA"); EB=$(python3 "$CM" efi "$W/efiB")
echo "$EA"; echo "$EB"

# HFS root manifests across the two original B1 builds and fresh deterministic builds.
echo "== hfs =="
for p in "$PHASE0/build1/root.hfs" "$PHASE0/build2/root.hfs" "$ROOT/work/fresh1/root.hfs" "$ROOT/work/fresh2/root.hfs"; do
  printf '%s  ' "$p"; python3 "$CM" hfs "$p"
done

# ESP manifests across original B1 builds and deterministic builds.
echo "== esp =="
for p in "$PHASE0/build1/esp.img" "$PHASE0/build2/esp.img" "$ROOT/work/fresh1/esp.py.img" "$ROOT/work/fresh2/esp.py.img"; do
  printf '%s  ' "$p"; python3 "$CM" esp "$p"
done

# Loader PE-normalized across fresh builds (and original B1).
echo "== loader/pe =="
for p in "$PHASE0/inputs/esp1/EFI/BOOT/BOOTAA64.EFI" "$PHASE0/inputs/esp2/EFI/BOOT/BOOTAA64.EFI" "$ROOT/work/fresh1/BOOTAA64.EFI" "$ROOT/work/fresh2/BOOTAA64.EFI"; do
  printf '%s  ' "$p"; python3 "$CM" file "$p" --normalize pe-coff
done
