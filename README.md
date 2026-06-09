# Closing Loop

> The agent that finishes the job — lead in, CRM record + sent email + team
> notification out, no human in the loop.

**Composio Agentic Execution Hackathon — Track 3 (Lead-to-CRM)**

An agent that takes a single LinkedIn URL or pasted profile blob and, with
zero human-in-the-loop on the final step, does all of the following:

1. Creates a **HubSpot** Company record
2. Creates a **HubSpot** Contact record linked to that company
3. Sends a personalized outreach **Gmail**
4. Posts a structured summary to **Slack**

All four actions are real API calls, executed by the agent itself through
Composio. Every step is logged to `logs/run-*.jsonl` — this file is the
"execution trace" deliverable.

---

## Setup

### 1. Install Python deps

```bash
python -m venv .venv
.venv\Scripts\activate           # PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Connect your apps in Composio

Go to https://app.composio.dev and connect (one-time OAuth each):

- **HubSpot** — any account; the free Sales Hub tier works
- **Gmail** — the inbox you want outreach sent *from*
- **Slack** — the workspace you want notifications posted to

After connecting, note your Composio API key from the dashboard.

### 3. Fill in `.env`

```bash
cp .env.example .env
```

Required values:

| Variable | Where to get it |
|---|---|
| `COMPOSIO_API_KEY` | Composio dashboard → Settings → API Keys |
| `ANTHROPIC_API_KEY` | https://console.anthropic.com |
| `COMPOSIO_USER_ID` | The entity id you connected accounts under (default: `default`) |
| `SLACK_CHANNEL_ID` | Right-click a channel in Slack → View channel details → bottom of modal |
| `DEMO_EMAIL_OVERRIDE` | Your own inbox — the agent will route ALL outreach here for safety |

---

## Run

Three input modes:

```bash
# LinkedIn URL
python cli.py --linkedin https://www.linkedin.com/in/satyanadella/

# Pasted profile text (quote it)
python cli.py --text "Jane Doe, VP Engineering at Acme Robotics. Building real-time perception for warehouse autonomy. Previously at Waymo."

# File containing either or both
python cli.py --file leads/jane.txt
```

Typical output:

```
[input] source=linkedin_url url='https://www.linkedin.com/in/jane-doe'
[trace] C:\...\logs\run-20260608-141023-a3f1b2c4.jsonl
[tools] loaded 4 composio tools
[agent] Created HubSpot company "Acme Robotics" and contact "Jane Doe",
        sent personalized outreach to sanatsinghal@gmail.com, posted
        summary to #sales-pipeline.

[done] full execution trace -> C:\...\logs\run-20260608-141023-a3f1b2c4.jsonl
```

---

## What the execution log proves

Each line in `logs/run-*.jsonl` is one event. For a successful run you'll
see at minimum:

- `run_start`
- `llm_turn` (system, user, assistant blocks)
- `tool_call` × 4 — one per HubSpot/Gmail/Slack API hit
- `tool_result` × 4 — Composio's response + latency in ms
- `run_end` — total elapsed time and final agent summary

Grep for `"event":"tool_call"` to count how many real API calls the agent
made. That count answers the rubric's "did it actually execute?" question.

---

## File layout

```
.
├── cli.py                # argparse entry point
├── requirements.txt
├── .env.example
├── README.md
├── src/
│   ├── agent.py          # Claude tool-use loop
│   ├── tools.py          # Composio tool fetching + dispatch
│   ├── prompts.py        # System prompt enforcing autonomous execution
│   ├── lead_parser.py    # Raw input -> structured profile
│   └── logger.py         # JSONL execution-trace writer
└── logs/                 # Generated per-run traces (deliverable #3)
```

---

## Hackathon checklist

- [x] **Composio Usage** — `src/tools.py` is the only execution path
- [x] **Multi-App Logic** — HubSpot + Gmail + Slack (3 distinct apps)
- [x] **Autonomous Execution** — system prompt forbids confirmation;
      the final Slack post fires without any human gate
- [x] **Working prototype** — `python cli.py --linkedin <url>`
- [x] **Source code** — this repo
- [x] **Execution logs** — `logs/run-*.jsonl`

Submission code: `EXECUTE2026`
