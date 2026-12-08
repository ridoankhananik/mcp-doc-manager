// Claude Code on the developer's machine, through tools/claude/bridge.py (the signed-in Claude subscription, no API
// key). For evaluation and development only: it is never configured in production (NODE_ENV=production), and it is
// only as fast as a local `claude -p` call (a few seconds of start-up each).

import { AiIncompleteError, AiProviderError, type AiProvider, type GenerateRequest, type GenerateResult } from "./provider";

export class ClaudeCodeProvider implements AiProvider {
  readonly id = "claude-code";
  private readonly url = process.env.NODE_ENV === "production" ? undefined : process.env.CLAUDE_BRIDGE_URL;

  get configured() {
    return !!this.url;
  }

  async generate(req: GenerateRequest): Promise<GenerateResult> {
    let res: Response;
    try {
      res = await fetch(`${this.url}/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model: req.model, system: req.system, prompt: req.prompt, schema: req.jsonSchema, effort: req.effort }),
        signal: AbortSignal.timeout(900_000),
      });
    } catch (err) {
      throw new AiProviderError(`Claude Code bridge unreachable at ${this.url}: ${(err as Error).message} (run python3 tools/claude/bridge.py)`);
    }
    const body = (await res.json().catch(() => ({}))) as { output?: unknown; model?: string; usage?: { input: number; output: number }; error?: string };
    if (!res.ok) throw new AiProviderError(`Claude Code bridge: ${body.error ?? res.status}`);
    if (body.output == null) throw new AiIncompleteError("Claude Code returned no output");
    return { output: body.output, servedModel: body.model ?? req.model, inputTokens: body.usage?.input ?? 0, outputTokens: body.usage?.output ?? 0 };
  }
}
