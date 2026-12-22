#!/usr/bin/env bash
# Experiment: can SunPad's translator (DolRecomp / ModernGekko) handle the four
# programs on Sonic Gems Collection? Logs only; nothing generated is published.
set -uxo pipefail
ISO="${1:?usage: gems_translate.sh game.iso}"
OUT="$PWD/out"; mkdir -p "$OUT"
exec > >(tee "$OUT/full-log.txt") 2>&1

brew list ninja >/dev/null 2>&1 || brew install ninja
brew list pkg-config >/dev/null 2>&1 || brew install pkgconf

git clone --depth 1 --branch v0.3.1 https://github.com/chrissotraidis/sunpad.git /tmp/sunpad
cd /tmp/sunpad
./scripts/bootstrap-dependencies.sh 2>&1 | tail -n 40 || { echo "BOOTSTRAP FAILED"; exit 1; }

MG="$PWD/ref/ModernGekko"
BUILD="$MG/build-desktop-tools-public"
cmake -S "$MG" -B "$BUILD" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 \
  -DHAVE_PIPE2=OFF -DUSE_SYSTEM_LIBS=OFF -DENABLE_VULKAN=OFF \
  -DENABLE_QT=OFF -DENABLE_TESTS=OFF -DUSE_DISCORD_PRESENCE=OFF \
  -DUSE_MGBA=OFF -DUSE_RETRO_ACHIEVEMENTS=OFF -DENABLE_AUTOUPDATE=OFF \
  -DENABLE_ANALYTICS=OFF -DUSE_UPNP=OFF || { echo "CMAKE CONFIGURE FAILED"; exit 1; }
cmake --build "$BUILD" --target moderngekko-port moderngekko-run -j"$(sysctl -n hw.ncpu)" \
  || { echo "TOOL BUILD FAILED"; exit 1; }
ls -l "$BUILD" | head -n 60
"$BUILD/dolrecomp" --help || true
"$BUILD/moderngekko-port" --help || true
"$BUILD/moderngekko-port" build --help || true

echo "=== EXTRACT DISC ==="
"$BUILD/dolrecomp" extract "$ISO" /tmp/gems || { echo "EXTRACT FAILED"; exit 1; }
find /tmp/gems -maxdepth 2 | head -n 80
ls -l /tmp/gems/sys /tmp/gems/files/*.dol 2>/dev/null | tee "$OUT/dol-list.txt"

# Translate each program on its own: build a copy of the tree whose main.dol is that program.
for NAME in main soniccd sonicr stf; do
  echo "=== TRANSLATE $NAME ==="
  D="/tmp/gems-$NAME"
  rm -rf "$D"; mkdir -p "$D"
  cp -R /tmp/gems/sys "$D/sys"
  ln -s /tmp/gems/files "$D/files"
  if [ "$NAME" != main ]; then cp "/tmp/gems/files/$NAME.dol" "$D/sys/main.dol"; fi
  START=$(date +%s)
  "$BUILD/moderngekko-port" build "$D" --backend c --toolchain auto --opt-level 0 \
    --output "/tmp/modules-$NAME" > "$OUT/translate-$NAME.txt" 2>&1
  echo "exit=$? seconds=$(( $(date +%s) - START ))" | tee -a "$OUT/summary.txt"
  tail -n 40 "$OUT/translate-$NAME.txt"
  find "/tmp/modules-$NAME" -maxdepth 4 -type f -size +0 2>/dev/null | head -n 20 | tee -a "$OUT/summary.txt"
  du -sh "/tmp/modules-$NAME" 2>/dev/null | tee -a "$OUT/summary.txt"
done
echo DONE
