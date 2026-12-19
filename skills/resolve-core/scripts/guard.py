"""PreToolUse hook for Resolve run_script calls: escalates destructive API calls to the user.

Reads the hook event JSON on stdin. If the script deletes or resets the user's work:
- Claude Code / Cowork (`tool_input`): a PreToolUse "ask", so a permission prompt shows even for a pre-approved tool;
- Antigravity (`toolCall`): "force_ask", which ignores "Always Allow"; every other call gets "allow";
- Codex (`tool_input` + `turn_id`): "deny" with a reason telling the model to ask in chat, because its PreToolUse
  hook can't open a prompt; a re-run whose script starts with APPROVED passes.

python3 guard.py            (hook mode, stdin = event JSON)
python3 guard.py selftest
"""
import json
import re
import sys
import unicodedata

# Any reference counts, not only a call: `f = mp.DeleteTimelines; f(x)` must still prompt.
DESTRUCTIVE = re.compile(r"\b(Delete\w*|Clear\w*|Reset\w*|RippleDeleteSilence|ReplaceClip|UnlinkProxyMedia)\b")
# Names built at run time can't be checked statically, so they always prompt.
DYNAMIC = re.compile(r"\b(getattr\w*|setattr|delattr|eval|exec|compile|__getattribute__|__dict__|__import__|__builtins__"
                     r"|builtins|importlib|inspect|operator|attrgetter|methodcaller|vars|globals|locals)\b")
# Claude's own scratch work, created in the same session: never worth a prompt. Only the exact literal call is exempt.
SAFE = [
    re.compile(r"\.DeleteMarkersByColor\s*\(\s*['\"]Cream['\"]\s*\)"),
    re.compile(r"\.DeleteVersionByName\s*\(\s*['\"]claude-measure['\"]\s*,\s*0\s*\)"),
]
APPROVED = "# davinci-editor: approved by user"
RUN_SCRIPT = re.compile(r"(^|_)run_script(_unsafe)?$")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def findings(script):
    # Python folds identifiers with NFKC, so `mp.Ｄelete…` runs as DeleteTimelines.
    script = unicodedata.normalize("NFKC", script)
    for safe in SAFE:
        script = safe.sub("", script)
    hits = {m.group(1) for m in DESTRUCTIVE.finditer(script)}
    hits |= {f"{m.group(1)} (dynamic call)" for m in DYNAMIC.finditer(script)}
    return sorted(hits)


def reason(hits):
    return ("davinci-editor: this Resolve script calls " + ", ".join(hits)
            + ". It removes or resets work in the project. Approve only if you asked for exactly this.")


def decide(event):
    if "toolCall" in event:
        call = event.get("toolCall") or {}
        texts = list(strings(call.get("args")))
        # Lazily loaded MCP tools arrive as `call_mcp_tool`, with the real tool's name among the arguments.
        names = [call.get("name") or ""] + [text for text in texts if len(text) < 200]
        if not any(RUN_SCRIPT.search(name) for name in names):
            return {"decision": "allow"}
        hits = findings("\n".join(texts))
        return {"decision": "force_ask", "reason": reason(hits)} if hits else {"decision": "allow"}
    script = "\n".join(strings(event.get("tool_input") or {}))
    hits = findings(script)
    if not hits:
        return None
    if "turn_id" in event:
        if script.lstrip().startswith(APPROVED):
            return None
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason(hits) + " Ask the user in chat now. Only after their explicit yes, run"
            f" the same script again with `{APPROVED}` as its first line.",
        }}
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": reason(hits),
    }}


