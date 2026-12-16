#!/bin/sh
# Sealquill hook launcher for macOS, Linux and Git Bash on Windows.
#
#   sh run.sh <script.py> [args...]      (hook JSON on stdin)
#
# Finds a real Python 3.9+ and runs the plugin script with it. Python is tried
# by running it, not by looking up its name, so the Windows "python3" shortcut
# that only opens the Microsoft Store is never used.
#
# With no Python on the machine the hooks still never fail:
#   - safety guards block only the calls they exist to guard (posting, paid
#     pictures and voice, LinkedIn scraping, the approval ledger), so nothing
#     risky slips through while Python is missing;
#   - every other hook does nothing, quietly;
#   - the session start hook shows one notice saying how to get Python.
# This launcher never installs anything. /setup does, after the user's yes.

name="$1"
[ $# -gt 0 ] && shift
here=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd)
scripts="$here/../skills/workflow-core/scripts"

works() {
    "$@" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1 </dev/null
}

PY=""
if [ -n "$SEALQUILL_PYTHON" ] && works "$SEALQUILL_PYTHON"; then
    PY="$SEALQUILL_PYTHON"
elif works python3; then
    PY="python3"
elif works python; then
    PY="python"
elif works py -3; then
    PY="py -3"
elif [ -n "$LOCALAPPDATA" ]; then
    # Python that /setup just installed for this user on Windows: it isn't on
    # this session's PATH until Claude restarts, so look where it goes.
    base=$(cygpath -u "$LOCALAPPDATA" 2>/dev/null || printf '%s' "$LOCALAPPDATA" | tr '\\' '/')
    for d in "$base"/Programs/Python/Python3*; do
        [ -f "$d/python.exe" ] && works "$d/python.exe" && pydir="$d"
    done
    if [ -n "$pydir" ]; then
        PATH="$pydir:$PATH"
        export PATH
        PY="python"
    fi
fi

if [ -n "$PY" ]; then
    PYTHONUTF8=1
    export PYTHONUTF8
    # $PY is unquoted on purpose: "py -3" is two words.
    case "$name" in
        # Guards decide allow or deny themselves and block on any error of their own.
        guard_*) exec $PY -I "$scripts/$name" "$@" ;;
    esac
    # Any other hook: an unexpected crash shows one plain line, not a Python traceback.
    exec 3>&1
    err=$($PY -I "$scripts/$name" "$@" 2>&1 1>&3)
    rc=$?
    exec 3>&-
    case "$err" in
        *"Traceback (most recent call last)"*)
            log="${TMPDIR:-/tmp}/sealquill-hook-error.txt"
            printf '%s\n' "$err" > "$log" 2>/dev/null || log=""
            printf 'Sealquill skipped its %s step after an unexpected error. Nothing was posted or lost. Run /setup health to check.%s\n' \
                "${name%.py}" "${log:+ Details: $log}" >&2
            exit 1
            ;;
    esac
    [ -n "$err" ] && printf '%s\n' "$err" >&2
    exit $rc
fi

# ---- no Python ------------------------------------------------------------
deny() {
    reason="$1"
    printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"%s"}}\n' "$reason"
    exit 0
}
NOPY="Python isn't installed, so Sealquill can't run its safety check for this step and has blocked it. Run /setup and say yes to install Python, then try again."

case "$name" in
    state_cli.py)
        case " $* " in
            *" --hook "*)
                msg="Sealquill needs Python 3.9 or later, and this computer doesn't have it yet. Run /setup and say yes, and it installs Python for you (on Windows through winget, for your user only, no admin). Until then, posting, paid pictures and LinkedIn scraping stay blocked."
                printf '{"systemMessage":"%s","hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"%s Offer to run /setup now."}}\n' "$msg" "$msg"
                ;;
        esac
        exit 0
        ;;
    guard_publish.py|guard_images.py|guard_scraper.py|guard_ledger.py|guard_chrome.py)
        # Matched with shell patterns only, so this works with no other tools.
        input=$(cat 2>/dev/null)
        flat=$(printf '%s' "$input" | tr 'A-Z\r\n' 'a-z  ' 2>/dev/null) || flat="$input"
        tool=${input#*\"tool_name\"}
        tool=${tool#*\"}
        tool=${tool%%\"*}
        case "$name" in
            guard_publish.py)
                case "$tool" in
                    Bash|PowerShell)
                        case "$flat" in
                            *schedule_post.py*|*post_comment.py*|*api.publora.*|*api.linkedin.com*|*publora.com/api*) deny "$NOPY" ;;
                        esac
                        ;;
                    mcp__*)
                        # The connector, however Claude prefixes it (mcp__claude_ai_Publora__ too).
                        srv=${tool#mcp__}
                        srv=$(printf '%s' "${srv%%__*}" | tr 'A-Z' 'a-z')
                        short=$(printf '%s' "${tool##*__}" | tr 'A-Z' 'a-z')
                        case "$srv" in
                            *publora*)
                                case "$tool" in
                                    *__list_*|*__get_*|*__account_context*|*__post_stats*|*__profile_stats*|*__linkedin_company_lookup*|*__linkedin_list_mentionables*|*__company_get_*|*__company_list_*) ;;
                                    *) deny "$NOPY" ;;
                                esac
                                ;;
                            *)
                                # Another connector that only mentions LinkedIn (an Apify actor): reads pass.
                                case "$short" in
                                    *create*|*publish*|*schedule*|*post|*post[-_.]*|*share*|*comment*|*react*|*reply*|*send*|*delete*|*remove*|*update*|*edit*|*upload*|*complete*|*attach*|*like*|*follow*|*connect*|*invite*|*message*) deny "$NOPY" ;;
                                esac
                                ;;
                        esac
                        ;;
                esac
                ;;
            guard_images.py)
                case "$tool" in mcp__*) deny "$NOPY" ;; esac
                ;;
            guard_scraper.py)
                case "$tool" in
                    *fetch-actor-details*|*search-actors*|*apify-docs*|*get-dataset*|*get-key-value*|*get-actor-run*) ;;
                    *) case "$flat" in *linkedin*) deny "$NOPY" ;; esac ;;
                esac
                ;;
            guard_ledger.py)
                case "$flat" in
                    *approvals.jsonl*|*profile.json*|*denylist.txt*|*hooks.json*|*config/rules.json*|*config\\\\rules.json*|*design-skill*|*skill-overrides*) deny "$NOPY" ;;
                esac
                ;;
            guard_chrome.py)
                state="${LINKEDIN_STATE_DIR:-$PWD/linkedin-state}"
                [ -f "$state/reach/current.json" ] && deny "$NOPY"
                ;;
        esac
        exit 0
        ;;
    *)
        exit 0
        ;;
esac
