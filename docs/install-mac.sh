#!/bin/bash
# On a Mac: docs/install-mac.sh <bleet>
# Puts the program into ~/.local/bin and lets launchd start it at login, and again whenever it ends.
# It writes to ~/Library/Logs/bleet.log. The list of machines has to be there first: see the README.
# To undo it: docs/install-mac.sh --remove
set -eu
label=dev.bleet.serve
plist=~/Library/LaunchAgents/$label.plist
[ "$(uname)" = Darwin ] && [ $# = 1 ] || { sed -n 2,5p "$0"; exit 2; }
if [ "$1" = --remove ]; then
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  rm -f "$plist"
  echo "bleet does not start any more. Left as they were: ~/.local/bin/bleet, ~/.config/bleet, ~/.local/share/bleet"
  exit
fi
[ -f ~/.config/bleet/bleet.json ] || { echo "~/.config/bleet/bleet.json is missing" >&2; exit 1; }
mkdir -p ~/.local/bin ~/Library/LaunchAgents ~/Library/Logs
cp "$1" ~/.local/bin/.bleet.new
chmod 755 ~/.local/bin/.bleet.new
mv -f ~/.local/bin/.bleet.new ~/.local/bin/bleet
cat > "$plist" <<E
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array><string>$HOME/.local/bin/bleet</string><string>serve</string></array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>ProcessType</key><string>Background</string>
  <key>SoftResourceLimits</key><dict><key>NumberOfFiles</key><integer>1024</integer></dict>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/bleet.log</string>
</dict></plist>
E
launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
# The old one can take a moment to end, and until then its place is taken.
for i in 1 2 3 4 5 6 7 8 9 10; do launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1 || break; sleep 1; done
launchctl bootstrap "gui/$(id -u)" "$plist"
sleep 2
launchctl print "gui/$(id -u)/$label" | grep -E "state =|pid =|last exit code"
tail -n 2 ~/Library/Logs/bleet.log
