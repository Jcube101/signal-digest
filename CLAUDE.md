# Signal Digest — Project Context for Claude

## What this project is
A personal AI agent that monitors a curated list of RSS feeds, filters articles through Job's professional lens, and delivers a weekly digest to his Gmail inbox every Monday at 10 AM IST. Digests are also saved locally to an `archive/` folder.

## Owner
Job Joseph — Principal Program Manager, Revenue Operations. AI PM identity. Builder. Portfolio at job-joseph.com, GitHub at Jcube101.

## Project locations
- **Production (Raspberry Pi 5, headless):** `/home/jcube/projects/signal-digest`
- **Development (Windows):** `C:\Users\jobjo\Github\signal-digest`

## Stack
- **Language**: Python 3.11.9
- **LLM**: Claude via Anthropic API (`claude-opus-5-5`)
- **Libraries**: `anthropic`, `feedparser`, `trafilatura`, `python-dotenv`, `markdown`
- **Delivery**: Gmail via SMTP SSL
- **Scheduler**: systemd timer on Raspberry Pi (production); Windows Task Scheduler via `run_tracker.bat` (development). Additional cron/launchd configs in `scheduler/`.
- **Environment**: `.env` file with `ANTHROPIC_API_KEY`, `EMAIL_ADDRESS`, `EMAIL_PASSWORD`

## Project structure
```
signal-digest/
├── signal_digest/
│   ├── __init__.py
│   ├── fetcher.py       # pulls RSS feeds, filters by date, deduplicates via cache.json, fetches article text for thin feeds
│   ├── agent.py         # Claude reasoning loop — the actual agent
│   └── deliver.py       # HTML email (via markdown library) + local archive
├── scheduler/           # cross-platform scheduler configs (Linux/macOS)
│   ├── cron.md          # Linux cron setup
│   ├── launchd.plist    # macOS LaunchAgent
│   └── systemd/         # Linux systemd service + timer
├── archive/             # weekly digests saved as markdown
├── main.py              # entry point
├── run_tracker.bat      # Windows Task Scheduler trigger — calls venv Python via absolute path, logs to scheduler_log.txt
├── .env                 # API key + email credentials (not committed)
├── cache.json           # URL cache with 21-day TTL — prevents re-surfacing (not committed)
├── scheduler_log.txt    # stdout/stderr from scheduled runs (not committed)
├── CLAUDE.md            # this file
├── spec.md              # architecture, sources, stack
├── roadmap.md           # what's done and what's next
└── learnings.md         # explanation of agent vs script, architecture
```

## How it works
1. `fetcher.py` pulls articles from 18 RSS sources published in the last 7 days, skipping URLs cached in `cache.json` within the last 21 days; uses each entry's richest text (summary or full content), and for thin feeds (Hacker News, TLDR AI, Hugging Face, or any entry under 200 chars) downloads the article page and extracts its main text with `trafilatura`
2. `agent.py` sends all new articles to Claude with a persona-specific system prompt
3. Claude filters ruthlessly, extracts signals as markdown hyperlinks, clusters by theme, writes digest — constrained to only reason over the provided articles
4. `deliver.py` converts markdown to HTML via the `markdown` library, emails it (with "Job's Weekly Signal Digest" heading and date range), saves a `.md` copy to `archive/`
5. **Production (Raspberry Pi 5):** `signal-digest.timer` and `signal-digest.service` (systemd) run the agent every Monday at 10:00 AM IST. **Development (Windows):** Task Scheduler runs `run_tracker.bat` on login; deduplication prevents duplicate deliveries. Output and errors are logged to `scheduler_log.txt`. Other Linux/macOS options are in `scheduler/`.
6. Run `python main.py --dry-run` to test the full pipeline without updating the cache or sending email. Run `python main.py --ignore-cache` to redo a digest that already went out (re-includes cached articles and sends the email)

## RSS Sources (defined in fetcher.py)
| Name | Lens area |
|---|---|
| Simon Willison | Agentic AI — independent analysis |
| Lenny's Newsletter | AI PM — product thinking |
| Hacker News (100+ points) | Builder mindset — high-signal tech news |
| Benedict Evans | AI PM — tech strategy |
| Salesforce Ben | RevOps — CRM / Agentforce |
| Kyle Poyar | RevOps — GTM / growth |
| TLDR AI | Agentic AI — daily AI news |
| Hugging Face Blog | Agentic AI — models and open source |
| Latent Space | Agentic AI / Builder — AI engineering, practitioner depth |
| Import AI | Agentic AI — frontier research synthesis (Jack Clark) |
| Andrew Chen | AI PM — product and growth |
| One Useful Thing | AI PM — applied AI in practice (Ethan Mollick) |
| SaaStr | RevOps — B2B SaaS / GTM strategy |
| Tomasz Tunguz | RevOps — SaaS metrics / GTM benchmarks |
| GitHub Changelog | Builder mindset — platform and tooling updates |
| Ben's Bites | Builder / Agentic AI — practical AI building, new tools |
| RevOps Impact | RevOps — revenue operations practice, forecasting, AI adoption (Jeff Ignacio) |
| The GTM Engineer | RevOps automation / Builder — building GTM systems with AI |

## Job's lens (defined in agent.py system prompt)
- Agentic AI — how agents are built, where they're heading
- AI PM thinking — product decisions, AI-native workflows
- RevOps automation — GTM tooling, CRM intelligence
- Builder mindset — tools, frameworks, open source

## Known limitations / future work
- [ ] Memory — store previous digests and let the agent surface multi-week patterns
- [ ] MCP integration — standardise tools as the project grows
- [ ] Source expansion v2 — X/Twitter accounts, YouTube channels

## Environment setup (fresh machine)
```bash
python -m venv venv
venv\Scripts\activate
pip install -U anthropic feedparser trafilatura python-dotenv markdown  # anthropic 2.x+ needed for claude-opus-5-5 params
```
Add `.env` with:
```
ANTHROPIC_API_KEY=your_key
EMAIL_ADDRESS=your_gmail
EMAIL_PASSWORD=your_app_password
```
