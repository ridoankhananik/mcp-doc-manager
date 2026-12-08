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

TOOL_RULES = """You can call tools. Available tools (JSON):
{tools}

Reply ONLY with JSON matching the schema. Put your message to the user in "text".
To call tools, add entries to "tool_calls" with the tool "name" and its arguments
as a JSON string in "input_json". If no tool is needed, use an empty "tool_calls".
Tool results appear in the conversation as TOOL_RESULT lines."""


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
