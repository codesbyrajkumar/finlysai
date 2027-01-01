from finlysai.config import get_settings
from finlysai.rag.embeddings import get_embeddings
from finlysai.rag.ingestion import get_collection


def retrieve_policies(
    query: str,
    top_k: int = 5,
    max_distance: float = 0.75,
) -> list[dict]:
    if not query.strip() or top_k < 1:
        return []

    collection = get_collection()

    if collection.count() == 0:
        return []

    limit = min(
        top_k,
        get_settings().max_retrieved_chunks,
        collection.count(),
    )

    embedding = get_embeddings().embed_query(query)

    result = collection.query(
        query_embeddings=[embedding],
        n_results=limit,
        where={"customer_id": "mindbank"},
        include=[
            "documents",
            "metadatas",
            "distances",
        ],
    )

    records = []

    for index, (document, metadata, distance) in enumerate(
        zip(
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
            strict=True,
        )
    ):
        if distance > max_distance:
            continue

        records.append(
            {
                "citation": f"S{index + 1}",
                "source": metadata["source"],
                "chunk_index": metadata["chunk_index"],
                "text": document,
                "similarity": round(1.0 - distance, 4),
            }
        )

    return records
