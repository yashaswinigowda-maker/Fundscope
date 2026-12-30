"""Test Phase 4 metadata-filtered retrieval on 3 questions and display top 5 scores."""
from backend.rag import search_chunks

TEST_QUESTIONS = [
    "Mysuru college sanctioned project funding and UC status in 48S",
    "CSE department NEFT details and release of sanctioned amount in 47S",
    "RV College of Engineering sponsored BE projects 40S",
]

if __name__ == "__main__":
    for idx, q in enumerate(TEST_QUESTIONS, start=1):
        print("=" * 72)
        print(f"Q{idx}: {q}")
        resp = search_chunks(q, top_k=5)
        print(f"Status: {resp['status']} | Filters: {resp['filters_applied']}")
        if resp["status"] == "no_match":
            print(f"Message: {resp['message']}")
            continue
        for rank, hit in enumerate(resp["results"], start=1):
            print(
                f"  {rank}. sim={hit['similarity']:.4f} (dist={hit['distance']:.4f}) | "
                f"[{hit['spp_series']} | {hit['academic_year']}] "
                f"{hit['source_pdf']} (p.{hit['page_number']})"
            )
            print(f"     {hit['text'][:140].replace(chr(10), ' ')}...")
