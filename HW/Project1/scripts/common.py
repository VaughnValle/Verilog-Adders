"""Shared helpers: architecture config, command execution with logging, pattern I/O."""
from __future__ import annotations

import json
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent   # HW/Project1


@dataclass
class Arch:
    dir: Path
    name: str          # e.g. "KSA"
    top: str           # top-level DUT module, e.g. "KSA16"
    width: int         # operand width (16)
    description: str   # one-paragraph architecture summary given to the LLM for test generation

    @property
    def mask(self) -> int:
        return (1 << self.width) - 1

    @property
    def hexdigits(self) -> int:
        return (self.width + 3) // 4


def load_arch(arch_dir: str | Path) -> Arch:
    d = Path(arch_dir).resolve()
    cfg = json.loads((d / "arch.json").read_text())
    return Arch(dir=d, name=cfg["name"], top=cfg["top"], width=cfg["width"],
                description=cfg.get("description", ""))


def run(cmd: list[str], log: Path, cwd: Path) -> subprocess.CompletedProcess:
    """Run a command, append the exact command line + output to `log`, return the result."""
    log.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    with log.open("a") as f:
        f.write(f"$ (cd {cwd.relative_to(PROJECT) if cwd.is_relative_to(PROJECT) else cwd}; "
                f"{shlex.join(cmd)})\n")
        f.write(p.stdout)
        f.write(p.stderr)
        f.write(f"[exit {p.returncode}]\n\n")
    return p


# ---------------------------------------------------------------- patterns ---

def parse_int(v) -> int:
    if isinstance(v, int):
        return v
    s = str(v).strip().lower().replace("_", "")
    if s.startswith("16'h") or s.startswith("'h"):
        return int(s.split("h", 1)[1], 16)
    return int(s, 0)


def load_patterns(path: Path, arch: Arch) -> list[dict]:
    """Load a pattern file and validate that every operand fits the width."""
    data = json.loads(Path(path).read_text())
    pats = data["patterns"] if isinstance(data, dict) else data
    out = []
    for i, p in enumerate(pats):
        a, b = parse_int(p["a"]), parse_int(p["b"])
        if not (0 <= a <= arch.mask and 0 <= b <= arch.mask):
            raise ValueError(f"{path}: pattern {i} operand out of {arch.width}-bit range: {p}")
        q = dict(p)
        q["a"], q["b"] = a, b
        q.setdefault("id", f"P{i:03d}")
        out.append(q)
    return out


def save_patterns(path: Path, pats: list[dict], arch: Arch, meta: dict | None = None):
    hx = lambda v: f"0x{v:0{arch.hexdigits}X}"
    rows = []
    for p in pats:
        q = dict(p)
        for k in ("a", "b", "expected_sum"):
            if k in q:
                q[k] = hx(q[k])
        rows.append(q)
    doc = {"architecture": arch.name, "width": arch.width, "count": len(rows)}
    if meta:
        doc.update(meta)
    doc["patterns"] = rows
    Path(path).write_text(json.dumps(doc, indent=2) + "\n")


def extract_json(text: str):
    """Pull the first JSON object/array out of an LLM reply (fenced or bare)."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    body = m.group(1) if m else text
    start = min([i for i in (body.find("{"), body.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("no JSON found in LLM reply")
    return json.loads(body[start:body.rfind("}" if body[start] == "{" else "]") + 1])


def extract_verilog(text: str) -> str:
    """Concatenate all ```verilog fenced blocks (or the whole text if none)."""
    blocks = re.findall(r"```(?:verilog|systemverilog|v|sv)?\s*\n(.*?)```", text, re.S)
    return ("\n\n".join(b.strip() for b in blocks) if blocks else text.strip()) + "\n"
