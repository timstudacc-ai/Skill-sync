#!/usr/bin/env bash
# Launches the gwscli-wrapper virtual environment from any path or symlink and
# repairs stale absolute paths left behind when the skill directory moved.
set -euo pipefail

skill_dir="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
venv_dir="$skill_dir/.venv"
python="$venv_dir/bin/python"

usage() {
    cat <<EOF
Usage: $(basename "$0") <command> [args...]

Commands:
  read [args...]     run the gwscli-wrapper reader CLI (default for options)
  writer [args...]   run the gwscli-wrapper-writer CLI
  python [args...]   run the venv Python interpreter
  pip [args...]      run pip from the venv
  help               show this help
EOF
}

if [ ! -x "$python" ]; then
    cat >&2 <<EOF
No usable virtual environment at $venv_dir.
Create one and install the project:
  python3 -m venv "$venv_dir" && "$python" -m pip install -e "$skill_dir"
EOF
    exit 1
fi

repair_venv() {
    local purelib pth target first_line file tmp
    purelib="$("$python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])' 2>/dev/null)" || return 0
    [ -d "$purelib" ] || return 0

    for pth in "$purelib"/__editable__.*gwscli_wrapper*.pth; do
        [ -f "$pth" ] || continue
        target="$(cat "$pth" 2>/dev/null || true)"
        if [ "$target" != "$skill_dir/src" ]; then
            printf '%s\n' "$skill_dir/src" > "$pth" 2>/dev/null || true
        fi
    done

    for file in \
        "$venv_dir/bin/gwscli-wrapper" \
        "$venv_dir/bin/gwscli-wrapper-writer" \
        "$venv_dir/bin/pip" \
        "$venv_dir/bin/pip3" \
        "$venv_dir/bin/pip3.12"; do
        [ -f "$file" ] && [ ! -L "$file" ] || continue
        IFS= read -r first_line < "$file" || true
        case "$first_line" in
            '#!'"$python") ;;
            '#!'*)
                tmp="$(mktemp "$venv_dir/bin/.launch-repair.XXXXXX")"
                if { printf '#!%s\n' "$python"; tail -n +2 "$file"; } > "$tmp" 2>/dev/null; then
                    chmod --reference="$file" "$tmp" 2>/dev/null || chmod +x "$tmp"
                    mv "$tmp" "$file" 2>/dev/null || rm -f "$tmp"
                else
                    rm -f "$tmp"
                fi
                ;;
        esac
    done
}

repair_venv

if ! "$python" -c 'import gwscli_wrapper' >/dev/null 2>&1; then
    export PYTHONPATH="$skill_dir/src${PYTHONPATH:+:$PYTHONPATH}"
fi

if [ "$#" -eq 0 ]; then
    usage >&2
    exit 2
fi

case "$1" in
    help)
        usage
        ;;
    read)
        shift
        exec "$python" -m gwscli_wrapper "$@"
        ;;
    writer)
        shift
        exec "$python" -c 'import sys; sys.argv[0] = "gwscli-wrapper-writer"; from gwscli_wrapper.writing_docs.document_writer import main; raise SystemExit(main())' "$@"
        ;;
    python)
        shift
        exec "$python" "$@"
        ;;
    pip)
        shift
        exec "$python" -m pip "$@"
        ;;
    -*)
        exec "$python" -m gwscli_wrapper "$@"
        ;;
    *)
        echo "Unknown command: $1" >&2
        usage >&2
        exit 2
        ;;
esac
