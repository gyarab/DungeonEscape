#!/bin/sh
# usage: ./run.sh walls.py crypt-wall ...
s=$1; shift
exec timeout 1500 flatpak run org.blender.Blender -b --factory-startup --python /home/vlada/dungeons/ClaudeTextures/_lib/$s -- "$@" 2>&1 | grep -E "REPORT|NORMALCHECK|Error|error|Traceback|File \"|line [0-9]|Saved" | grep -v "^Fra:" | head -40
