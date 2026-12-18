# InstaPilot · Instagram MCP server

**Turn local clips into a captioned Reel, review it and schedule the approved post from your AI assistant.**

[Official MCP Registry](https://registry.modelcontextprotocol.io/?q=io.github.Thecoder201061%2Finstapilot-instagram-mcp) · [Explore the live demo](https://thecoder201061.github.io/instapilot-instagram-mcp/) · [Install](#install) · [Download the MCP bundle](https://github.com/Thecoder201061/instapilot-instagram-mcp/releases/download/v1.1.0/instapilot.mcpb) · [Live account setup](LIVE.md)

![Tests](https://github.com/Thecoder201061/instapilot-instagram-mcp/actions/workflows/test.yml/badge.svg)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-153e34)
![24 MCP tools](https://img.shields.io/badge/MCP-24_tools-cdf976?labelColor=153e34)
![4 agent skills](https://img.shields.io/badge/Agent_skills-4-cdf976?labelColor=153e34)

> “Take three seconds from each clip, label them Dusk and Tide and export a vertical Reel. Show me the preview before scheduling anything.”

[![Animated InstaPilot dashboard filtering scheduled and simulated posts](docs/demo.gif)](https://thecoder201061.github.io/instapilot-instagram-mcp/#demo)

*Real dashboard recording with simulated account data.* [View the full screenshot](docs/dashboard.png) · [Watch the six-second sample Reel](https://thecoder201061.github.io/instapilot-instagram-mcp/reel.mp4)

## Install

With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, run this single command in a terminal.

```sh
uv tool install https://github.com/Thecoder201061/instapilot-instagram-mcp/releases/download/v1.1.0/instapilot_instagram_mcp-1.1.0-py3-none-any.whl
```

The command installs the Python application and dependencies. Video editing requires **FFmpeg and FFprobe** on your PATH with libx264, AAC, drawtext and a font. If your terminal cannot find the CLI, run `uv tool update-shell` and reopen the terminal.

```sh
instapilot doctor
instapilot demo
```

The demo generates a 1080 × 1920 MP4, a JPEG cover and a local HTML dashboard. It runs without an Instagram account. Open the printed HTML path and use the calendar filter to explore the queue.

## Connect your assistant

In an MCP host that supports local stdio, use this configuration. If your host cannot find the command, use the absolute path from `uv tool dir --bin` followed by the executable name.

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

Alternatively, import the [MCPB release](https://github.com/Thecoder201061/instapilot-instagram-mcp/releases/latest) into a client supporting the uv runtime. The bundle starts in demo mode. First launch may download Python dependencies.

Ask your assistant to run `account_status`, read `agent_guide`, then inspect `list_assets`. Installed projects use `~/.instapilot/` by default. Set `INSTAPILOT_HOME` to an absolute path to move your data. Source checkouts use the repository folder by default. Use the same home for the MCP server and worker.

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

**Demo mode is the default.** To publish, configure a professional Instagram account, Meta app, HTTPS redirect, appropriate permissions and private S3-compatible staging. Copy [brand.example.json](brand.example.json) into your working home as `brand.json` and customize the sample answers. Follow the [live checklist](LIVE.md) before enabling writes.

- Sign in on Instagram with `instapilot connect`. Keep passwords and tokens out of prompts.
- Review live drafts with `instapilot queue`. Only approve content you have the rights to publish. Use `instapilot worker` on an always-on computer for scheduled execution.
- A failed or uncertain publish goes to `check_remote`. Check Instagram before retrying. Use `instapilot pause` to stop new actions.
- Media edits run locally. Live publishing stages files for Meta. The local database can contain customer messages. Protect your working directory and choose a trusted MCP client.

The tests use demo data and mocked Meta requests. Live permissions and publishing depend on your setup. Highlight selection uses motion, exposure and detail. Timed subtitles use supplied text. Instagram music catalogue access and automatic transcription are outside this release.

## Development

See the [source setup and operator guide](GUIDE.md), [agent instructions](AGENTS.md) and [registry manifest](server.json). From a checkout with dependencies installed, run the following checks.

```sh
python -m unittest discover -s tests -v
python tests/connect.py
python scripts/bundle.py --check
```

InstaPilot is an independent project and is unaffiliated with Instagram or Meta.
