# InstaPilot · Instagram MCP server

**Turn local clips into a captioned Reel, review it and schedule the approved post from your AI assistant.**

[Official MCP Registry](https://registry.modelcontextprotocol.io/?q=io.github.Thecoder201061%2Finstapilot-instagram-mcp) · [Explore the live demo](https://thecoder201061.github.io/instapilot-instagram-mcp/) · [Install](#install) · [Connect](#connect-your-assistant) · [Troubleshooting](#troubleshooting) · [Download the MCP bundle](https://github.com/Thecoder201061/instapilot-instagram-mcp/releases/download/v1.1.0/instapilot.mcpb) · [Live account setup](LIVE.md)

![Tests](https://github.com/Thecoder201061/instapilot-instagram-mcp/actions/workflows/test.yml/badge.svg)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-153e34)
![24 MCP tools](https://img.shields.io/badge/MCP-24_tools-cdf976?labelColor=153e34)
![4 agent skills](https://img.shields.io/badge/Agent_skills-4-cdf976?labelColor=153e34)

> “Take three seconds from each clip, label them Dusk and Tide and export a vertical Reel. Show me the preview before scheduling anything.”

[![Animated InstaPilot dashboard filtering scheduled and simulated posts](docs/demo.gif)](https://thecoder201061.github.io/instapilot-instagram-mcp/#demo)

*Real dashboard recording with simulated account data.* [View the full screenshot](docs/dashboard.png) · [Watch the six-second sample Reel](https://thecoder201061.github.io/instapilot-instagram-mcp/reel.mp4)

## Install

**First connection · v1.1.0** — [Install the CLI](#install) → [Choose your assistant](#connect-your-assistant) → [Verify a tool call](#verify-the-connection) → [Edit a sample Reel](#try-a-reel) → [Optional Instagram login](#going-live). Stuck? [Find your symptom](#troubleshooting).

InstaPilot runs on your computer. Your assistant starts `instapilot serve` and exchanges MCP messages through standard input and output (stdio). You need a local MCP client and access to its AI model. **The demo needs no Instagram login, Meta app, API key or public server.** Your assistant may require its own sign-in.

### 1. Prepare your computer

Open **PowerShell** on Windows or **Terminal** on macOS/Linux. Run each command separately. Install on the machine where your MCP client launches commands, including inside WSL, SSH or a development container if that is where the server runs.

| System | Install [uv](https://docs.astral.sh/uv/getting-started/installation/) | Install [FFmpeg](https://ffmpeg.org/download.html) for video |
| --- | --- | --- |
| Windows with WinGet | `winget install --id astral-sh.uv -e` | `winget install --id Gyan.FFmpeg -e` |
| macOS with [Homebrew](https://brew.sh/) | `brew install uv` | `brew install ffmpeg` |
| Ubuntu / Debian | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | `sudo apt update && sudo apt install ffmpeg fonts-dejavu-core` |

Reopen the terminal. Run `uv --version`. You should see a version number. For video, also check `ffmpeg -version` and `ffprobe -version`. You can test account status and tool discovery before installing video support.

### 2. Install InstaPilot in one command

```sh
uv tool install https://github.com/Thecoder201061/instapilot-instagram-mcp/releases/download/v1.1.0/instapilot_instagram_mcp-1.1.0-py3-none-any.whl
```

uv installs the application with its own Python dependencies. Run `uv tool list` and look for `instapilot-instagram-mcp v1.1.0` with the command `instapilot`. If needed, run `uv tool update-shell` and reopen the terminal.

### 3. Check the installation before opening your assistant

Set demo mode for this terminal. The client configuration below sets it separately for the assistant.

- **Windows PowerShell** — `$env:PILOT_MODE = "demo"`
- **macOS / Linux** — `export PILOT_MODE=demo`

```sh
instapilot doctor
instapilot status
```

- `doctor` should report `python_3_11_or_newer` and `mcp_sdk` as `true`. For editing, look for `ffmpeg`, `ffprobe`, `h264` and `captions` all set to `true`. A first install normally shows `custom_brand: false`.
- `status` should show `"account": "demo"` and `"writes_enabled": false`. If you see a real account, stop and check the environment before continuing.
- Save the executable path for troubleshooting. Run `(Get-Command instapilot).Source` in PowerShell or `command -v instapilot` on macOS/Linux.

## Connect your assistant

**Choose one setup per client.** Use the terminal for commands, the configuration file for JSON and the chat box for test prompts. You do not need to start a second server, open a port or run `instapilot connect` for MCP.

[Claude Desktop](#claude-desktop) · [Cursor](#cursor) · [VS Code](#vs-code) · [Claude Code](#claude-code) · [Codex CLI](#codex-cli) · [MCP bundle](#mcp-bundle) · [ChatGPT and mobile](#chatgpt-and-mobile)

### Claude Desktop

1. Open the desktop app. In **Settings → Developer → Edit Config**, open `claude_desktop_config.json`. On macOS the path is `~/Library/Application Support/Claude/claude_desktop_config.json`. On Windows use `%APPDATA%\Claude\claude_desktop_config.json`.
2. Back up the file. For an empty file, paste the whole block below. If `mcpServers` exists, copy just the `"instapilot": { … }` entry inside it, separated from other entries by a comma. Keep unrelated settings. Use plain text, straight quotes and no trailing comma.
3. Save the file. Fully quit Claude, including the tray process on Windows, then reopen it. Start a new chat, open the tools menu and look for InstaPilot. Continue to [verification](#verify-the-connection).

```json
{
  "mcpServers": {
    "instapilot": {
      "command": "instapilot",
      "args": ["serve"],
      "env": { "PILOT_MODE": "demo" }
    }
  }
}
```

[Local MCP setup and Claude log locations](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

### Cursor

1. Open the project folder. Create `.cursor/mcp.json` inside it for this project, or use `~/.cursor/mcp.json` in your user home for all projects. Choose one location.
2. Paste or merge the [Claude Desktop JSON](#claude-desktop) above. Save. Open the editor’s MCP settings and enable `instapilot` if it is off.
3. Reload the window if the server is missing. In a new Agent chat, check the available tools and [run the test](#verify-the-connection). [Client configuration reference](https://cursor.com/docs/mcp)

### VS Code

1. Open a trusted folder in VS Code. Enable Copilot Chat and sign in if prompted. Create `.vscode/mcp.json` inside your project. This file uses **`servers`** as its top-level key.
2. Paste this block, or merge the `instapilot` entry into your existing `servers` object. Keep personal paths and credentials out of shared project files.

```json
{
  "servers": {
    "instapilot": {
      "type": "stdio",
      "command": "instapilot",
      "args": ["serve"],
      "env": { "PILOT_MODE": "demo" }
    }
  }
}
```

3. Save. Open the Command Palette with **Ctrl+Shift+P** or **Cmd+Shift+P**. Run **MCP: List Servers**, choose **instapilot**, then **Start** or **Restart**. Review the command before accepting a trust prompt.
4. Open Chat in Agent mode. In the tools picker, enable the InstaPilot tools for this chat. [Verify the connection](#verify-the-connection). If startup fails, choose **Show Output** for the server. [VS Code MCP guide](https://code.visualstudio.com/docs/copilot/customization/mcp-servers)

### Claude Code

With the [Claude Code CLI](https://code.claude.com/docs/en/mcp) installed and signed in, run these commands in a terminal. User scope makes the entry available across your projects.

```sh
claude mcp add --env PILOT_MODE=demo --transport stdio --scope user instapilot -- instapilot serve
claude mcp list
```

Look for `instapilot` in the list. Start a fresh `claude` session, enter `/mcp` to inspect the connection, then [test a tool](#verify-the-connection). Keep the option order shown above so the CLI can distinguish the server name from environment variables.

### Codex CLI

With the [Codex CLI](https://developers.openai.com/codex/mcp) installed and signed in, run these commands in a terminal.

```sh
codex mcp add instapilot --env PILOT_MODE=demo -- instapilot serve
codex mcp list
```

Confirm the list includes `instapilot`. Open a fresh `codex` session and [test a tool](#verify-the-connection). In both CLI examples the first `instapilot` names the entry. Everything after `--` is the program and its argument. If the program cannot be found, use the quoted full executable path after `--` and keep `serve` separate.

### MCP bundle

If your client supports **MCPB with the uv runtime**, you can skip the wheel and manual server registration for that client. Install uv, download [instapilot.mcpb](https://github.com/Thecoder201061/instapilot-instagram-mcp/releases/download/v1.1.0/instapilot.mcpb), open it with the client’s extension installer, review the command and enable it. Allow the first dependency download to finish. [Run the chat test](#verify-the-connection).

The bundle sets demo mode. It does not install the global `instapilot` terminal command. For CLI diagnostics, the sample generator or live setup, install the wheel too. Avoid registering two copies in one client.

### ChatGPT and mobile

This release speaks local stdio. A repository, landing page, registry listing or wheel URL cannot act as a ChatGPT MCP endpoint. The Android app cannot start this executable on your computer. Use a local client above. A separate [ChatGPT integration](https://developers.openai.com/apps-sdk/deploy/connect-chatgpt) requires a supported transport and secure deployment. Keep the workspace and login callback private.

## Verify the connection

Open a new chat with tools enabled. Send this message and review the tool request before allowing it.

> Call InstaPilot’s account_status tool now. Show the returned mode, profile username, timezone and pause state. If the tool is unavailable, say so. Do not run shell commands or schedule anything.

Expand the tool call in the chat. Look for **`mode` = `demo`** and **`profile.username` = `demo`**. The default timezone is `Asia/Kolkata`. A fresh workspace normally reports `paused: false`. Seeing an actual result from the tool confirms that the client launched the server and exchanged messages. A text answer alone cannot confirm the connection.

Next, send this message.

> Call agent_guide, then list_assets and calendar. Tell me what you actually found. Make no changes.

An empty list is valid on a fresh install. Version 1.1.0 advertises **24 tools and 2 prompts**. Clients may filter the list or hide prompts and resources. If the first call fails, [diagnose the connection](#troubleshooting) before setting up Instagram.

## Try a Reel

1. In the demo terminal from step 3, run `instapilot demo`. It creates local media and sample queue entries. Wait for `"status": "simulated"` and a path ending in `overview-demo.html`. Open that file in your browser. The dashboard is a snapshot. Regenerate it with `instapilot dashboard` after changes.
2. Return to the same assistant and send the prompt below.

> Call list_assets. If study0.mp4 and study1.mp4 are present, use inspect_asset on each. Then call render_reel with three seconds from each clip, in that order. Return the output filename. Do not schedule or publish it.

3. Open the returned file in the `assets` folder. Expect a six-second vertical MP4. The terminal demo also generates a captioned 1080 × 1920 Reel and JPEG cover.

| Installation | Default media folder |
| --- | --- |
| Windows wheel or bundle | `%USERPROFILE%\.instapilot\assets` |
| macOS / Linux wheel or bundle | `~/.instapilot/assets` |
| Source checkout | `assets/` in the repository |

To try your own clip, copy it directly into that folder as `clip01.mp4` and ask for `inspect_asset` with the name `clip01.mp4`. Files attached to chat are not automatically copied there. To relocate everything, set `INSTAPILOT_HOME` to the **same absolute parent directory** in the terminal, server environment and worker. Restart each process. Move any existing data separately while processes are stopped.

## What you can do

| Goal | Tools |
| --- | --- |
| Check the workspace | `account_status`, `brand_context`, `agent_guide` |
| Inspect source material | `list_assets`, `inspect_asset`, `find_highlights`, `suggest_silence_cuts` |
| Produce a Reel | `auto_edit`, `subtitle_cues`, `render_reel`, `make_cover` |
| Plan a campaign | `recent_posts`, `performance`, `content_plan`, `next_publishing_slot` |
| Manage the queue | `schedule_campaign`, `calendar`, `cancel_post`, `emergency_pause` |
| Review conversations | `sync_inbox`, `review_inbox`, `draft_reply` |
| Check results | `dashboard_snapshot`, `activity_log` |

### Four workflows for AI agents

[Edit a Reel](skills/reel-editor/SKILL.md) · [Plan a campaign](skills/campaign-planner/SKILL.md) · [Triage the inbox](skills/community-review/SKILL.md) · [Recover a failed post](skills/incident-review/SKILL.md)

The same guides are available through `instapilot://skills`. The host provides the model. A separate worker handles the queue, approved edit recipes, optional exact-match FAQs and periodic analytics.

## Going live

**Connecting an assistant and signing in to Instagram are separate steps.** Keep the demo working until you have a professional Instagram account and a Meta app configured for Instagram Login. Use the installed CLI for these steps. The [full operator checklist](LIVE.md) covers Meta permissions, storage, privacy and deployment. Its `python -m pilot` commands become `instapilot` with the wheel.

1. **Prepare the workspace.** Save [brand.example.json](brand.example.json) as `brand.json` in your InstaPilot home, alongside `assets`. Customize the timezone, voice, limits and replies. Keep `auto_faq` false. Protect the directory because inbox text and reports can contain personal data.
2. **Configure the callback.** Register an exact HTTPS redirect such as `https://your-domain.example/instagram/callback` with your own domain. Forward only that path and its query to `http://127.0.0.1:8765/instagram/callback` on the CLI machine. Disable query logging and caching. This temporary route is for Instagram Login only.
3. **Set the operator environment.** Supply `IG_APP_ID`, `IG_APP_SECRET`, `IG_REDIRECT_URI` and `IG_VERSION` using your private process environment or secret manager. Use the supported version from your app, in `v<number>.0` format. Unset legacy `IG_TOKEN` and `IG_USER_ID`. Leave `IG_ENABLE_WRITES=NO`. Native commands do not load `.env` automatically.
4. **Choose permissions before sign-in.** Start with basic access. For additional approved capabilities set the relevant switches to `YES` — `IG_INSIGHTS`, `IG_COMMENTS`, `IG_DMS` or `IG_REQUEST_PUBLISH`. Reconnect when adding permissions. A switch alone cannot grant Meta approval.
5. **Sign in.** Run `instapilot connect`. Complete the browser flow on Instagram within five minutes. If the browser stays closed, open the one-time URL shown in your private terminal. Check the displayed username and type `y` only for the intended account. Never send passwords, tokens, app secrets or callback URLs to an assistant.
6. **Verify in the terminal.** Set `$env:PILOT_MODE = "live"` in PowerShell or `export PILOT_MODE=live` on macOS/Linux. Run `instapilot doctor` and `instapilot status`. Check `saved_login`, the account ID and username, and confirm writes are disabled. A missing bucket is expected during read-only setup.
7. **Switch the assistant.** Change the server entry’s `PILOT_MODE` from `demo` to `live`. Pass the same `INSTAPILOT_HOME`, `IG_VERSION` and `IG_APP_SECRET` to the server through the host’s private environment controls or a trusted local launcher. Some clients filter inherited variables. Keep secrets out of shared JSON and Git. Keep write access and bucket credentials away from the assistant. Restart the server, repeat `account_status` and verify the returned profile before reading any inbox data. If your host cannot supply secrets privately, stay in demo mode.
8. **Publish only after review.** For live publishing configure [private staging](LIVE.md#publication) with signed HTTPS links. A live `schedule_campaign` creates drafts. Review the media, caption, timezone and job ID with `instapilot queue`. Only if you have permission to publish every asset, including music, run `instapilot approve 5 --rights-cleared` with your actual draft ID in place of `5`. Enable `IG_ENABLE_WRITES=YES` in the trusted worker environment and run one `instapilot worker` on an always-on machine with the same workspace and account. Check `instapilot queue`, `instapilot log` and Instagram for the result.

The worker runs separately from chat. Closing the assistant does not stop the worker. Use `instapilot pause` in the correct account environment to pause new actions and check for operations already in flight. The tests use demo data and mocked Meta requests. Highlight selection uses motion, exposure and detail. Timed subtitles use supplied text. Instagram music catalogue access and automatic transcription are outside this release.

## Troubleshooting

Start with the **first failing step**. If `instapilot status` fails, fix the local installation first. If it works but the assistant cannot call `account_status`, check client startup. If that tool returns demo data, the MCP connection works. Investigate media or Instagram settings separately.

### Installation and client startup

| What you see | What to do |
| --- | --- |
| `uv` is missing or “not recognized” | Reopen the terminal after installation. Run `Get-Command uv` or `command -v uv`. If missing, use the [uv installer](https://docs.astral.sh/uv/getting-started/installation/) for your OS. |
| No compatible Python or dependency resolution failed | Run `uv python install 3.12`. Retry the install with `--python 3.12` immediately after `uv tool install`. Check that the entire wheel URL is on one line. |
| Download timeout, TLS error, proxy failure or 404 | Check access to the [v1.1.0 release](https://github.com/Thecoder201061/instapilot-instagram-mcp/releases/tag/v1.1.0) and Python package index. Check your proxy and certificate settings. Keep TLS verification enabled. |
| Already installed or wrong version | Run `uv tool list` and locate the executable. For a damaged uv installation, close clients, run `uv tool uninstall instapilot-instagram-mcp` and repeat step 2. |
| `spawn instapilot ENOENT`, `WinError 2` or `command not found` | Run `uv tool update-shell`, reopen your terminal and fully restart the app. Use the absolute path from step 3 as `command`. If needed, check `uv tool dir --bin` for `instapilot` or `instapilot.exe`. |
| Works in terminal only | GUI apps may use a different PATH. Use the full executable path, for example `"command": "C:/Users/Alex/.local/bin/instapilot.exe"` with your actual path. Keep `"args": ["serve"]` separate. Use forward slashes or doubled backslashes in Windows JSON. |
| JSON parse error or absent server | Check the correct file, project and profile. Remove comments, duplicate keys and trailing commas. Check for a hidden `.txt` suffix. VS Code uses `servers`. Claude Desktop and Cursor use `mcpServers`. |
| Server exists but has no tools | Enable it, review workspace trust and tool permissions, select an agent with tool access and start a new chat. Check organization policy if controls are disabled. Do not register both the bundle and CLI entry. |
| `instapilot serve` seems frozen | A quiet terminal waiting for MCP input is expected. Press Ctrl+C and let the client launch its own process. Use `instapilot status` for a human-readable check. |
| EOF, connection closed, JSON-RPC parse error or startup timeout | Read the first server error in client logs. Run the exact executable with `doctor`. Use `serve` as the only argument. Remove launcher banners from stdout. For a slow bundle download, install the wheel first and use manual registration instead. |
| `ModuleNotFoundError` or wrong Python | Point the client at the uv-installed executable. A client can discard PYTHONPATH, so use the installed tool instead of relying on imports from a custom folder. For a checkout, follow [source setup](GUIDE.md). |
| Pydantic `IncompleteFieldDefinitionWarning` mentioning `lifespan` | Try `account_status`. If it succeeds, this startup warning did not block the connection. If startup stops, look for the following exception and record the installed version. |
| Access denied, read-only directory or database locked | Use a local writable home owned by your user. Stop duplicate workers and close database editors. Check disk space and permissions before retrying. Keep the database intact. |

### Video and workspace

| What you see | What to do |
| --- | --- |
| `list_assets` is empty or the dashboard differs from chat | Check that terminal, client and worker use the same OS user, mode and home. Copy supported files directly into `assets`. The tool lists at most 300 files. Regenerate the HTML snapshot. |
| `Use an existing flat media filename under assets (max 1 GB)` | Use a regular file such as `clip01.mp4`, no directories, symlinks or URLs. Keep names within 150 characters and files at or below 1,000,000,000 bytes. |
| `ffprobe` missing, `Unknown encoder`, `No such filter: drawtext` or missing font | Install a full FFmpeg build with FFprobe, libx264, AAC, drawtext and a usable system font. Check `ffmpeg -encoders` and `ffmpeg -filters`. Restart the client so its PATH includes the same binaries. Run `instapilot doctor` again. |
| Clip too long, caption outside timeline or no audio stream | Inspect the file first. Keep each start plus duration within the clip, the full timeline within 90 seconds, and each caption end within the output. Silence detection needs an audio stream. |
| Render rejected for publication | Use an H.264 MP4 of at least three seconds for a Reel, JPEG for a photo and 2–10 files for a carousel. Render Story text into the visual. |
| Invalid brand JSON or timezone error | Compare with [brand.example.json](brand.example.json), use a timezone such as `Asia/Kolkata` and restart the worker and server. |

### Login, permissions and scheduling

| What you see | What to do |
| --- | --- |
| `Run demo in demo mode only` or the assistant still reports demo | Check `PILOT_MODE` separately in each process. The bundle pins demo mode. Use the manual CLI entry for live access. |
| Missing `IG_VERSION`, app secret or other variable | Verify the affected process receives the required variables. Restart it after changes. Check presence without printing secret values. |
| Login cancelled, timed out, redirect mismatch or port in use | Run one login attempt at a time. Check port 8765, HTTPS, the exact path, no trailing slash and query forwarding. Start a fresh `instapilot connect` and finish within five minutes. |
| `Run python -m pilot connect first`, expired session or cannot unlock | Check the workspace and original app secret. Run `instapilot connect` again for the correct account, then restart the server and worker. |
| Wrong account, Meta HTTP error or empty inbox | Stop writes. Verify the profile, API version, permissions, access level and polling switches. Reconnect after permission changes. For rate limits, wait before retrying. Both inbox switches off can produce an empty result. |
| `Include timezone offset` | Use a future ISO 8601 timestamp with an explicit offset, for example `2030-01-15T18:30:00+05:30`. Verify the local time in `calendar`. |
| `draft`, `Expected draft`, disabled writes or paused manager | Inspect `instapilot queue` and `instapilot status`. Only a draft can be approved. Check the worker’s mode and write switch. Use `instapilot resume` only after resolving the reason for the pause. |
| Queued but nothing posted, duplicate ID or `missed` | Check the worker, clock and logs. Exact duplicates reuse the earlier job, even if cancelled. Jobs over two hours late become missed. Confirm the original outcome before scheduling a new time. |
| File changed, staging failed, container timeout or `check_remote` | **Check Instagram before retrying.** Inspect `instapilot log`, verify file contents and private staging access. Follow [manual reconciliation](LIVE.md#publication) to record a verified media ID or close a confirmed absent post. |
| Reply blocked or draft rejected | Check the latest inbound item and review state. The local reply window is 23 hours. Sender cooldown and daily limits also apply. See [community management](LIVE.md#community-management). |

### Disconnect or report a problem

- **Remove MCP access** by stopping the server and deleting only its entry, disabling the extension, or running `codex mcp remove instapilot` or `claude mcp remove --scope user instapilot` for the CLI setups above. Restart the client.
- **Disconnect Instagram** by stopping the worker and server, running `instapilot disconnect` in the correct home and revoking the app on Instagram. Uninstalling the tool alone does not revoke access.
- **Report a reproducible issue** with your OS, client version, installation method, failing step, redacted `instapilot doctor` output and first relevant error. Use [GitHub Issues](https://github.com/Thecoder201061/instapilot-instagram-mcp/issues). Remove private paths, usernames, messages, tokens, signed links and login URLs. Never upload the session file, database or full environment.

## Development

See the [source setup and operator guide](GUIDE.md), [agent instructions](AGENTS.md) and [registry manifest](server.json). From a checkout with dependencies installed, run the following checks.

```sh
python -m unittest discover -s tests -v
python tests/connect.py
python scripts/bundle.py --check
```

InstaPilot is an independent project and is unaffiliated with Instagram or Meta.
