#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
venv_dir="$skill_dir/.venv"
python="$venv_dir/bin/python"

wrapper_dir=""
for candidate in \
    "${NLM_LLM_WIKI_GWSCLI_WRAPPER:-/nonexistent}" \
    "$skill_dir/../gwscli-wrapper/gwscli-wrapper" \
    "$skill_dir/../gwscli-wrapper" \
    "$skill_dir/../../gwscli-wrapper/gwscli-wrapper"; do
    if [ -f "$candidate/pyproject.toml" ]; then
        wrapper_dir="$(cd "$candidate" && pwd)"
        break
    fi
done

usage() {
    cat <<EOF
Usage: $(basename "$0") <command> [args...]

Commands:
  init [args...]     run nlm_llm_wiki_init
  update [args...]   run nlm_llm_wiki_update
  insert [args...]   run nlm_llm_wiki_insert
  python [args...]   run the venv Python interpreter
  pip [args...]      run pip from the venv
  help               show this help
EOF
}

install_editable() {
    if [ -z "$wrapper_dir" ]; then
        cat >&2 <<EOF
Cannot find a gwscli-wrapper checkout next to $skill_dir.
Set NLM_LLM_WIKI_GWSCLI_WRAPPER to the gwscli-wrapper directory.
EOF
        return 1
    fi
    "$python" -m pip install --quiet --disable-pip-version-check \
        -e "$wrapper_dir" -e "$skill_dir"
}

ensure_venv() {
    if [ -x "$python" ]; then
        return
    fi
    echo "Creating virtual environment at $venv_dir" >&2
    python3 -m venv "$venv_dir"
    install_editable
}

repair_venv() {
    local purelib pth target first_line file tmp
    purelib="$("$python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])' 2>/dev/null)" || return 0
    [ -d "$purelib" ] || return 0

    for pth in "$purelib"/__editable__.*gwscli_wrapper*.pth; do
        [ -f "$pth" ] || continue
        [ -n "$wrapper_dir" ] || continue
        target="$wrapper_dir/src"
        if [ "$(cat "$pth" 2>/dev/null || true)" != "$target" ]; then
            printf '%s\n' "$target" > "$pth" 2>/dev/null || true
        fi
    done

    for pth in "$purelib"/__editable__.*nlm_llm_wiki*.pth; do
        [ -f "$pth" ] || continue
        target="$skill_dir/src"
        if [ "$(cat "$pth" 2>/dev/null || true)" != "$target" ]; then
            printf '%s\n' "$target" > "$pth" 2>/dev/null || true
        fi
    done

    for file in \
        "$venv_dir/bin/nlm_llm_wiki_init" \
        "$venv_dir/bin/nlm_llm_wiki_update" \
        "$venv_dir/bin/nlm_llm_wiki_insert" \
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

ensure_venv
repair_venv

if ! "$python" -c 'import gwscli_wrapper, nlm_llm_wiki, markdown_it' >/dev/null 2>&1; then
    install_editable
    repair_venv
fi

if ! "$python" -c 'import gwscli_wrapper, nlm_llm_wiki, markdown_it' >/dev/null 2>&1; then
    fallback="$skill_dir/src"
    if [ -n "$wrapper_dir" ]; then
        fallback="$fallback:$wrapper_dir/src"
    fi
    export PYTHONPATH="$fallback${PYTHONPATH:+:$PYTHONPATH}"
fi

if [ "$#" -eq 0 ]; then
    usage >&2
    exit 2
fi

case "$1" in
    help)
        usage
        ;;
    init|update|insert)
        op="$1"
        shift
        exec "$python" -c "import sys; sys.argv[0] = 'nlm_llm_wiki_${op}'; from nlm_llm_wiki.cli import main_${op}; raise SystemExit(main_${op}())" "$@"
        ;;
    python)
        shift
        exec "$python" "$@"
        ;;
    pip)
        shift
        exec "$python" -m pip "$@"
        ;;
    *)
        echo "Unknown command: $1" >&2
        usage >&2
        exit 2
        ;;
esac
