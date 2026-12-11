"""Minimal Ollama HTTP client (standard library only), after selftape-coach's."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable, List, Optional

DEFAULT_URL = "http://127.0.0.1:11434"
Transport = Callable[[str, str, Optional[dict], bool, float], Any]


class OllamaError(Exception):
    pass


def _urllib_transport(base_url: str) -> Transport:
    def transport(method, path, body, stream, timeout):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            base_url + path, data=data, method=method, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 - scheme checked
                return json.load(resp)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:200]
            raise OllamaError("Ollama returned %s for %s: %s" % (e.code, path, detail)) from e
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise OllamaError("Ollama unreachable at %s: %s" % (base_url, e)) from e

    return transport


class Client:
    def __init__(self, base_url: str = DEFAULT_URL, transport: Optional[Transport] = None):
        if not base_url.startswith(("http://", "https://")):
            raise OllamaError("Ollama URL must be http(s), got %r" % base_url)
        self.base_url = base_url.rstrip("/")
        self.transport = transport or _urllib_transport(self.base_url)

    def available(self) -> bool:
        try:
            self.transport("GET", "/api/version", None, False, 3)
            return True
        except OllamaError:
            return False

    def tags(self) -> List[str]:
        return [m["name"] for m in self.transport("GET", "/api/tags", None, False, 10).get("models", [])]

    def generate(
        self, model: str, prompt: str, options: Optional[dict] = None, timeout: float = 300, json_mode: bool = False
    ) -> str:
        body = {"model": model, "prompt": prompt, "stream": False, "options": options or {}}
        if json_mode:
            body["format"] = "json"
        return self.transport("POST", "/api/generate", body, False, timeout).get("response", "")
