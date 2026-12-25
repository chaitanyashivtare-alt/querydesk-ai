import json
from dataclasses import asdict
from pathlib import Path

import pytest

from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.store import load_chunks


def test_load_chunks_reads_the_same_records_that_ingestion_wrote(tmp_path: Path):
    original = [
        ChunkRecord(
            chunk_id="doc-p010-c01",
            source="doc.pdf",
            chapter_number="2",
            chapter_title="Periodic Classification of Element",
            page_number=10,
            chunk_index=1,
            text="Elements and their classification.",
        )
    ]
    path = tmp_path / "chunks.json"
    path.write_text(
        json.dumps(
            {"source": "doc.pdf", "settings": {}, "chunks": [asdict(c) for c in original]},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    assert load_chunks(path) == original


def test_missing_chunks_file_raises_file_not_found(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_chunks(tmp_path / "missing.json")
