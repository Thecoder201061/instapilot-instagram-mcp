# Running InstaPilot from source

A local Instagram Business content manager with a Python MCP server and a separate background worker. Use the MCP client for creative decisions. The worker handles approved recipes, rendering, scheduling, exact-match FAQ responses and periodic analytics without keeping a chat open.

**Start in demo mode.** The included clips are silent, procedural colour studies. The brand, messages and analytics are examples. This download contains no credentials and does not connect an Instagram account on its own.

## Sign in with Instagram

Once your installation is configured, run `python -m pilot connect`. Enter your username, password and any verification code only on Instagram. Approve the requested permissions and confirm the account in your terminal. InstaPilot stores an encrypted session and handles the token exchange for you. No customer API key or manual token entry is needed.

Self-hosting requires the one-time Meta app and HTTPS setup in LIVE.md. This package does not include a hosted sign-in service.

## First run

Use a desktop or server with Python 3.12, FFmpeg and FFprobe on PATH. The FFmpeg build needs libx264, AAC, drawtext and a usable font. On Ubuntu install ffmpeg, fonts-dejavu-core and python3-venv. On Windows install FFmpeg with its bin folder on PATH. Extract the ZIP first, then open a terminal in the folder containing this README.

macOS or Linux

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pilot doctor
python -m pilot demo
```

Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pilot doctor
.\.venv\Scripts\python.exe -m pilot demo
```

For later commands, use the virtual environment's Python. A false custom_brand result is expected on first run. The demo prints the MP4 and JPEG filenames under assets and writes overview-demo.html. Open the HTML in a browser. It is a snapshot, so regenerate it with `python -m pilot dashboard` after changes.

## Connect any local stdio MCP host

Copy the entry from mcp.example.json into the host's MCP settings. Replace both absolute paths. On Windows use forward slashes in JSON and point command at .venv/Scripts/python.exe. Keep PILOT_MODE set to demo initially. If the host uses another configuration format, supply the same command and single argument. Restart the host and ask it to run account_status. The server uses stdio and opens no HTTP port.

Try asking your assistant

> Inspect study0.mp4 and study1.mp4. Pick the strongest three seconds from each. Make a muted vertical Reel with the hook “Dusk or tide?” and a 4:5 cover. Give me three caption options and recommend an available posting time. Keep this as a preview.

Two prompts, creative_director and inbox_assistant, guide the connected model. Read agent_guide or instapilot://skills for four built-in workflows. Brand context is also available at pilot://brand. No model API key is needed for the deterministic worker. The language model belongs to your MCP host. Use a trusted host as it can read synced customer content.

## Run autopilot

1. Copy brand.example.json to brand.json. Set your own name, time zone, content pillars, tone, approved answers and daily caps. Restart the worker after edits. The example uses Asia/Kolkata.
2. Put trusted source files directly inside assets. Use short filenames with letters, numbers, spaces, underscores, hyphens or periods. Avoid symlinks. Each file must fit within 1 GB.
3. Copy brief.example.json and set clips, hook, caption, grade and time. Use an ISO time with offset or next_slot. Set mute_camera to suppress original audio. Optional soundtrack must name your supplied audio file. One brief produces one Reel.
4. In demo, run the following to authorize the example recipe, render it, inspect the queue, and start continuous operation.

```sh
python -m pilot release brief.example.json --rights-cleared
python -m pilot studio
python -m pilot queue
python -m pilot worker
```

Leave the worker running on an always-on computer. Stop it with Ctrl+C. Running one worker per account is recommended. Its rendering thread checks for new releases every 30 seconds. The main loop checks due posts every 30 seconds, polls enabled inbox sources about every five minutes and refreshes metrics roughly daily. Network or render times can delay a cycle. To run a single cycle use `python -m pilot tick`. Use `python -m pilot pause` to stop new actions and `python -m pilot resume` to restart. An action already sent to Meta cannot be recalled by pausing.

**Authorization has two routes**

