#!/usr/bin/env zsh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.manoftechllc.catalog-sync.plist"
PY_BIN="$(command -v python3)"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.manoftechllc.catalog-sync</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/arch</string>
    <string>-arm64</string>
    <string>${PY_BIN}</string>
    <string>${REPO_DIR}/scripts/sync_and_publish.py</string>
  </array>
  <key>WatchPaths</key>
  <array>
    <string>${HOME}/Desktop/A Follower of Christ/Publishing_Pipelines</string>
    <string>${HOME}/Desktop/A Follower of Christ/Publishing_Pipelines/automation_state/product_channel_catalog.csv</string>
    <string>${HOME}/Documents/3-D Printed Items/3d_print_shop/catalog/products.json</string>
  </array>
  <key>StartInterval</key>
  <integer>3600</integer>
  <key>StandardOutPath</key>
  <string>${HOME}/Library/Logs/manoftechllc-catalog-sync.log</string>
  <key>StandardErrorPath</key>
  <string>${HOME}/Library/Logs/manoftechllc-catalog-sync.log</string>
</dict>
</plist>
EOF

launchctl unload "$PLIST" >/dev/null 2>&1 || true
launchctl load "$PLIST"
echo "Installed auto-sync LaunchAgent: $PLIST"
