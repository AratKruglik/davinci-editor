"""Build the plugin for the platforms that can't install the source tree as it is.

Claude Code installs this repository directly. The builds:
- cowork:      Claude Desktop / Cowork zip. Bundles Resolve's MCP server (.mcp.json), so tool names become
               plugin-scoped and are rewritten in skills and agents.
- codex:       OpenAI Codex plugin (.codex-plugin/plugin.json + a local marketplace), bundled MCP server, hooks.
- antigravity: Google Antigravity plugin (plugin.json, mcp_config.json, hooks.json, agents/).

Codex and Antigravity don't substitute Claude's `${CLAUDE_SKILL_DIR}` or run `!` context lines, so those become
a `<skill_dir>` placeholder and "run this first" instructions.

python3 scripts/build.py [--target all|cowork|codex|antigravity] [--resolve-mcp PATH] [--out dist]
"""
import argparse
import json
import os
import re
import shutil
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "davinci-editor"
SERVER = "DaVinci_Resolve"
DEFAULT_MCP = "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Applications/ResolveMCP"
TOOL_PREFIX = f"mcp__{SERVER}__"
COWORK_PREFIX = f"mcp__plugin_{NAME}-cowork_{SERVER}__"
GUARD = "skills/resolve-core/scripts/guard.py"
SKILL_DIR_NOTE = "`<skill_dir>` below is the folder that holds this SKILL.md: run its scripts from there.\n\n"
TARGETS = ("cowork", "codex", "antigravity")


def manifest():
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def rewrite_md(stage, top, change):
    for folder, _, files in os.walk(os.path.join(stage, top)):
        for name in files:
            if name.endswith(".md"):
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                with open(path, "w", encoding="utf-8") as f:
                    f.write(change(text, name))


def portable(text, name):
    """Claude-only syntax → plain instructions any agent can follow."""
    text = re.sub(r"!`([^`]+)`", r"(run `\1` first and read its output)", text)
    text = text.replace(TOOL_PREFIX, "")
    if "${CLAUDE_SKILL_DIR}" not in text:
        return text
    text = text.replace("${CLAUDE_SKILL_DIR}", "<skill_dir>")
    if name == "SKILL.md" and text.startswith("---\n"):
        end = text.index("\n---\n", 4) + 5
        text = text[:end] + "\n" + SKILL_DIR_NOTE + text[end:].lstrip("\n")
    return text


def stage_common(out, folder):
    stage = os.path.join(out, folder)
    shutil.rmtree(stage, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "skills"), os.path.join(stage, "skills"),
                    ignore=shutil.ignore_patterns("evals", "__pycache__", "*.pyc"))
    shutil.copy(os.path.join(ROOT, "README.md"), stage)
    shutil.copy(os.path.join(ROOT, "LICENSE"), stage)
    return stage


def stage_cowork(out, resolve_mcp, meta):
    stage = stage_common(out, f"{NAME}-cowork")
    shutil.copytree(os.path.join(ROOT, "agents"), os.path.join(stage, "agents"))
    shutil.copytree(os.path.join(ROOT, "hooks"), os.path.join(stage, "hooks"))
    for top in ("skills", "agents"):
        rewrite_md(stage, top, lambda text, _: text.replace(TOOL_PREFIX, COWORK_PREFIX))
    write_json(os.path.join(stage, ".claude-plugin", "plugin.json"), meta | {
        "name": f"{NAME}-cowork", "displayName": "DaVinci Editor (Cowork)",
        "description": meta["description"] + " Cowork build: bundles Resolve's MCP server."})
    write_json(os.path.join(stage, ".mcp.json"), {"mcpServers": {SERVER: {"command": resolve_mcp, "args": []}}})
    return stage


def stage_codex(out, resolve_mcp, meta):
    stage = stage_common(out, f"{NAME}-codex")
    with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
        hooks = json.load(f)
    # Codex rejects unknown keys in hook files, so only the "hooks" object goes over.
    write_json(os.path.join(stage, "hooks", "hooks.json"), {"hooks": hooks["hooks"]})
    rewrite_md(stage, "skills", portable)
    write_json(os.path.join(stage, ".codex-plugin", "plugin.json"), {
        "name": NAME, "version": meta["version"], "description": meta["description"],
        "keywords": meta.get("keywords", []), "skills": "./skills", "mcpServers": "./.mcp.json",
        "hooks": "./hooks/hooks.json", "interface": {"displayName": meta["displayName"]}})
    write_json(os.path.join(stage, ".mcp.json"), {"mcpServers": {SERVER: {"command": resolve_mcp, "args": []}}})
    write_json(os.path.join(stage, ".agents", "plugins", "marketplace.json"), {
        "name": NAME, "owner": meta.get("author", {}),
        "plugins": [{"name": NAME, "source": "./", "description": meta["description"]}]})
    return stage