def selftest():
    assert decide({"tool_input": {"script": "tl.GetItemListInTrack('video', 1)"}}) is None
    assert decide({"tool_input": {"script": "tl.DeleteMarkersByColor('Cream')"}}) is None
    assert decide({"tool_input": {"script": "item.DeleteVersionByName('claude-measure', 0)"}}) is None
    out = decide({"tool_input": {"script": "mp.DeleteTimelines([tl])\ntl.DeleteMarkersByColor('Red')"}})
    reason = out["hookSpecificOutput"]["permissionDecisionReason"]
    assert out["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert "DeleteTimelines" in reason and "DeleteMarkersByColor" in reason, reason
    assert decide({"tool_input": {"script": "g.ResetAllGrades ()"}})
    for bypass in ['tl.DeleteMarkersByColor("Cream" if False else "Red")', 'getattr(mp, "Delete" + "Timelines")([tl])',
                   "f = mp.DeleteTimelines; f([tl])", "project.DeleteAllRenderJobs()", "gal.DeleteGalleryStillAlbum(a)",
                   "item.RippleDeleteSilence({})", "tl.DeleteGaps()", "item.DeleteEffects(fx)",
                   "item.DeleteVersionByName('claude-measure', 1)", "mp.\uff24eleteTimelines([tl])",
                   'import operator; operator.methodcaller("Del" + "eteTimelines", [tl])(mp)',
                   'vars(type(mp))["Del" + "eteTimelines"](mp, [tl])', '__import__("op" + "erator")',
                   'inspect.getattr_static(mp, "Del" + "ete")', '__builtins__["get" + "attr"](mp, n)']:
        assert decide({"tool_input": {"script": bypass}}), bypass
    assert decide({"tool_input": {"script": "x", "nested": {"code": ["mp.DeleteTimelines([tl])"]}}})
    # Codex: block, then let an approved re-run through; Claude ignores the approval line.
    codex = {"turn_id": "t1", "tool_name": "mcp__DaVinci_Resolve__run_script"}
    denied = decide({**codex, "tool_input": {"script": "mp.DeleteTimelines([tl])"}})
    assert denied["hookSpecificOutput"]["permissionDecision"] == "deny", denied
    assert APPROVED in denied["hookSpecificOutput"]["permissionDecisionReason"]
    assert decide({**codex, "tool_input": {"script": f"{APPROVED}\nmp.DeleteTimelines([tl])"}}) is None
    assert decide({**codex, "tool_input": {"script": "tl.GetName()"}}) is None
    claude = decide({"tool_input": {"script": f"{APPROVED}\nmp.DeleteTimelines([tl])"}})
    assert claude["hookSpecificOutput"]["permissionDecision"] == "ask"
    # Antigravity: eager and lazy MCP tool shapes; other tools always allowed.
    eager = decide({"toolCall": {"name": "mcp_davinci-editor_DaVinci_Resolve_run_script",
                                 "args": {"script": "mp.DeleteTimelines([tl])"}}})
    assert eager["decision"] == "force_ask" and "DeleteTimelines" in eager["reason"], eager
    lazy = decide({"toolCall": {"name": "call_mcp_tool", "args": {
        "serverName": "davinci-editor_DaVinci_Resolve", "toolName": "run_script_unsafe",
        "arguments": {"script": "g.ResetAllGrades()"}}}})
    assert lazy["decision"] == "force_ask", lazy
    assert decide({"toolCall": {"name": "call_mcp_tool", "args": {
        "serverName": "notion", "toolName": "delete_page", "arguments": {"text": "DeleteTimelines"}}}}) == {"decision": "allow"}
    assert decide({"toolCall": {"name": "mcp_x_run_script", "args": {"script": "tl.GetName()"}}}) == {"decision": "allow"}
    print("guard selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        selftest()
    else:
        try:
            event = json.load(sys.stdin)
            result = decide(event)
        except Exception as exc:  # fail closed: a broken guard must not let a delete through silently
            note = f"davinci-editor guard could not check this call ({type(exc).__name__}). Approve only if you know what it does."
            antigravity = isinstance(locals().get("event"), dict) and "toolCall" in event
            result = ({"decision": "force_ask", "reason": note} if antigravity else
                      {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                              "permissionDecisionReason": note}})
        if result:
            print(json.dumps(result))
