#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
game="${MAJIN_PROJECT:-../../Godot/majin-godot}"
engine="${GODOT:-$PWD/output/Godot_v4.8-stable_linux.x86_64}"
preview="$PWD/output/settings-preview"
mkdir -p "$preview/main_menu"/{interface,effects}
cp godot/settings_preview/{project.godot,*.gd,*.tscn} "$preview/"
cp "$game"/main_menu/{water.tscn,water.gdshader,motes.gdshader} "$preview/main_menu/"
for dir in interface effects; do
    cp "$game/main_menu/$dir/"*.png "$preview/main_menu/$dir/"
done
"$engine" --headless --path "$preview" --import
exec "$engine" --path "$preview" --audio-driver Dummy -- "$@"
