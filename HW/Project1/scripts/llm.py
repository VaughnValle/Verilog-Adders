"""Thin LLM client for the Project 1 flow (OpenAI-compatible chat API via Portkey).

Every call is logged (request + raw response, never the key) so the generation
trajectory is preserved as evidence, as the assignment requires.

Configuration (non-secret) lives in Project1/llm_config.json:
    {
      "base_url": "https://api.portkey.ai/v1",
      "model": "...",               # model / catalog slug the course gateway expects
      "portkey_config": null,       # optional Portkey config id (x-portkey-config)
      "portkey_provider": null,     # optional provider / virtual key header
      "temperature": 0.2,
      "max_tokens": 8000,
      "seed": 1234
    }

The API key is read from the PORTKEY_API_KEY env var, or from the file named by
PORTKEY_KEY_FILE (default: HW/portkey_api.txt, which is git-ignored).

Manual mode (LLM_MODE=manual): instead of calling the API, the prompt is written
to <log_prefix>_prompt.md and the script stops; paste the model's answer into
<log_prefix>_response.md and rerun. Useful if the gateway is unavailable.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent          # HW/Project1
CONFIG_FILE = PROJECT / "llm_config.json"
DEFAULT_KEY_FILE = PROJECT.parent / "portkey_api.txt"      # HW/portkey_api.txt (ignored)


class LLMUnavailable(RuntimeError):
    pass


def load_config() -> dict:
    cfg = {
        "base_url": "https://api.portkey.ai/v1",
        "model": None,
        "portkey_config": None,
        "portkey_provider": None,
        "temperature": 0.2,
        "max_tokens": 8000,
        "seed": 1234,
    }
    if CONFIG_FILE.exists():
        cfg.update(json.loads(CONFIG_FILE.read_text()))
    return cfg


def _api_key() -> str:
    key = os.environ.get("PORTKEY_API_KEY")
    if key:
        return key.strip()
    path = Path(os.environ.get("PORTKEY_KEY_FILE", DEFAULT_KEY_FILE))
    if not path.exists():
        raise LLMUnavailable(f"No API key: set PORTKEY_API_KEY or create {path}")
    return path.read_text().strip()


def chat(messages: list[dict], log_prefix: Path) -> str:
    """Send `messages`, log request/response under `log_prefix`, return the text reply."""
    log_prefix.parent.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    prompt_md = "\n\n".join(f"## {m['role']}\n\n{m['content']}" for m in messages)
    (log_prefix.with_name(log_prefix.name + "_prompt.md")).write_text(prompt_md)

    if os.environ.get("LLM_MODE") == "manual":
        resp_file = log_prefix.with_name(log_prefix.name + "_response.md")
        if resp_file.exists() and resp_file.stat().st_size > 0:
            return resp_file.read_text()
        raise LLMUnavailable(
            f"Manual mode: paste the answer to {log_prefix.name}_prompt.md into {resp_file} and rerun.")

    body = {"messages": messages, "max_tokens": cfg["max_tokens"]}
    if cfg.get("temperature") is not None:      # null in llm_config.json = model default
        body["temperature"] = cfg["temperature"]
    if cfg.get("model"):
        body["model"] = cfg["model"]
    if cfg.get("seed") is not None:
        body["seed"] = cfg["seed"]

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "adder-flow/1.0",           # default urllib UA is blocked by Cloudflare
        "x-portkey-api-key": _api_key(),
    }
    if cfg.get("portkey_config"):
        headers["x-portkey-config"] = cfg["portkey_config"]
    if cfg.get("portkey_provider"):
        headers["x-portkey-provider"] = cfg["portkey_provider"]

    meta = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "base_url": cfg["base_url"],
            "request": body, "portkey_config": cfg.get("portkey_config"),
            "portkey_provider": cfg.get("portkey_provider")}
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    t0 = time.time()
    meta["dropped_params"] = []
    while True:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            err = e.read().decode(errors="replace")[:2000]
            # Some models (e.g. Claude Sonnet 5.5 on the NYU gateway) reject sampling params:
            # drop the offending one, record that we did, and retry.
            bad = next((p for p in ("temperature", "seed", "top_p") if p in body and p in err), None)
            if e.code == 400 and bad:
                body.pop(bad)
                meta["dropped_params"].append(bad)
                continue
            meta["error"] = {"status": e.code, "body": err}
            (log_prefix.with_name(log_prefix.name + "_error.json")).write_text(json.dumps(meta, indent=2))
            raise LLMUnavailable(f"HTTP {e.code}: {err[:300]}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            meta["error"] = {"network": str(e)}
            (log_prefix.with_name(log_prefix.name + "_error.json")).write_text(json.dumps(meta, indent=2))
            raise LLMUnavailable(
                f"cannot reach {cfg['base_url']} ({e}). The NYU gateway resolves to a private "
                "address: connect to the NYU VPN (or campus network) and retry.") from None
    meta["request"] = body          # what was actually sent

    meta["elapsed_s"] = round(time.time() - t0, 2)
    meta["response"] = data
    (log_prefix.with_name(log_prefix.name + "_response.json")).write_text(json.dumps(meta, indent=2))
    text = data["choices"][0]["message"]["content"]
    (log_prefix.with_name(log_prefix.name + "_response.md")).write_text(text)
    return text


if __name__ == "__main__":
    # Connectivity check:  python3 scripts/llm.py
    try:
        out = chat([{"role": "user", "content": "Reply with exactly: ok"}],
                   PROJECT / "logs_llm_check" / "ping")
        print("LLM reachable, model replied:", out.strip()[:80])
    except LLMUnavailable as e:
        print("LLM NOT reachable:", e)
        sys.exit(1)
