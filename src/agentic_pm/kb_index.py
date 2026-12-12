import sys

from agentic_pm.config import get_settings
from agentic_pm.embeddings import get_embeddings
from agentic_pm.kb_store import KnowledgeStore


def main() -> None:
    directory = sys.argv[1] if len(sys.argv) > 1 else "knowledge_base"
    question = " ".join(sys.argv[2:])

    settings = get_settings()
    store = KnowledgeStore(settings.database_url, get_embeddings(), dim=settings.embedding_dim)
    store.init_schema()
    count = store.index_directory(directory)
    print(f"indexed {count} chunks from {len(store.sources())} documents")

    if question:
        for hit in store.search(question, k=3):
            print(f"{hit.score:.3f} | {hit.source} | {' > '.join(hit.section_path)}")


if __name__ == "__main__":
    main()
