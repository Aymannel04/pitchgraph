from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


def find_root(start: Path | None = None) -> Path:
    candidates = [start or Path.cwd(), Path(__file__).resolve()]
    for origin in candidates:
        for folder in [origin, *origin.parents]:
            if (folder / "config" / "config.yaml").is_file():
                return folder
    raise FileNotFoundError("config/config.yaml introuvable")


@dataclass
class Config:
    root: Path
    data: dict[str, Any]

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def path(self, key: str) -> Path:
        folder = self.root / self.data["paths"][key]
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def file(self, folder_key: str, output_key: str) -> Path:
        return self.path(folder_key) / self.data["outputs"][output_key]

    def source_url(self, name: str) -> str:
        src = self.data["source"]
        base = src["base_url"].format(competition=src["competition"], season=src["season"])
        return f"{base}/{name}.csv"


def load_config(path: str | Path | None = None, **overrides: Any) -> Config:
    if path is None:
        root = find_root()
        path = root / "config" / "config.yaml"
    else:
        path = Path(path).resolve()
        root = path.parent.parent
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    for key, value in overrides.items():
        if value is not None:
            data[key] = value
    if data["mode"] not in {"course", "full"}:
        raise ValueError("mode doit valoir 'course' ou 'full'")
    return Config(root=root, data=data)
