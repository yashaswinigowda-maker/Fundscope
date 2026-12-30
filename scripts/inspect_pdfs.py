"""Inspect all KSCST SPP PDFs in data/ and summarize pages, text availability, and sample headers."""
import json
from pathlib import Path
import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def inspect_all():
    pdf_files = sorted(DATA_DIR.glob("*.pdf"))
    if not pdf_files:
        # Fallback if user later moves them into data/kscst_spp_pdfs/
        pdf_files = sorted((DATA_DIR / "kscst_spp_pdfs").glob("*.pdf"))

    report = []
    print(f"Found {len(pdf_files)} PDF files\n")
    for pdf_path in pdf_files:
        doc = fitz.open(pdf_path)
        num_pages = len(doc)
        text_pages = 0
        low_text_pages = []
        for idx in range(num_pages):
            txt = doc[idx].get_text("text").strip()
            if len(txt) >= 50:
                text_pages += 1
            else:
                low_text_pages.append(idx + 1)

        sample_text = doc[0].get_text("text").strip()[:800] if num_pages > 0 else ""
        entry = {
            "filename": pdf_path.name,
            "size_bytes": pdf_path.stat().st_size,
            "pages": num_pages,
            "text_pages": text_pages,
            "low_text_pages_count": len(low_text_pages),
            "low_text_pages_sample": low_text_pages[:10],
            "needs_ocr_check": len(low_text_pages) > 0,
            "page1_sample": sample_text,
        }
        report.append(entry)
        doc.close()

        print(
            f"- {pdf_path.name} | {num_pages} pages | "
            f"text={text_pages}, low_text={len(low_text_pages)}"
        )

    out_path = OUT_DIR / "pdf_inspection_report.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved inspection report to {out_path}")


if __name__ == "__main__":
    inspect_all()
