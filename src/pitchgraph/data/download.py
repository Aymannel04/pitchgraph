from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from pitchgraph.config import Config


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(url: str, target: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "pitchgraph/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = response.read()
    tmp = target.with_suffix(".part")
    tmp.write_bytes(payload)
    tmp.replace(target)


def download_all(cfg: Config, force: bool = False) -> dict:
    raw = cfg.path("raw")
    log_path = raw / cfg["outputs"]["download_log"]
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {}
    for name in cfg["source"]["files"]:
        target = raw / f"{name}.csv"
        url = cfg.source_url(name)
        if force or not target.exists():
            fetch(url, target)
            log[name] = {"url": url, "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        entry = log.setdefault(name, {"url": url, "downloaded_at": "fichier local, date inconnue"})
        with open(target, encoding="utf-8") as fh:
            entry["rows"] = sum(1 for _ in fh) - 1
        entry["bytes"] = target.stat().st_size
        entry["sha256"] = sha256(target)
    log_path.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    return log
