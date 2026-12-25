"""Load chunk records from the chunks.json file written by the ingestion pipeline."""

from __future__ import annotations

import json
from pathlib import Path

from querydesk.ingestion.models import ChunkRecord


def load_chunks(chunks_path: Path) -> list[ChunkRecord]:
    """Read ``chunks.json`` and return one ChunkRecord per stored chunk."""
    data = json.loads(Path(chunks_path).read_text(encoding="utf-8"))
    return [ChunkRecord(**item) for item in data["chunks"]]
