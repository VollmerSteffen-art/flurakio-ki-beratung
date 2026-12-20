#!/bin/bash
# Downloads the official standalone Python builds (python-build-standalone by Astral) for
# Apple Silicon and Intel, checks the SHA-256 checksums and unpacks them to vendor/python/<arch>.
# Run once before ./scripts/build_app.sh. Python is under the PSF License, see THIRD_PARTY_NOTICES.md.
set -euo pipefail
cd "$(dirname "$0")/.."

RELEASE="20261215"
VERSION="3.13.18"
SHA_ARM="d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8"
SHA_X86="f42a1c210e73a27dcbecb5bafc0ef6733b5d9f2606c73fc714ecef3e3428cfc0"
BASE="https://github.com/astral-sh/python-build-standalone/releases/download/$RELEASE"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fetch() { # $1 = target triple, $2 = folder name, $3 = expected sha256
    local file="cpython-$VERSION+$RELEASE-$1-install_only_stripped.tar.gz"
    echo "Lade $file ..."
    curl -fL --silent --show-error -o "$TMP/$file" "$BASE/$file"
    echo "$3  $TMP/$file" | shasum -a 256 -c - >/dev/null || { echo "Prüfsumme falsch: $file"; exit 1; }
    rm -rf "vendor/python/$2"; mkdir -p "vendor/python/$2"
    tar -xzf "$TMP/$file" -C "vendor/python/$2" --strip-components 1
}

fetch aarch64-apple-darwin arm64  "$SHA_ARM"
fetch x86_64-apple-darwin  x86_64 "$SHA_X86"
echo "Fertig: $(vendor/python/arm64/bin/python3 --version 2>/dev/null || echo 'Python') in vendor/python"
