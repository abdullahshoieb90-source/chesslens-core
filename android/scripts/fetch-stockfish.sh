#!/usr/bin/env bash
# Fetch the official Stockfish Android binary and place it in jniLibs.
#
# Android only lets an app execute files from its native library directory, and
# everything there must be named lib*.so — so the engine is packaged as
# libstockfish.so and discovered by name at runtime.
#
# Usage: fetch-stockfish.sh <output-path>
#   STOCKFISH_VERSION=16.1   engine release (see the case below)
#   STOCKFISH_TAG / STOCKFISH_ASSET override the release tag and asset name.
set -euo pipefail

OUT="${1:-android/app/src/main/jniLibs/arm64-v8a/libstockfish.so}"
VERSION="${STOCKFISH_VERSION:-16.1}"

case "$VERSION" in
  16.1) TAG="sf_16.1"; ASSET="stockfish-android-armv8.tar" ;;
  17)   TAG="sf_17";   ASSET="stockfish-android-arm64-universal.tar.gz" ;;
  18)   TAG="sf_18";   ASSET="stockfish-android-armv8.tar" ;;
  *)    TAG="sf_${VERSION}"; ASSET="stockfish-android-arm64-universal.tar.gz" ;;
esac
TAG="${STOCKFISH_TAG:-$TAG}"
ASSET="${STOCKFISH_ASSET:-$ASSET}"
URL="https://github.com/official-stockfish/Stockfish/releases/download/${TAG}/${ASSET}"

echo "Downloading Stockfish ${VERSION} for Android arm64"
echo "  ${URL}"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

curl -fSL --retry 3 --retry-delay 2 -o "$TMP/engine.tar" "$URL"
tar -xf "$TMP/engine.tar" -C "$TMP"

BIN="$(find "$TMP" -type f -name 'stockfish*' \
        ! -name '*.md' ! -name '*.txt' ! -name '*.html' \
        ! -name 'engine.tar' | head -n 1)"
if [ -z "$BIN" ]; then
  echo "error: no stockfish binary inside ${ASSET}" >&2
  exit 1
fi

mkdir -p "$(dirname "$OUT")"
cp "$BIN" "$OUT"
chmod 755 "$OUT"

echo "Installed $(du -h "$OUT" | cut -f1) -> $OUT"
