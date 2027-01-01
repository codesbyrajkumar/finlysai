from functools import lru_cache

import chromadb
from chromadb.config import Settings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from finlysai.config import (
    CHROMA_PATH,
    DATA_DIR,
    get_customer_config,
)
from finlysai.rag.embeddings import get_embeddings


@lru_cache
def get_collection():
    client = chromadb.PersistentClient(
        path=str(CHROMA_PATH),
        settings=Settings(anonymized_telemetry=False),
    )

    return client.get_or_create_collection(
        name="mindbank_policies_v1",
        embedding_function=None,
        metadata={"hnsw:space": "cosine"},
    )


def ingest_policies() -> dict:
    config = get_customer_config()["rag"]

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config["chunk_size"],
        chunk_overlap=config["chunk_overlap"],
    )

    ids = []
    documents = []
    metadata = []
    policy_count = 0

    for path in sorted((DATA_DIR / "policies").glob("*.txt")):
        if path.stat().st_size > config["max_file_size_mb"] * 1024**2:
            raise ValueError(f"Policy too large: {path.name}")

        text = path.read_text(encoding="utf-8").strip()

        if not text:
            continue

        chunks = splitter.split_text(text)
        policy_count += 1

        for index, chunk in enumerate(chunks):
            source_id = f"{path.stem}:{index}"

            ids.append(source_id)
            documents.append(chunk)

            metadata.append(
                {
                    "source": path.name,
                    "chunk_index": index,
                    "customer_id": "mindbank",
                }
            )

    if not documents:
        raise ValueError("No MindBank policy documents found")

    if len(documents) > config["max_chunks"]:
        raise ValueError("Policy chunk limit exceeded")

    embeddings = get_embeddings().embed_documents(documents)
    collection = get_collection()

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadata,
    )

    existing = set(collection.get()["ids"])
    stale = existing - set(ids)

    if stale:
        collection.delete(ids=list(stale))

    return {
        "policies": policy_count,
        "chunks": len(documents),
        "embedding_dimension": len(embeddings[0]),
        "indexed_chunks": collection.count(),
    }


if __name__ == "__main__":
    print(ingest_policies())
