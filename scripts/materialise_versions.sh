#!/usr/bin/env bash
# Materialise the three Echoes of Outpost 7 version snapshots into build/.
#
#   build/game-v1.0/  <- game/history/v1.0/  (baseline, save schema 1)
#   build/game-v1.1/  <- game/history/v1.1/  (comms update, save schema 2)
#   build/game-v1.2/  <- game/               (compatibility fix, save schema 3)
#
# Each destination is a complete runnable Godot project. Idempotent: re-running
# rebuilds the destinations from source. Refuses to overwrite an existing
# destination unless --force is given.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GAME_DIR="$REPO_ROOT/game"
BUILD_DIR="$REPO_ROOT/build"

FORCE=0
for arg in "$@"; do
	case "$arg" in
		--force) FORCE=1 ;;
		*)
			echo "usage: materialise_versions.sh [--force]" >&2
			exit 2
			;;
	esac
done

materialise() {
	local src="$1"
	local name="$2"
	local dest="$BUILD_DIR/$name"
	if [[ -e "$dest" && $FORCE -eq 0 ]]; then
		echo "error: $dest already exists; re-run with --force to overwrite" >&2
		return 1
	fi
	rm -rf "$dest"
	mkdir -p "$BUILD_DIR"
	rsync -a --exclude '.godot/' --exclude 'history/' --exclude 'build/' "$src/" "$dest/"
	echo "materialised: $src -> $dest"
}

materialise "$GAME_DIR/history/v1.0" "game-v1.0"
materialise "$GAME_DIR/history/v1.1" "game-v1.1"
materialise "$GAME_DIR" "game-v1.2"

echo "done."