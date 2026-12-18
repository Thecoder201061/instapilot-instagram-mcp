# Live account checklist
 
For the installed CLI, replace `python -m pilot` with `instapilot` in these instructions. Store brand.json and assets under ~/.instapilot or INSTAPILOT_HOME. Source installations use the checkout by default.

## One-time operator setup

1. Install the live dependencies and register a professional Instagram Login integration in the Meta developer dashboard. Register an exact HTTPS redirect such as https://your-domain.example/instagram/callback. Configure your HTTPS reverse proxy on the same machine to forward only that path and its query to http://127.0.0.1:8765/instagram/callback. Disable query logging and caching at the proxy. The listener runs only during the five-minute connection window.
2. Export IG_APP_ID and IG_APP_SECRET from the Instagram product settings, plus IG_REDIRECT_URI and IG_VERSION. Keep the secret in a deployment secret manager. Leave IG_TOKEN and IG_USER_ID unset. The native CLI reads process environment variables. Use a trusted private host for this single-account setup.
3. Start with minimum access. Request additional permissions by setting IG_REQUEST_PUBLISH, IG_INSIGHTS, IG_COMMENTS or IG_DMS to YES before connecting. The separate IG_ENABLE_WRITES switch still controls sending and posting.
4. Run `python -m pilot connect` on the proxy host. If a browser does not open, open the one-time Instagram link printed in your private terminal. Never share that link. Complete sign-in on Instagram and confirm the account in the terminal.
5. Set PILOT_MODE=live. The MCP server and worker must use the same data directory, IG_APP_SECRET and IG_VERSION. Restart both after a change. Use the native CLI on the host for connection even if the worker runs under Compose. Make sure only the trusted worker user can read the saved session. Run `python -m pilot status` to verify the account.
6. Reconnect when the session expires or permissions change. To disconnect, stop all processes, run `python -m pilot disconnect` and revoke the app in Instagram. This removes the local login only. The encrypted session uses a key derived from the app secret, so keep the secret separate from backups. No password is stored.

## Connect read-only first

Use the Instagram API with Instagram Login for a professional account. This is a single-account local adapter. It does not implement a hosted OAuth onboarding service, token renewal, paid advertising, follow automation, arbitrary outbound DMs or scraping.

1. In the Meta developer dashboard configure Instagram Login for your app. Use an authorized test account first. Complete the applicable Meta review and access requirements for the accounts you serve. The connect command obtains the token automatically. Never enter your Instagram password in this software or paste a token into chat.
2. Request only the capabilities you need. Check the current dashboard for scope names and availability. Typical permissions are instagram_business_basic, instagram_business_content_publish, instagram_business_manage_insights, instagram_business_manage_comments and instagram_business_manage_messages.
3. Install `python -m pip install -r requirements-live.txt`. Copy brand.example.json to brand.json, replace sample text and keep auto_faq false during setup.
4. Set the following variables using your process supervisor, terminal environment or secret manager. Native Python does not automatically read .env. Docker Compose reads the local .env file. Set the same account and mode for your MCP host and worker. Reserve bucket credentials and IG_ENABLE_WRITES for the operator and worker.
5. Run `python -m pilot doctor`, then `python -m pilot status`. Check the returned username and ID. Check `python -m pilot analytics` and `python -m pilot sync` before enabling writes. Verify the token is valid and renew it before expiry. An empty inbox is normal when both polling switches are off.

| Variable | Value |
| --- | --- |
| PILOT_MODE | live for the real account, demo by default |
| IG_USER_ID | Legacy manual configuration only. Numeric Instagram account ID associated with your token |
| IG_VERSION | Supported Graph API version in your Meta app, formatted as v followed by a number and .0 |
| IG_TOKEN | Legacy manual configuration only. Authorized token for Instagram Login |
| IG_COMMENTS, IG_DMS | Set each to YES to poll the corresponding source |
| IG_ENABLE_WRITES | Leave NO for read-only testing. Set YES only when ready to publish or respond |
| S3_BUCKET | Private staging bucket name |
| AWS_DEFAULT_REGION | Region required by the bucket |
| S3_ENDPOINT | Optional HTTPS service endpoint for an S3-compatible provider |
| AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY | Use a restricted credential or the AWS SDK's workload role instead |

