// Excerpt from apps/api/src/ai/catalog.ts: the "claude-code" provider entry (add inside PROVIDERS).
  // Development and evaluation only: Claude Code on this machine via tools/claude/bridge.py (no API cost, never in
  // production). CLAUDE_BRIDGE_URL stands in for the key.
  "claude-code": {
    label: "Claude Code (dev bridge)",
    envKey: "CLAUDE_BRIDGE_URL",
    docs: "https://code.claude.com/docs",
    models: [
      { id: "claude-opus-5-5", label: "Claude Opus 5.5 (Claude Code)", note: "Development and evaluation only; uses the signed-in Claude subscription", price: { input: 0, output: 0 }, thinking: { efforts: ALL, off: false, default: "medium" } },
      // for model benchmarks through the bridge (cli/eval.ts run --model)
      { id: "claude-sonnet-5", label: "Claude Sonnet 5 (Claude Code)", note: "Benchmarks only", price: { input: 0, output: 0 }, thinking: { efforts: ALL, off: false, default: "medium" } },
      { id: "claude-sonnet-4-6", label: "Claude Sonnet 4.6 (Claude Code)", note: "Benchmarks only", price: { input: 0, output: 0 }, thinking: { efforts: ALL, off: false, default: "medium" } },
      { id: "claude-haiku-5-5", label: "Claude Haiku 5.5 (Claude Code)", note: "Benchmarks only", price: { input: 0, output: 0 }, thinking: { efforts: ALL, off: false, default: "medium" } },
    ],
  },
};
