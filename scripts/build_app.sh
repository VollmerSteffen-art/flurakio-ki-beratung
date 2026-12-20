#!/bin/bash
# Builds build/Flurakio KI-Beratung.app (Apple Silicon + Intel).
# Needs: Xcode (free in the Mac App Store) and vendor/python (./scripts/fetch_python.sh).
set -euo pipefail
cd "$(dirname "$0")/.."

[ -x vendor/python/arm64/bin/python3 ] && [ -x vendor/python/x86_64/bin/python3 ] \
    || { echo "vendor/python fehlt. Zuerst ausführen: ./scripts/fetch_python.sh"; exit 1; }
if [ -z "${DEVELOPER_DIR:-}" ] && [ -d /Applications/Xcode.app ]; then
    export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
fi

APP="build/Flurakio KI-Beratung.app"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

echo "Übersetze Fenster ..."
xcrun swiftc -O -target arm64-apple-macos13.0  mac/main.swift -o "$TMP/a"
xcrun swiftc -O -target x86_64-apple-macos13.0 mac/main.swift -o "$TMP/x"
lipo -create "$TMP/a" "$TMP/x" -output "$APP/Contents/MacOS/FlurakioKIBeratung"

rsync -a --exclude .DS_Store web/ "$APP/Contents/Resources/web/"
rsync -a --exclude __pycache__ --exclude .DS_Store belege/ "$APP/Contents/Resources/belege/"

echo "Kopiere Python ..."
rsync -a vendor/python/ "$APP/Contents/Resources/python/"
for a in arm64 x86_64; do
    base="$APP/Contents/Resources/python/$a"; lib="$base/lib/python3.13"
    rm -rf "$lib/test" "$lib/idlelib" "$lib/tkinter" "$lib/turtledemo" "$lib/ensurepip"
    rm -rf "$base"/lib/itcl* "$base"/lib/libtcl* "$base"/lib/tcl* "$base"/lib/thread* "$base"/include "$base"/share
    rm -f "$lib"/lib-dynload/_tkinter*.so
    find "$base" -name "__pycache__" -type d -prune -exec rm -rf {} +
done

cp Resources/Info.plist "$APP/Contents/Info.plist"
cp Resources/AppIcon.icns "$APP/Contents/Resources/AppIcon.icns"
cp LICENSE THIRD_PARTY_NOTICES.md "$APP/Contents/Resources/"

# Ad-hoc signature (no paid Apple account): macOS asks once before the first start, see README
find "$APP/Contents/Resources" -type f \( -perm +111 -o -name "*.dylib" -o -name "*.so" \) -print0 \
    | xargs -0 -n 50 codesign --force --sign - 2>/dev/null || true
codesign --force --sign - "$APP"
codesign --verify --strict "$APP"
echo "Fertig: $APP (Version $(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' Resources/Info.plist))"
