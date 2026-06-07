from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from utils.serialization import to_jsonable


class ArtifactStore:
    def __init__(self, base_dir: Path, run_id: str) -> None:
        self.run_dir = base_dir / run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)

    def write_json(self, relative_path: str, payload: Any) -> Path:
        target = self.run_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as handle:
            json.dump(to_jsonable(payload), handle, indent=2, ensure_ascii=True)
        return target
