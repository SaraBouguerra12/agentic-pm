from pathlib import Path

from agentic_pm.ingestion.chunker import split_markdown
from agentic_pm.ingestion.models import Chunk
from agentic_pm.ingestion.parser import to_markdown


def ingest_file(path: str | Path, max_chars: int = 1500) -> list[Chunk]:
    """Parse a specification file and return its section-aware chunks."""
    return split_markdown(to_markdown(path), max_chars=max_chars)