def stage_antigravity(out, resolve_mcp, meta):
    stage = stage_common(out, f"{NAME}-antigravity")
    rewrite_md(stage, "skills", portable)
    with open(os.path.join(ROOT, "agents", "edit-judge.md"), encoding="utf-8") as f:
        judge = f.read()
    body = judge[judge.index("\n---\n", 4) + 5:]
    description = re.search(r"^description: (.+)$", judge, re.M).group(1)
    os.makedirs(os.path.join(stage, "agents"))
    with open(os.path.join(stage, "agents", "edit-judge.md"), "w", encoding="utf-8") as f:
        f.write("---\nname: edit-judge\n"
                f"description: {json.dumps(description, ensure_ascii=False)}\n"
                "tools:\n  - read_file\n  - run_command\n  - send_message\n"
                "mainAgent: false\nsubagent: true\ninheritMcp: true\n---\n" + portable(body, "edit-judge.md"))
    write_json(os.path.join(stage, "plugin.json"), {
        "$schema": "https://antigravity.google/schemas/v1/plugin.json", "name": NAME,
        "displayName": meta["displayName"], "version": meta["version"], "description": meta["description"],
        "suggestedPrompts": ["Check the connection to DaVinci Resolve and tell me the version"]})
    write_json(os.path.join(stage, "mcp_config.json"), {"mcpServers": {SERVER: {"command": resolve_mcp, "args": []}}})
    # Hooks run with cwd = plugin root. Lazily loaded MCP tools all arrive as call_mcp_tool; guard.py filters them.
    write_json(os.path.join(stage, "hooks.json"), {"delete-guard": {"enabled": True, "PreToolUse": [{
        "matcher": "call_mcp_tool|mcp_.*run_script.*",
        "hooks": [{"type": "command", "timeout": 10,
                   "command": f"python3 ./{GUARD} || echo '{{\"decision\": \"force_ask\", "
                              f"\"reason\": \"davinci-editor guard failed to run\"}}'"}]}]}})
    return stage


def zip_stage(stage, out, target, version):
    archive = os.path.join(out, f"{NAME}-{target}-{version}.zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, _, files in os.walk(stage):
            for name in files:
                path = os.path.join(folder, name)
                z.write(path, os.path.relpath(path, stage))
    return archive


def check(archive, target):
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        assert any(n.endswith("SKILL.md") for n in names), "no skills in the archive"
        assert not any("/evals/" in n for n in names), "eval fixtures leaked into the archive"
        assert GUARD in names and "skills/resolve-core/settings.json" in names, "guard or settings missing"
        docs = [n for n in names if n.endswith(".md") and n.startswith(("skills/", "agents/"))]
        texts = {n: z.read(n).decode("utf-8") for n in docs}
        if target == "cowork":
            meta = json.loads(z.read(".claude-plugin/plugin.json"))
            assert meta["name"] == f"{NAME}-cowork" and ".mcp.json" in names and "hooks/hooks.json" in names
            assert len(meta["description"]) <= 500, "Cowork rejects descriptions over 500 characters"
            assert COWORK_PREFIX in texts["agents/edit-judge.md"], "edit-judge agent tools not rewritten"
            assert all(TOOL_PREFIX not in t for t in texts.values()), "tool names not rewritten"
            return
        for n, t in texts.items():
            assert "${CLAUDE_SKILL_DIR}" not in t and TOOL_PREFIX not in t and "!`" not in t, f"{n}: Claude-only syntax left"
            if n.endswith("SKILL.md") and "<skill_dir>" in t:
                assert SKILL_DIR_NOTE.strip() in t, f"{n}: <skill_dir> not explained"
        if target == "codex":
            meta = json.loads(z.read(".codex-plugin/plugin.json"))
            assert meta["name"] == NAME and ".mcp.json" in names and "hooks/hooks.json" in names
            assert ".agents/plugins/marketplace.json" in names
        else:
            assert {"plugin.json", "mcp_config.json", "hooks.json", "agents/edit-judge.md"} <= set(names), names[:8]
            assert "mcp_" not in texts["agents/edit-judge.md"].split("---")[1], "MCP tool names in agent tools"


def build(targets, resolve_mcp, out):
    meta = manifest()
    stagers = {"cowork": stage_cowork, "codex": stage_codex, "antigravity": stage_antigravity}
    archives = []
    for target in targets:
        stage = stagers[target](out, resolve_mcp, meta)
        archive = zip_stage(stage, out, target, meta["version"])
        check(archive, target)
        archives.append(archive)
    return archives


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--target", choices=("all",) + TARGETS, default="all")
    p.add_argument("--resolve-mcp", default=DEFAULT_MCP, help="path to ResolveMCP if Resolve is not in /Applications")
    p.add_argument("--out", default=os.path.join(ROOT, "dist"))
    args = p.parse_args()
    for archive in build(TARGETS if args.target == "all" else (args.target,), args.resolve_mcp, args.out):
        print(archive)
