import json
import os
import urllib.request
import uuid
from types import SimpleNamespace

BRIDGE_URL = os.getenv("CLAUDE_CODE_BRIDGE_URL", "http://127.0.0.1:8791")

SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "tool_calls": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "input_json": {"type": "string"},
                },
                "required": ["name", "input_json"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["text", "tool_calls"],
    "additionalProperties": False,
}

TOOL_RULES = """You are the assistant in a chat application. The application, not you, runs tools.
Tools the application can run for you (JSON):
{tools}

IMPORTANT RULES:
- You have NO native tool access in this session. Never try to invoke a tool directly and
  never mention permissions, connectors or "no such tool" errors.
- The ONLY way to use a tool is to fill the "tool_calls" array of your JSON reply: set "name"
  to the tool name and "input_json" to its arguments as a JSON string.
- If answering needs information a tool can provide (for example the contents of a document),
  you MUST request the tool in "tool_calls" instead of saying you cannot access it. Leave
  "text" short (e.g. "Let me check.") when requesting tools.
- The application runs the requested tools and sends the output back as TOOL_RESULT lines.
  When TOOL_RESULT lines already answer the question, reply in "text" with an empty "tool_calls".
- Reply ONLY with JSON matching the schema."""


class BridgeMessage:
    def __init__(self, content, stop_reason):
        self.content = content
        self.stop_reason = stop_reason


def _g(block, key):
    return block.get(key) if isinstance(block, dict) else getattr(block, key, None)


class Claude:
    def __init__(self, model: str):
        self.model = model

    def add_user_message(self, messages, message):
        messages.append({"role": "user", "content": message})

    def add_assistant_message(self, messages, message):
        if isinstance(message, BridgeMessage):
            content = [
                {"type": "text", "text": b.text} if b.type == "text"
                else {"type": "tool_use", "id": b.id, "name": b.name, "input": b.input}
                for b in message.content
            ]
        else:
            content = message
        messages.append({"role": "assistant", "content": content})

    def text_from_message(self, message):
        return "\n".join(b.text for b in message.content if b.type == "text")

    def _render(self, messages):
        lines = []
        for m in messages:
            role = m["role"].upper()
            c = m["content"]
            if isinstance(c, str):
                lines.append(f"{role}: {c}")
                continue
            for b in c:
                t = _g(b, "type")
                if t == "text":
                    lines.append(f"{role}: {_g(b, 'text')}")
                elif t == "tool_use":
                    lines.append(f"{role} TOOL_CALL: {_g(b, 'name')} {json.dumps(_g(b, 'input'))}")
                elif t == "tool_result":
                    lines.append(f"TOOL_RESULT: {_g(b, 'content')}")
        return "\n".join(lines)

    def chat(self, messages, system=None, tools=None, **_ignored):
        rules = TOOL_RULES.format(tools=json.dumps(tools or []))
        body = {
            "system": f"{system}\n\n{rules}" if system else rules,
            "prompt": self._render(messages) + "\n\nWrite the assistant's next turn.",
            "schema": SCHEMA,
            "effort": "medium",
            "model": self.model or None,
        }
        req = urllib.request.Request(
            f"{BRIDGE_URL}/generate",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=900) as r:
            out = json.loads(r.read())["output"]

        content = [SimpleNamespace(type="text", text=out["text"])]
        for call in out["tool_calls"]:
            content.append(SimpleNamespace(
                type="tool_use",
                id=f"toolu_{uuid.uuid4().hex[:12]}",
                name=call["name"],
                input=json.loads(call["input_json"] or "{}"),
            ))
        stop = "tool_use" if out["tool_calls"] else "end_turn"
        return BridgeMessage(content, stop)
