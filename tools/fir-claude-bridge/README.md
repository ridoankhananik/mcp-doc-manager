# FIR Claude Code bridge

The bridge lets FIR's API, running in Docker, get AI answers from **Claude Code on your own computer**. It uses your signed-in Claude subscription instead of a paid API key.

Use it for **development and evaluation only**: writing notes, evaluation runs, trying out search. Production never uses it. The API ignores it when `NODE_ENV=production`.

```
FIR API (Docker) ──HTTP──▶ bridge.py (your computer, port 8791) ──▶ claude -p (your Claude login)
```

## What's in this folder

| File | What it does |
|---|---|
| `bridge.py` | A small HTTP server. `GET /health` checks it's up; `POST /generate` runs one AI call. |
| `claude_call.py` | Runs one call through the `claude` command and returns structured JSON. It removes `ANTHROPIC_API_KEY` and similar variables first, so the call can never be charged to an API key by accident. |
| `start-bridge.sh` | Starts the bridge. |
| `check-bridge.sh` | Checks a running bridge with one tiny test call. |
| `fir-integration/` | Copies of the FIR code that talks to the bridge, for reference. They're already in the FIR repo, so you don't need to copy them in (see the last section). |

In the FIR repo, the two Python files live in `tools/claude/`.

## Setup

**1. What you need**
- Python 3.10 or newer (`python3 --version`). Only the standard library is used, so nothing to install.
- The Claude Code CLI, signed in with a Claude plan that includes Claude Code: https://code.claude.com/docs
  ```bash
  claude          # first run: sign in in the browser, then type /exit
  claude -p "hi"  # should print a reply
  ```

**2. Start the bridge**
```bash
./start-bridge.sh
```
It prints `Claude Code bridge on http://127.0.0.1:8791`. Leave it running; Ctrl+C stops it.

To keep it running in the background:
```bash
nohup ./start-bridge.sh > bridge.log 2>&1 &
```

**3. Check it** (in another terminal)
```bash
./check-bridge.sh
```
You should see `health: {"ok": true}` and a short JSON reply in Bangla.

**4. Point FIR at it**
- FIR's `compose.yaml` already sets `CLAUDE_BRIDGE_URL=http://host.docker.internal:8791` and `extra_hosts: host.docker.internal:host-gateway`. Just start FIR with `docker compose up`.
- In the admin panel, go to **AI**, choose the provider **Claude Code (dev bridge)** and a model (Claude Opus 5.5 by default).
- The command-line tools (`dist/cli/eval.js`, `ruling-notes.js`, `duas.js`) use the bridge automatically.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `FIR_CLAUDE_BRIDGE_PORT` | `8791` | Port the bridge listens on |
| `FIR_CLAUDE_BRIDGE_HOST` | `127.0.0.1` | Address it listens on |
| `FIR_CLAUDE_MODEL` | `claude-opus-5-5` | Model used when a request doesn't name one |
| `CLAUDE_BRIDGE_URL` (FIR's API) | `http://host.docker.internal:8791` | Where the API looks for the bridge; set it in `.env` if you change the port |

## Linux

On macOS and Windows, Docker Desktop lets the container reach `127.0.0.1` on your computer. On Linux, `host.docker.internal` points at the Docker bridge address instead, so make the bridge listen there:
```bash
FIR_CLAUDE_BRIDGE_HOST=172.17.0.1 ./start-bridge.sh   # the docker0 address; check with: ip addr show docker0
```

## Safety

- **The bridge has no password.** Anyone who can reach its port can use your Claude subscription. Keep it on `127.0.0.1` (or the Docker bridge address on Linux). Never use `0.0.0.0` on a shared or public network.
- Calls count against your Claude plan's usage limits, just as if you typed them into Claude Code.
- Each call starts `claude -p` with tools turned off (`--tools ""`) and runs it in `/tmp`, so the model can't read or change your files.
- Use it for your own development work on FIR only. It is not a way to serve real users.

## API (for other tools)

```
POST /generate
{"system": "...", "prompt": "...", "schema": {JSON Schema}, "effort": "low|medium|high|xhigh|max", "model": "claude-haiku-5-5"}
→ 200 {"output": {...matches schema...}, "model": "...", "ms": 2124, "usage": {"input": 1334, "output": 75}}
→ 502 {"error": "..."}   Claude Code failed (not signed in, usage limit reached, timeout after 15 minutes)
→ 400 {"error": "..."}   bad request
```

## How FIR uses it (`fir-integration/`)

- `claude-code.ts` is the API's provider adapter (`apps/api/src/ai/providers/claude-code.ts`). It sends each AI request to `CLAUDE_BRIDGE_URL/generate` and is switched off in production.
- `provider.ts` is the interface every provider implements.
- `catalog-entry.ts` is the `claude-code` entry in `apps/api/src/ai/catalog.ts`: its label, the models offered in admin, and a cost of zero.
- `compose-snippet.yaml` is the part of `compose.yaml` that lets the API container reach the bridge.
