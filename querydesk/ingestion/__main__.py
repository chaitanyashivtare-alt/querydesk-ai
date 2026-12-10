"""Command-line entry point: ``python -m querydesk.ingestion <pdf> [options]``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .pipeline import IngestionSettings, ingest_pdf


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m querydesk.ingestion",
        description="Extract, clean and chunk a permitted textbook PDF into JSON files.",
    )
    parser.add_argument("pdf", type=Path, help="Path to the PDF file to ingest")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/processed"),
        help="Output folder (default: data/processed)",
    )
    parser.add_argument("--chunk-size", type=int, default=1000, help="Characters per chunk (default: 1000)")
    parser.add_argument("--chunk-overlap", type=int, default=150, help="Overlap in characters (default: 150)")
    parser.add_argument(
        "--chapter-number",
        default=None,
        help="Use this chapter number for all pages instead of detecting headings",
    )
    parser.add_argument("--chapter-title", default=None, help="Chapter title to use with --chapter-number")
    args = parser.parse_args(argv)

    try:
        settings = IngestionSettings(
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
            chapter_number=args.chapter_number,
            chapter_title=args.chapter_title,
        )
        summary = ingest_pdf(args.pdf, args.out, settings)
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Source:            {summary.source}")
    print(f"Pages:             {summary.pages_total} ({summary.pages_with_text} with text)")
    print(f"Chunks:            {summary.chunks_total}")
    if summary.lessons_in_contents:
        print(f"Lessons in contents: {summary.lessons_in_contents}, matched in body: {summary.lessons_matched}")
        for title in summary.lessons_unmatched:
            print(f"  Not found in body: {title}")
    print(f"Output folder:     {summary.output_dir}")
    if summary.pages_with_text < summary.pages_total:
        print("Warning: some pages have no extractable text (scanned or image-only pages).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
