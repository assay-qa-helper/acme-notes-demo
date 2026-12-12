#!/bin/sh
# Build "Acme Notes Sender.app" next to this script (Swift from Xcode or the Command Line Tools; no Xcode project).
set -e
cd "$(dirname "$0")"
APP="Acme Notes Sender.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"
swiftc -parse-as-library -O -o "$APP/Contents/MacOS/AcmeNotesSender" AcmeNotesSender.swift
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleIdentifier</key><string>test.acme.notes.sender</string>
  <key>CFBundleName</key><string>Acme Notes Sender</string>
  <key>CFBundleExecutable</key><string>AcmeNotesSender</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>NSAppTransportSecurity</key>
  <dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict>
</plist>
PLIST
codesign --force --sign - "$APP" >/dev/null 2>&1 || true  # ad-hoc, so macOS runs it locally
echo "built $(pwd)/$APP"
