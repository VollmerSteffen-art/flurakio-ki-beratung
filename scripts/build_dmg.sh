#!/bin/bash
# Packs the app into build/Flurakio-KI-Beratung.dmg – the file people download.
# The name stays the same for every version, so the website link never has to change.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d "build/Flurakio KI-Beratung.app" ] || ./scripts/build_app.sh
STAGE="$(mktemp -d)"; trap 'rm -rf "$STAGE"' EXIT
cp -R "build/Flurakio KI-Beratung.app" "$STAGE/"
ln -s /Applications "$STAGE/Programme"
rm -f build/Flurakio-KI-Beratung.dmg
hdiutil create -volname "Flurakio KI-Beratung" -srcfolder "$STAGE" -ov -format UDZO build/Flurakio-KI-Beratung.dmg >/dev/null
echo "Fertig: build/Flurakio-KI-Beratung.dmg"
shasum -a 256 build/Flurakio-KI-Beratung.dmg