- A release authorizes one automatic edit and its eventual publication. The operator selects exact source files, hook, caption, account and scheduling policy before rendering. Changes to source hashes stop the release. Use this route only if you accept automatic shot selection without a final preview.
- For visual approval first, run auto_edit or render_reel, inspect the output, then schedule_campaign. Live jobs start as drafts. Review with `python -m pilot queue` and run `python -m pilot approve 1 2 --rights-cleared` for the specific job IDs. Demo items queue directly. Scheduling does not start the worker.

Use the rights flag only for material you can publish commercially to that account, including the relevant recording, composition, arrangement and video synchronization rights. Editing a local file does not grant publication rights. No songs are bundled, fetched by title or selected from Instagram's catalog.

## Editing and planning

- Run `python -m pilot render timeline.example.json` for a precise timeline. Add soundtrack, audio_start, music_volume, source_volume or snap_cuts as needed. A short track ends naturally. The editor does not invent or extend missing audio. The timeline limit is 90 seconds, 20 shots and 50 timed captions. Images can be held as shots. Grades are clean, vivid, mono and warm. Cuts are hard cuts with optional opening and closing fades.
- find_highlights looks at detail, exposure and motion in a central vertical crop of the first three minutes. The algorithm does not recognize people, product facts or speech. Check framing and captions. suggest_silence_cuts uses volume, so it may keep noise or cut quiet speech. subtitle_cues accepts supplied SRT text. No speech transcription service is connected.
- make_cover outputs a separate 1080 × 1350 JPEG. It does not attach a custom Reel cover through Meta. Photos and carousel images should be JPEG. Reels use MP4. Stories accept JPEG or MP4 with text baked into the visual. The application allows two to ten carousel items. Meta can reject unsupported aspect ratios or duration.
- The worker recommends an hour by median likes, comments, saves and shares per reached account. It requires three measured posts per hour. It defaults to 18:00 local time and leaves a 15-minute buffer for next_slot. The result is a hypothesis to test. The local campaign planner rotates formats and brand pillars.
- To import a calendar, save a JSON array like the following and pass it to `python -m pilot campaign calendar.json`. Update the filename and date first.

```json
[{"kind":"reel","files":["finished.mp4"],"caption":"Which detail stands out?","when":"2027-01-10T19:00:00+05:30"}]
```

## Live operation

Read [LIVE.md](LIVE.md) before enabling writes. A Meta app, authorized Instagram professional account, valid token and private S3-compatible staging bucket are required for this publishing implementation. Real publishing, Meta messaging, cloud staging and container deployment have not been verified with real credentials. No external services are required to run the demo.

## MCP tool directory

| Work | Tools |
| --- | --- |
| Account and brand | account_status, brand_context, recent_posts |
| Media | list_assets, inspect_asset, find_highlights, suggest_silence_cuts, subtitle_cues |
| Production | auto_edit, render_reel, make_cover |
| Strategy | performance, content_plan, next_publishing_slot |
| Operations | schedule_campaign, calendar, cancel_post, emergency_pause |
| Community | sync_inbox, review_inbox, draft_reply |
| Reporting | dashboard_snapshot, activity_log |

## Verification

```sh
python -m unittest discover -s tests -v
python tests/connect.py
```

The first command runs local tests with synthetic fixtures and mocked Meta transport. The second launches a real MCP client and server in demo mode. It checks discovery, resources, prompts, four tool calls and invalid-path rejection. Depending on the installed Pydantic Settings version the SDK may print a lifespan annotation warning to stderr. The tested handshake still succeeds.

## Project map

- pilot/server.py exposes the tools and prompts.
- pilot/core.py owns SQLite state, daily caps, scheduling and inbox policy.
- pilot/media.py and pilot/studio.py implement FFmpeg rendering and releases.
- pilot/meta.py builds Meta requests and stages private objects.
- pilot/strategy.py and pilot/dashboard.py handle analysis and reporting.
- pilot/__main__.py runs the worker and local operator commands.
- data is created locally. Keep it private and back it up. Never commit credentials, media, logs or inbox databases.
