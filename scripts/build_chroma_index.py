"""Phase 3 Step 2: Embed chunks with FastEmbed (BAAI/bge-small-en-v1.5, ONNX) and persist in ChromaDB at data/chroma/."""
import json
from pathlib import Path
import chromadb
from fastembed import TextEmbedding

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.jsonl"
CHROMA_DIR = ROOT / "data" / "chroma"
COLLECTION_NAME = "kscst_spp_chunks"
MODEL_NAME = "BAAI/bge-small-en-v1.5"
BATCH_SIZE = 128


def build_index():
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    print(f"Loading FastEmbed model: {MODEL_NAME} (ONNX, CPU)...")
    embedder = TextEmbedding(model_name=MODEL_NAME)

    ids, texts, metadatas = [], [], []
    total = 0

    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            ids.append(rec["id"])
            texts.append(rec["text"])
            metadatas.append(rec["metadata"])

            if len(ids) >= BATCH_SIZE:
                embeddings = [e.tolist() for e in embedder.embed(texts)]
                collection.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)
                total += len(ids)
                print(f"Indexed {total} chunks...")
                ids, texts, metadatas = [], [], []

    if ids:
        embeddings = [e.tolist() for e in embedder.embed(texts)]
        collection.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)
        total += len(ids)

    print(f"\nDone! Stored {total} chunks in ChromaDB at {CHROMA_DIR}")

    # Sample retrieval query aligned to KSCST SPP dataset
    query = "Mysuru college sanctioned project funding and UC status"
    q_emb = list(embedder.embed([query]))[0].tolist()
    results = collection.query(query_embeddings=[q_emb], n_results=3)
    print(f"\nSample query: {query!r}")
    for i, (doc, meta, dist) in enumerate(
        zip(results["documents"][0], results["metadatas"][0], results["distances"][0]), start=1
    ):
        print(f"  {i}. [{meta['spp_series']} | {meta['academic_year']}] {meta['source_pdf']} (p.{meta['page_number']}) dist={dist:.4f}")
        print(f"     {doc[:160].replace(chr(10), ' ')}...")


if __name__ == "__main__":
    build_index()
