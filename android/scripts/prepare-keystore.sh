#!/usr/bin/env bash
# Make sure the release APK can be signed, and that every build is signed with
# the *same* key — otherwise Android refuses to install an update over the
# previous APK.
#
# Order of preference:
#   1. ANDROID_KEYSTORE_BASE64 secret (a keystore you own, e.g. for the Play Store)
#   2. a keystore restored from the CI cache
#   3. a freshly generated one (cached on the next run so it stays stable)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
KS_DIR="$ROOT/android/keystore"
KS="$KS_DIR/release.keystore"
PROPS="$KS_DIR/keystore.properties"

mkdir -p "$KS_DIR"

if [ -n "${ANDROID_KEYSTORE_BASE64:-}" ]; then
  echo "Using the keystore from ANDROID_KEYSTORE_BASE64"
  printf '%s' "$ANDROID_KEYSTORE_BASE64" | base64 -d > "$KS"
  chmod 600 "$KS"
  cat > "$PROPS" <<EOF
storeFile=../keystore/release.keystore
storePassword=${ANDROID_KEYSTORE_PASSWORD:-chesslens}
keyAlias=${ANDROID_KEY_ALIAS:-chesslens}
keyPassword=${ANDROID_KEY_PASSWORD:-${ANDROID_KEYSTORE_PASSWORD:-chesslens}}
EOF
  chmod 600 "$PROPS"
  exit 0
fi

if [ -f "$KS" ] && [ -f "$PROPS" ]; then
  echo "Reusing the cached release keystore"
  exit 0
fi

echo "Generating a release keystore"
STORE_PASS="$(openssl rand -hex 16)"
KEY_PASS="$STORE_PASS"
ALIAS="${ANDROID_KEY_ALIAS:-chesslens}"

keytool -genkeypair \
  -keystore "$KS" \
  -storetype PKCS12 \
  -alias "$ALIAS" \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -storepass "$STORE_PASS" \
  -keypass "$KEY_PASS" \
  -dname "CN=ChessLens, OU=Android, O=ChessLens, L=, S=, C=US"

cat > "$PROPS" <<EOF
storeFile=../keystore/release.keystore
storePassword=$STORE_PASS
keyAlias=$ALIAS
keyPassword=$KEY_PASS
EOF
chmod 600 "$KS" "$PROPS"
echo "Keystore ready at android/keystore/"
