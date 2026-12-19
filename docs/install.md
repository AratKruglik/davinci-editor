# Install

[← README](../README.md) · [Settings](settings.md)

The full setup. Short version: [README → Start in 3 steps](../README.md#start-in-3-steps).

## Requirements

| What | Why |
|---|---|
| **macOS** (tested on Apple Silicon) | paths and the MCP server below are for Mac; Windows is untested |
| **DaVinci Resolve Studio 21.0+** (not the free version) | scripting, AI Voice Isolation, transcription with speaker detection, the built-in `ResolveMCP` server |
| **Claude Code** 2.1.275+, **Claude Desktop** with Cowork access (paid Pro/Max/Team/Enterprise plan), **OpenAI Codex** CLI/app *or* **Google Antigravity** | where the skills run |
| **Python 3.10+** as `python3` | skill scripts (timecode math, transcript analysis, chart match); standard library only, nothing to install |
| Resolve extended language models | Ukrainian transcription (see step 1) |

Check Python with `python3 --version`. If the command is missing, install the Xcode Command Line Tools (`xcode-select --install`) or Python from python.org.

## Step 1. Prepare DaVinci Resolve

1. **Version.** DaVinci Resolve → About DaVinci Resolve must show **Studio 21.0 or later**.
2. **Scripting.** DaVinci Resolve → Preferences → System → General → **External scripting using** = **Local**. Save and restart Resolve. Without it, the MCP server can't control the app.
3. **Ukrainian transcription.** DaVinci Resolve menu → **Extras Download Manager** → download the extended transcription language models. Without them Resolve silently falls back to a built-in model, and Ukrainian speech can come out as English gibberish. The `uk-transcribe` skill checks for this, but install them up front.
4. **Resolve's MCP server** ships inside the app:

   ```
   /Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Applications/ResolveMCP
   ```

   Check that the file exists:

   ```bash
   ls "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Applications/ResolveMCP"
   ```

   If Resolve is installed outside `/Applications`, use your path in every command below.

## Step 2A. Claude Code

### 2A.1. Connect Resolve's MCP server

Add the server at **user scope** (available in every folder) and **named exactly `DaVinci_Resolve`**: the skills pre-approve the `mcp__DaVinci_Resolve__*` tools, so under another name Claude will ask for permission even on read-only calls.

```bash
claude mcp add --scope user DaVinci_Resolve -- "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Applications/ResolveMCP"
```

Check it:

```bash
claude mcp list
```

`DaVinci_Resolve` should be listed as `✓ Connected`. Inside a session, `/mcp` shows the same.

Resolve doesn't need to be running beforehand: the server works without it, and Claude offers to start Resolve itself (the `launch_resolve` tool), asking your permission first.

### 2A.2. Install the plugin

**Option 1: one command** (Claude Code 2.1.275+). In a terminal:

```bash
claude plugin install davinci-editor --marketplace AratKruglik/davinci-editor
```

or the same inside a Claude Code session:

```
/plugin install davinci-editor --marketplace AratKruglik/davinci-editor
```

**Option 2: two steps** (any version with plugin support):

```
/plugin marketplace add AratKruglik/davinci-editor
/plugin install davinci-editor@davinci-editor
```

**Option 3: the menu.** Type `/plugin` → **Marketplaces** tab → **Add marketplace** → `AratKruglik/davinci-editor` → **Discover** tab → `davinci-editor` → **Enter** → choose a scope:

| Scope | When to choose it |
|---|---|
| **User** (default) | you want the plugin in all your projects (recommended) |
| **Project** | everyone working in this folder should get it (written to `.claude/settings.json`) |
| **Local** | only you, only in this folder |

In a session that is already open, run `/reload-plugins` after installing (or restart Claude Code).

> If the repository is private, Claude Code uses your git access to GitHub (SSH key or `gh auth login`).

> A plugin installed from the Claude Code command line stays on this machine and is **not** added to your Claude account, so it won't appear in Cowork. To use the plugin in both, install it once from Claude Desktop (step 2B.1); Claude Code then gets it automatically.

### 2A.3. Verify

1. `/plugin` → **Installed** tab: `davinci-editor` is enabled.
2. Type `/davinci-editor:` and the skill list appears (`edit-episode`, `text-based-cut`, `marker-edit`…).
3. Ask: "Check the connection to DaVinci Resolve and tell me the version." Claude should call `get_resolve_status` and report version 21.x.

### 2A.4. Update or remove

```bash
claude plugin marketplace update davinci-editor   # refresh the marketplace catalog
claude plugin update davinci-editor               # install the new plugin version
claude plugin disable davinci-editor              # turn it off for now
claude plugin uninstall davinci-editor            # remove it
```

The same actions are in the `/plugin` menu.

## Step 2B. Claude Desktop and Cowork

Cowork runs in Claude Desktop: Claude works on a task inside a folder you choose. A plugin added in Desktop is saved to your Claude account and is then available in Cowork, in chat and in Claude Code under the same account (Claude Code picks it up on its next start).

There are two builds of the plugin:

| Build | Resolve's MCP server | Use it for |
|---|---|---|
| **`davinci-editor-cowork`** (zip from Releases) | bundled: the plugin starts `ResolveMCP` itself | **Cowork (recommended)**; also works in Claude Code through account sync |
| `davinci-editor` (marketplace) | you connect it yourself (step 2A.1 / 2B.3) | Claude Code; Cowork only if Desktop bridges your manually configured server |

Cowork officially runs a local MCP server on your Mac only when a plugin bundles it (a connector marked **Runs in each session**). That is why the Cowork build exists. Install **one** build per account, not both, or every skill shows up twice.

### 2B.1. Install the Cowork build (recommended)

1. Open the [latest release](https://github.com/AratKruglik/davinci-editor/releases/latest) and download `davinci-editor-cowork-<version>.zip`. Don't unzip it.
2. In the Claude Desktop sidebar, open **Customize** → **Plugins**.
3. Click **Add** → **Upload plugin** and choose the downloaded zip.
4. Open the installed **davinci-editor-cowork** plugin:
   - the **Skills** tab lists `edit-episode`, `text-based-cut`, `marker-edit` and the rest;
   - the **Connectors** tab shows **DaVinci_Resolve** marked **Runs in each session**. If it shows **Not added** or **Not connected**, add or connect it there.
5. Run the check in [2B.4](#2b4-verify-in-cowork).

Resolve installed outside `/Applications`? The zip points to the standard `ResolveMCP` path. Build your own zip with your path:

```bash
git clone https://github.com/AratKruglik/davinci-editor.git
cd davinci-editor
python3 scripts/build.py --target cowork --resolve-mcp "/path/to/DaVinci Resolve.app/Contents/Applications/ResolveMCP"
# → dist/davinci-editor-cowork-<version>.zip
```

**Updating.** An uploaded plugin doesn't update itself. When a new release comes out, open the plugin in **Customize → Plugins**, select **Remove** from its menu, then upload the new zip.

**Using it in Claude Code too.** The Cowork build reaches Claude Code through your account and starts its own `DaVinci_Resolve` server there. If you also added the server by hand (step 2A.1), remove the manual one so Claude doesn't see two copies of every tool: `claude mcp remove DaVinci_Resolve`. Skills are then invoked as `/davinci-editor-cowork:<skill>`.

### 2B.2. Alternative: the marketplace build

Use this if you prefer automatic updates from GitHub and are fine with configuring the MCP server by hand (2B.3).

1. In the Claude Desktop sidebar, open **Customize** → **Plugins**.
2. Click **Add** → **Add marketplace**.
3. Enter `AratKruglik/davinci-editor` (or `https://github.com/AratKruglik/davinci-editor`) and confirm.
   - For a private repository the dialog asks you to **Connect GitHub** or **Install the Claude GitHub App**; give the app access to this repository.
4. Open **Discover**, find **davinci-editor** and click **Add** / **Install**.
5. To get updates automatically, turn on **Sync automatically** on the marketplace page, or click **Check for updates** when you want them.

> On Team and Enterprise plans, adding your own marketplaces may be limited to the organization Owner. In that case ask them to add the repository in organization settings.

### 2B.3. Connect Resolve's MCP server by hand (marketplace build only)

Skip this with the Cowork build: it brings the server itself.

1. Open Claude Desktop → **Settings** (`⌘,`) → **Developer** → **Edit Config**. This opens

   ```
   ~/Library/Application Support/Claude/claude_desktop_config.json
   ```

2. Add the server under `mcpServers` (create the section if it's missing; keep any servers already there):

   ```json
   {
     "mcpServers": {
       "DaVinci_Resolve": {
         "command": "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Applications/ResolveMCP",
         "args": []
       }
     }
   }
   ```

   If the file already has other keys (for example `preferences`), add only the `"DaVinci_Resolve": {...}` block inside the existing `mcpServers`, keeping the commas between entries.

3. Save the file, **quit** Claude Desktop completely (`⌘Q`) and open it again.
4. Check in a regular chat: open the tools menu in the message box → **DaVinci_Resolve** should be listed with `get_resolve_status`, `run_script` and other tools. If the server is missing, **Settings → Developer** shows the startup error.

> Anthropic's documentation doesn't say whether Cowork sees servers from `claude_desktop_config.json`. Users report that Desktop bridges them into Cowork, but this is undocumented. If the check in 2B.4 finds no Resolve tools, switch to the Cowork build (2B.1).

### 2B.4. Verify in Cowork

1. Start Resolve (or let Claude start it).
2. Open **Cowork**, create a new task and **choose a working folder**, for example the episode folder where transcripts and reports will go (not the footage folder).
3. Ask: "Check the connection to DaVinci Resolve and tell me the version."
   - A reply with version 21.x means everything works.
   - If Claude says there are no Resolve tools: with the Cowork build, check the plugin's **Connectors** tab (2B.1, step 4); with the marketplace build, switch to the Cowork build.
4. Type `/davinci-editor-cowork:` (or `/davinci-editor:` for the marketplace build) and the skill list should appear.

**Cowork specifics:**

- Cowork only sees the chosen folder. Keep the plugin's work folder (`work_dir`) inside it, so transcripts, stills and reports written by Resolve are also reachable by the skill scripts.
- Settings ([settings.md](settings.md)) live in `~/.config/davinci-editor/settings.json`; to change one, just say it in the task ("transcription language: en", "footage bin: Footage/Cam A"). If Cowork's sandbox can't reach that file, the skills use the defaults and say so.
- The plugin never writes to the media folder or changes source timelines, but Cowork still asks permission for actions that change the Resolve project. Read what you approve.

## Step 2C. OpenAI Codex

The Codex build bundles Resolve's MCP server, so there is no separate server step.

1. Download `davinci-editor-codex-<version>.zip` from the [latest release](https://github.com/AratKruglik/davinci-editor/releases/latest) and unzip it somewhere permanent, e.g. `~/Plugins/davinci-editor-codex`.
2. Register the folder as a plugin source and install the plugin:

   ```bash
   codex plugin marketplace add ~/Plugins/davinci-editor-codex
   codex plugin add davinci-editor@davinci-editor
   ```

3. `codex mcp list` shows `DaVinci_Resolve` as `enabled`.
4. In a Codex session ask: "Check the connection to DaVinci Resolve and tell me the version." Skills are called `davinci-editor:<skill>` (for example `davinci-editor:edit-episode`).

Notes:

- Codex runs a plugin's hooks only once you trust them. On the first session it shows the `davinci-editor` PreToolUse hook as **New hook – review required**: approve it, or the delete guard below stays off.
- Codex hooks can't open a permission prompt, so the delete guard blocks a script that deletes or resets project work, and the agent is told to ask you in chat and re-run it only after your yes. That second step relies on the agent following the instruction: unlike the Claude and Antigravity prompts, nothing technically stops it.
- Codex has no plugin subagents: `edit-judge` runs in the same conversation, so its verdict is not blind there.
- Resolve outside `/Applications`: build the plugin with your path, `python3 scripts/build.py --target codex --resolve-mcp "/path/to/ResolveMCP"`, and install from `dist/davinci-editor-codex`.
- Update: unzip the new release over the same folder, then `codex plugin add davinci-editor@davinci-editor` again.

## Step 2D. Google Antigravity

The Antigravity build bundles Resolve's MCP server, the delete-guard hook and the `edit-judge` subagent.

1. Download `davinci-editor-antigravity-<version>.zip` from the [latest release](https://github.com/AratKruglik/davinci-editor/releases/latest).
2. Install it from the unzipped folder:

   ```bash
   unzip davinci-editor-antigravity-<version>.zip -d ~/Plugins/davinci-editor-antigravity
   agy plugin install ~/Plugins/davinci-editor-antigravity
   ```

3. `agy plugin list` shows `davinci-editor`. Ask: "Check the connection to DaVinci Resolve and tell me the version." Skills are also callable as `/<skill>` (for example `/edit-episode`).

Notes:

- The delete guard asks every time (`force_ask`), even for tools you set to "Always Allow".
- The `edit-judge` subagent inherits the MCP servers, so unlike Claude it technically can call `run_script`; it is told not to.
- Resolve outside `/Applications`: `python3 scripts/build.py --target antigravity --resolve-mcp "/path/to/ResolveMCP"`, then `agy plugin install dist/davinci-editor-antigravity`.
