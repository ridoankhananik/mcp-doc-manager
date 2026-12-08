# Claude Code Bridge: Windows and Linux Prompt-Size Fix

Nov 20, 2026 · @Monir Zzaman

The Claude Code bridge now passes the system prompt to `claude` in a temp file instead of a command-line argument, so long prompts like the Architect's work on Windows, Linux and macOS. OS-level start-up failures are now reported as their own error type.

## The problem

The bridge used to pass the whole system prompt as one `--system-prompt` argument on the `claude` command line. Operating systems cap how long that can be, and our prompts are far longer.

| OS | Limit | Effect on the old bridge |
| --- | --- | --- |
| Windows | About 32K characters for the whole command line | Architect, Critic and the live test-script agent all fail. `architect_req_to_gherkin.j2` alone is 95 KB, before its partials and `cached_context`. |
| Linux | 128 KB for a single argument | The Architect can fail once its prompt and `cached_context` pass 128 KB. |
| macOS | About 1 MB for the whole command line | Worked, but with little headroom. |

The user prompt was never affected: it already went to `claude` on stdin, which has no size limit.

## What changed

All changes are in `tools/claude/claude_call.py`, plus a small error-mapping change in `bridge.py` and `app/clients/claude_code_client.py`.

1. **System prompt in a temp file.** Each call writes the system prompt to a UTF-8 temp file and passes it with `--system-prompt-file`. The file is deleted when the call ends, including on errors.
2. **Compact schema with a size check.** The JSON schema must stay a command-line argument, because the CLI has no file option for it. It is now sent without extra spaces, and the bridge refuses one over 28,000 characters on Windows or 120,000 elsewhere. The largest schema the agents send today is 3.8 KB (Modify Analysis).
3. **Working folder that exists everywhere.** The bridge runs `claude` in `/tmp` when it exists, and in the system temp folder otherwise (Windows). Saved sessions are keyed by this folder, so it never changes on a given machine.
4. **Full path to the CLI.** `claude` is located with `shutil.which`, so Windows also finds npm's `claude.cmd`. A missing CLI gives a clear "not found on PATH" error.
5. **UTF-8 input and output.** Text to and from `claude` is read and written as UTF-8, so non-English test data is not corrupted by the Windows default encoding.
6. **OS errors reported separately.**

Result: a 156 KB system prompt plus a 200 KB user prompt now produce a 335-character command line.

## Error reporting

An OS failure to start `claude` is a setup problem on the bridge machine, so it is reported as `config_error`, which is not retried. It is kept apart from errors the CLI itself returns.

| What went wrong | Examples | Bridge reply | Service `error_type` | Retried |
| --- | --- | --- | --- | --- |
| The OS could not start `claude` | CLI not installed, command line too long (Linux `E2BIG`, Windows `WinError 206`), permission denied, temp file not writable, schema over the size limit | HTTP 500 with `"kind": "os_error"` | `config_error` | No |
| `claude` ran and failed | Signed out, usage limit reached, invalid model, structured output missing | HTTP 502 | `provider_unavailable` | Yes |
| Malformed request to the bridge | Missing `schema` or `prompt` field | HTTP 400 | `provider_bad_request` | No |
| Bridge not running | Connection refused | No reply | `provider_unavailable`, with a hint to start `tools/claude/bridge.py` | Yes |
| Bridge too slow | No answer within the timeout | No reply | `timeout` | Yes |

The `error_detail` for an OS error starts with `claude-code OS error on the bridge host:` followed by the OS message, so the cause is visible in the job status.

## Setup per OS

The bridge is for development only and uses your own Claude subscription. Run it on your own machine, never on a shared server.

**All platforms**

1. Install Claude Code and sign in by running `claude` and using `/login`.
2. Start the bridge from the repository root and keep that terminal open: `python3 tools/claude/bridge.py` (Windows: `python tools\claude\bridge.py`). It listens on `http://127.0.0.1:8791`.
3. In `.env`, set `CLAUDE_CODE_BRIDGE_ENABLED=true`. Set `CLAUDE_CODE_BRIDGE_URL` to `http://127.0.0.1:8791` when uvicorn runs directly on your machine, or `http://host.docker.internal:8791` when the service runs in Docker (`docker-compose.yml` already sets this for the container).
4. Restart the bridge after pulling bridge changes; it only loads its code at start-up.

**Windows**

- Install Claude Code with the native installer, which gives `claude.exe`. Avoid the npm install: its `claude.cmd` runs through `cmd.exe`, which has its own 8,191-character limit and can corrupt the quote marks in the JSON schema argument.

**Linux**

- No extra steps. The 128 KB per-argument limit no longer applies, because the system prompt goes in a file.

**macOS**

- No extra steps. Behaviour is unchanged.

## How to verify

1. **Bridge is up:** open `http://127.0.0.1:8791/health` in a browser. Expected: `{"ok": true}`.
2. **Unit tests pass:** `uv run pytest tests/clients/ -o addopts=""`. Expected: 168 passed. The bridge is mocked, so this needs no CLI or network.
3. **OS errors are reported clearly:** stop and rename the `claude` command temporarily, then send a request. The job status should show `error_type: config_error` and an `error_detail` starting `claude-code OS error on the bridge host`.
