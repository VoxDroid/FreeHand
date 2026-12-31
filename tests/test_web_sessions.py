"""Exercise the shipped browser session loader with delayed requests and event streams, without a model API."""
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from freehand import server


@pytest.mark.parametrize("case", [
    "history_race", "project_race", "same_session_race", "stale_events", "clear_history", "clear_stream",
    "status_order", "stale_failure", "reconnect", "startup_navigation", "startup_menu",
    "parallel_user_echo", "duplicate_user_event", "user_history_overlap", "stopping_feedback",
    "overview_order", "overview_poll",
])
def test_browser_session_switching(case):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    result = subprocess.run(
        [node, str(Path(__file__).with_name("web_sessions.js")), case,
         str(Path(server.__file__).parent / "web" / "app.js")],
        capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == "ok\n", "the session operation did not settle"


def call_arguments(source, start):
    """The top-level arguments of the call whose opening parenthesis is at *start*."""
    args, depth, quote, begin = [], 0, "", start + 1
    for at in range(start, len(source)):
        ch = source[at]
        if quote:
            quote = "" if ch == quote and source[at - 1] != "\\" else quote
        elif ch in "'\"`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if not depth:
                return [arg for arg in [*args, source[begin:at].strip()] if arg]
        elif ch == "," and depth == 1:
            args.append(source[begin:at].strip())
            begin = at + 1
    return []


def positional_open_session(source):
    """Lines that give openSession more than the id and an options literal, or hand the function on uncalled."""
    source = re.sub(r"(?m)(^|\s)//.*$", "", source)               # a comment may name the function
    lines, found = source.splitlines(), []
    for use in re.finditer(r"(?<!function )\bopenSession\b", source):
        call = re.compile(r"(\)\s*)?\(").match(source, use.end())    # openSession(…) or guard(openSession)(…)
        args = call_arguments(source, call.end() - 1) if call else []
        if len(args) not in (1, 2) or len(args) == 2 and not args[1].startswith("{"):
            found.append(lines[source.count("\n", 0, use.start())].strip())
    return found


def test_open_session_callers_name_their_options():
    """A flag or callback after the id is not an error: the options ignore it, and a new session loses its draft."""
    scripts = sorted((Path(server.__file__).parent / "web").glob("*.js"))
    assert [f"{script.name}: {line}" for script in scripts
            for line in positional_open_session(script.read_text(encoding="utf-8"))] == []
    old = ["await openSession(id, true, onOpen);", "guard(openSession)(id, null)", "openSession(id, options)",
           "made.then(openSession)", "row.onclick = openSession"]
    assert positional_open_session("\n".join(old)) == old
    assert not positional_open_session("// openSession(id, true) was the old form\nguard(openSession)(s.id)")
