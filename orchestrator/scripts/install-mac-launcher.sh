#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
output="$HOME/Applications/MarketMind.app"
mkdir -p "$HOME/Applications"
# AppleScript stays open: Cmd-Q stops only services owned by this launcher.
source=$(mktemp)
trap 'rm -f "$source"' EXIT
python="$repo/../.venv/bin/python"
cat > "$source" <<EOF
on run
  try
    do shell script "cd " & quoted form of "$repo" & " && " & quoted form of "$python" & " -m marketmind_orchestrator.launcher start"
  on error
    display dialog "MarketMind could not start. Check $repo/.state/launcher/service.log. If port 8765 is occupied, quit the existing instance first." buttons {"OK"} default button "OK"
  end try
end run
on reopen
  run
end reopen
on quit
  try
    do shell script "cd " & quoted form of "$repo" & " && " & quoted form of "$python" & " -m marketmind_orchestrator.launcher stop"
  on error
    display dialog "MarketMind is still stopping. Check the launcher logs." buttons {"OK"} default button "OK"
    return
  end try
  continue quit
end quit
EOF
/usr/bin/osacompile -s -o "$output" "$source"
echo "Installed $output"