## Publication

Configure a private bucket whose signed HTTPS links Meta can fetch. Limit the worker to object writes and reads under instapilot/ and configure a lifecycle rule to expire staging objects after an appropriate period, for example one day. The worker creates two-hour presigned links. Staged objects remain until your bucket lifecycle removes them.

Set IG_ENABLE_WRITES to YES in the worker environment and restart the worker. Test one approved photo on a test account before approving batches. The worker creates media containers, waits for processing, calls media_publish, and records the returned ID. An error or uncertain response puts the job in check_remote. Do not post it again until you inspect Instagram and the activity log.

- `python -m pilot queue` lists recent jobs and `python -m pilot log` shows container checkpoints.
- `python -m pilot cancel 5` cancels a queued or draft job.
- `python -m pilot reconcile 5 123456789` records a manually verified publication ID.
- `python -m pilot reconcile 5 absent` closes a failed job after confirming no post exists. Schedule a fresh time if still needed.
- A queued job more than two hours overdue becomes missed. A running job without an update for an hour is flagged for checking. Exact duplicate schedules are suppressed, including cancelled ones. Use a new scheduled time when resubmitting. A release with the same recipe, source hashes and account is processed once. Check .failed files under data/releases-ACCOUNT and the log before authorizing a revised brief.
- Changes to brand.json require a worker restart. Changes to approved files invalidate their hashes. Each account has a separate SQLite database. Use separate installation folders if different operators should not share media.

## Community management

Use `python -m pilot sync` to fetch a bounded recent inbox. It examines up to five recent posts, 40 top-level comments each and 20 conversations with the latest 10 messages. It tracks the newest inbound message in each returned conversation. This is polling, so high-volume activity can be missed. Recheck Instagram before responding to older items.

- The local reply window is 23 hours after the inbound event. A one-hour sender cooldown and daily cap apply. Use platform rules and recipient consent even when the local check passes.
- To enable routine automation, set auto_faq to true and configure exact question-to-answer mappings. Matching ignores case, extra whitespace and trailing question marks, periods or exclamation points. Avoid putting payments, returns, sensitive information or unverified claims in automatic answers.
- Unmatched items stay in review. The MCP client can save a draft. Run `python -m pilot send-draft dm_EXAMPLE` to inspect and confirm it. Use an actual ID from sync. A direct manual response uses `python -m pilot reply dm_EXAMPLE "Your answer"`. Only respond to existing inbound events.
- For comments use `python -m pilot hide comment_EXAMPLE` or `python -m pilot unhide comment_EXAMPLE`. Moderation and sending require the write switch in the operator process.
- Check sending or check_remote events manually before taking further action. The worker never retries a potentially delivered reply automatically.

## Privacy and deployment

Inbox text and captions are stored in local SQLite without application-level encryption. Use an encrypted disk, restricted filesystem permissions and a retention policy. Keep the database, HTML reports and terminal output private. Run one worker per installation and avoid giving a connected model general shell or filesystem write access to this installation. The local CLI and release directory form a trusted operator boundary. Do not run untrusted files through an outdated FFmpeg build.

For optional Docker operation copy .env.example to .env and brand.example.json to brand.json. Create assets and data, ensure container user 10001 can read and write those folders, then run `docker compose up --build -d`. Use `docker compose exec worker python -m pilot status` to verify the settings. The Compose service runs the worker. Run the stdio server separately. Avoid concurrent editing of the SQLite database across network filesystems.

## Platform references

- [Meta Instagram Platform](https://developers.facebook.com/docs/instagram-platform/)
- [Meta Instagram API collection](https://www.postman.com/meta/instagram/collection/6yqw8pt/instagram-api)
- [Meta messaging policies and response window](https://developers.facebook.com/docs/messenger-platform/send-messages/)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
