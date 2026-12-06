#!/bin/sh
# Link the soundslikeme skill into each agent skill folder that exists.
#
#   install.sh             link into every present agent skill folder
#   install.sh --uninstall remove only the symlinks this script made
#
# Never overwrites a real file or folder. Works from any working directory.
set -eu

NAME=soundslikeme
HOME_DIR=${HOME:?HOME is not set}
REPO_DIR=$(cd "$(dirname "$0")" && pwd)
SKILL_SRC="$REPO_DIR/skills/$NAME"

usage() {
    echo "usage: install.sh [--uninstall]" >&2
    exit 1
}

uninstall=0
case "${1:-}" in
    --uninstall) uninstall=1 ;;
    "") ;;
    *) usage ;;
esac

if [ ! -f "$SKILL_SRC/SKILL.md" ]; then
    echo "install.sh: cannot find $SKILL_SRC/SKILL.md" >&2
    exit 1
fi

present=0
for rel in .claude/skills .codex/skills .gemini/skills .agents/skills .cursor/skills; do
    dir="$HOME_DIR/$rel"
    [ -d "$dir" ] || continue
    present=$((present + 1))
    target="$dir/$NAME"

    if [ "$uninstall" -eq 1 ]; then
        if [ -L "$target" ]; then
            if [ "$(readlink "$target")" = "$SKILL_SRC" ]; then
                rm "$target"
                echo "removed $target"
            else
                echo "left $target: symlink points somewhere else"
            fi
        elif [ -e "$target" ]; then
            echo "left $target: not a symlink"
        fi
        continue
    fi

    if [ -L "$target" ]; then
        current=$(readlink "$target")
        if [ "$current" = "$SKILL_SRC" ]; then
            echo "already linked: $target -> $SKILL_SRC"
        else
            echo "warning: skipped $target: it is a symlink to $current, not to $SKILL_SRC" >&2
            echo "  to replace it, remove it by hand (rm \"$target\") and run this again" >&2
        fi
        continue
    elif [ -e "$target" ]; then
        echo "skipped $target: exists and is not a symlink"
        continue
    fi

    ln -s "$SKILL_SRC" "$target"
    echo "linked $target -> $SKILL_SRC"
done

if [ "$present" -eq 0 ]; then
    echo "No agent skill folder found under $HOME_DIR."
    echo "Create one (for example $HOME_DIR/.claude/skills) and run this again."
fi
