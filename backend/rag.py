"""Metadata-filtered ChromaDB search with a source-backed local chunk fallback."""
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
CHROMA_DIR = ROOT / "data" / "chroma"
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.jsonl"
COLLECTION_NAME = "kscst_spp_chunks"
MODEL_NAME = "BAAI/bge-small-en-v1.5"
DEFAULT_MAX_DISTANCE = 0.45

_embedder = None
_collection = None
_STOPWORDS = {
    "a", "about", "across", "an", "and", "are", "by", "college", "compare",
    "department", "for", "from", "fund", "funded", "funding", "how", "in",
    "is", "of", "on", "project", "projects", "show", "the", "to", "what",
    "which", "with", "year",
}


@lru_cache(maxsize=1)
def _load_local_chunks() -> List[Dict[str, Any]]:
    if not CHUNKS_PATH.is_file():
        return []
    records = []
    with CHUNKS_PATH.open("r", encoding="utf-8") as source:
        for line in source:
            if line.strip():
                records.append(json.loads(line))
    return records


def _matches_where(metadata: Dict[str, Any], where: Dict[str, Any]) -> bool:
    if "$and" in where:
        return all(_matches_where(metadata, item) for item in where["$and"])
    if "$or" in where:
        return any(_matches_where(metadata, item) for item in where["$or"])
    return all(metadata.get(key) == value for key, value in where.items())


def _search_local_chunks(
    query: str,
    top_k: int,
    where: Dict[str, Any],
    vector_status: str,
) -> Dict[str, Any]:
    try:
        chunks = _load_local_chunks()
    except (OSError, ValueError) as exc:
        return {
            "status": "error",
            "query": query,
            "filters_applied": where,
            "message": f"Unable to read processed PDF chunks ({type(exc).__name__}).",
            "results": [],
            "retriever": "local_keyword_fallback",
            "vector_status": vector_status,
        }
    if not chunks:
        return {
            "status": "unavailable",
            "query": query,
            "filters_applied": where,
            "message": "Processed PDF chunks are not available.",
            "results": [],
            "retriever": "none",
            "vector_status": vector_status,
        }

    terms = [
        term for term in re.findall(r"[a-z0-9]+", query.lower())
        if term not in _STOPWORDS and len(term) > 1
    ]
    ranked = []
    for record in chunks:
        metadata = record.get("metadata") or {}
        if where and not _matches_where(metadata, where):
            continue
        text = str(record.get("text") or "")
        searchable = f"{text} {metadata.get('spp_series', '')} {metadata.get('academic_year', '')}".lower()
        matching = [term for term in terms if term in searchable]
        if terms and not matching:
            continue
        score = sum(min(searchable.count(term), 5) * (1 + min(len(term), 12) / 12) for term in set(matching))
        if terms:
            score += len(set(matching)) / len(set(terms))
        ranked.append((score, record))
    ranked.sort(key=lambda item: item[0], reverse=True)

    results = []
    for score, record in ranked[:top_k]:
        metadata = record.get("metadata") or {}
        similarity = round(min(0.99, score / (score + 3)), 4) if score else 0.0
        results.append({
            "text": record.get("text", ""),
            "source_pdf": metadata.get("source_pdf"),
            "spp_series": metadata.get("spp_series"),
            "academic_year": metadata.get("academic_year"),
            "page_number": metadata.get("page_number"),
            "distance": round(1 - similarity, 4),
            "similarity": similarity,
        })
    if not results:
        return {
            "status": "no_match",
            "query": query,
            "filters_applied": where,
            "message": "No matching official KSCST SPP evidence found in the processed PDF chunks.",
            "results": [],
            "retriever": "local_keyword_fallback",
            "vector_status": vector_status,
        }
    return {
        "status": "ok",
        "query": query,
        "filters_applied": where,
        "results": results,
        "retriever": "local_keyword_fallback",
        "vector_status": vector_status,
    }


def _get_resources():
    """Lazy-load FastEmbed and ChromaDB once to respect Render's 512 MB RAM limit."""
    global _embedder, _collection
    if _embedder is None:
        from fastembed import TextEmbedding
        _embedder = TextEmbedding(model_name=MODEL_NAME)
    if _collection is None:
        import chromadb
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        names = {
            getattr(collection, "name", collection)
            for collection in client.list_collections()
        }
        if COLLECTION_NAME not in names:
            raise FileNotFoundError(f"Chroma collection {COLLECTION_NAME!r} is not indexed.")
        _collection = client.get_collection(name=COLLECTION_NAME)
    return _embedder, _collection


def extract_metadata_filters(query: str) -> Dict[str, Any]:
    """Rule-based extraction of explicit metadata filters from a natural-language query."""
    clauses: List[Dict[str, Any]] = []

    m_series = re.search(r"\b(4[0-9])S\b", query, re.I)
    if m_series:
        clauses.append({"spp_series": f"{m_series.group(1)}S"})

    m_year = re.search(r"\b(20\d{2}-\d{2})\b", query)
    if m_year:
        clauses.append({"academic_year": m_year.group(1)})

    if re.search(r"\bNEFT\b", query, re.I):
        clauses.append({"has_neft_mention": True})

    if re.search(r"\bUC\b|utilization certificate", query, re.I):
        clauses.append({"has_uc_mention": True})

    if not clauses:
        return {}
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def search_chunks(
    query: str,
    top_k: int = 5,
    max_distance: float = DEFAULT_MAX_DISTANCE,
    where_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Retrieve grounded KSCST SPP chunks with metadata pre-filtering and no-match handling."""
    where = where_override if where_override is not None else extract_metadata_filters(query)
    if not CHROMA_DIR.exists():
        return _search_local_chunks(query, top_k, where, "not_configured")

    try:
        embedder, collection = _get_resources()
        query_embedding = list(embedder.embed([query]))[0].tolist()
        kwargs: Dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
        }
        if where:
            kwargs["where"] = where

        raw = collection.query(**kwargs)
    except (FileNotFoundError, ImportError, OSError, RuntimeError, ValueError) as exc:
        return _search_local_chunks(query, top_k, where, f"unavailable:{type(exc).__name__}")
    docs = (raw.get("documents") or [[]])[0]
    metas = (raw.get("metadatas") or [[]])[0]
    dists = (raw.get("distances") or [[]])[0]

    matches = []
    for doc, meta, dist in zip(docs, metas, dists):
        if dist <= max_distance:
            matches.append(
                {
                    "text": doc,
                    "source_pdf": meta.get("source_pdf"),
                    "spp_series": meta.get("spp_series"),
                    "academic_year": meta.get("academic_year"),
                    "page_number": meta.get("page_number"),
                    "distance": round(float(dist), 4),
                    "similarity": round(float(1.0 - dist), 4),
                }
            )

    if not matches:
        suggestion = (
            "Try removing the metadata filter (e.g., academic_year, spp_series, NEFT, or UC)."
            if where
            else "No matching official KSCST SPP evidence found. Try rephrasing with college, department, or SPP series terms."
        )
        return {
            "status": "no_match",
            "query": query,
            "filters_applied": where,
            "message": suggestion,
            "results": [],
            "retriever": "chromadb",
            "vector_status": "ready",
        }

    return {
        "status": "ok",
        "query": query,
        "filters_applied": where,
        "results": matches,
        "retriever": "chromadb",
        "vector_status": "ready",
    }
