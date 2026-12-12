import sys
from pathlib import Path

from agentic_pm.config import get_settings
from agentic_pm.embeddings import get_embeddings
from agentic_pm.ingestion import ingest_file
from agentic_pm.rag_store import SpecStore


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit("usage: python -m agentic_pm.index_demo <file> <question>")
    path, question = sys.argv[1], " ".join(sys.argv[2:])

    settings = get_settings()
    store = SpecStore(settings.database_url, get_embeddings(), dim=settings.embedding_dim)
    store.init_schema()
    project = store.get_or_create_project("sara", "demo")

    count = store.add_document("sara", project, Path(path).name, ingest_file(path))
    print(f"indexed {count} chunks")
    for hit in store.search("sara", project, question, k=3):
        print(f"{hit.score:.3f} | {hit.section_number} | {' > '.join(hit.section_path)}")
        print("   ", hit.text[:120].replace("\n", " "))


if __name__ == "__main__":
    main()
