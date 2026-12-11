"""Test doubles: a fake Ollama transport and a call-counting engine."""

import json

from offline_summariser.ollama import OllamaError


class FakeOllama:
    """Answers /api/generate from `replies` (a list used in order, or one string for every call)."""

    def __init__(self, replies=None, models=("mistral:7b-instruct",), up=True):
        self.replies, self.models, self.up, self.calls = replies, list(models), up, []

    def __call__(self, method, path, body, stream, timeout):
        self.calls.append((method, path, body))
        if not self.up:
            raise OllamaError("Ollama unreachable")
        if path == "/api/version":
            return {"version": "0.9.0"}
        if path == "/api/tags":
            return {"models": [{"name": m} for m in self.models]}
        if path == "/api/generate":
            r = self.replies.pop(0) if isinstance(self.replies, list) else self.replies
            return {"response": r if isinstance(r, str) else json.dumps(r), "done": True}
        raise AssertionError(path)

    @property
    def prompts(self):
        return [b["prompt"] for _, p, b in self.calls if p == "/api/generate"]


def partial(tag):
    return {"headline": "h" + tag, "summary": "summary " + tag, "key_points": ["kp " + tag], "action_items": []}


class CountingEngine:
    name = "counting"

    def __init__(self):
        self.maps, self.reduces, self.heads = [], [], []

    def map(self, text, ctx):
        self.maps.append((text, ctx))
        return partial(str(len(self.maps)))

    def reduce(self, partials, ctx):
        self.reduces.append(len(partials))
        out = partial("r%d" % len(self.reduces))
        out["key_points"] = [k for p in partials for k in p["key_points"]]
        return out

    def headlines(self, texts, ctx):
        self.heads.append(len(texts))
        return ["heading %d" % i for i in range(len(texts))]
