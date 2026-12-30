# FundScope — System Architecture

> **Reference:** [problemStatement.md](file:///c:/Users/Yashaswini/OneDrive/FundScope/docs/problemStatement.md)  
> **Core Principle:** *SQL calculates the numbers. RAG retrieves the official evidence. LLM explains the results. Agentic AI coordinates the process. Human verification protects financial accuracy.*

FundScope is split into two distinct workflows using **100% free and open-source tools / free-tier services**:

1. **Offline PDF Ingestion Pipeline** — Converts the 13 official KSCST SPP PDFs (40S–49S, 3,067 pages, 2016–17 to 2025–26) into validated PostgreSQL tables and persistent ChromaDB vector embeddings.
2. **Online Retrieval & Agentic AI Workflow** — Serves real-time natural-language Q&A, SQL analytics, RAG citations, validation, and PDF/Excel report exports through a FastAPI backend and React dashboard.

---

## 1. Offline PDF Ingestion Workflow

```mermaid
flowchart TD
    A["Official KSCST SPP PDFs<br/>13 files, 40S-49S, 3,067 pages"] --> B["PDF Inspection & Routing<br/>PyMuPDF text check"]
    B --> C1["Digital Text & Tables<br/>PyMuPDF + pdfplumber<br/>Camelot where suitable"]
    B --> C2["Scanned / Low-Text Pages<br/>Tesseract OCR fallback<br/>(0 pages needed in current batch)"]
    C1 --> D["Cleaning, Normalization & Redaction<br/>Separate sanctioned vs. released amounts<br/>Redact IFSC & bank account numbers"]
    C2 --> D
    D --> E["Validation & Flagging<br/>Duplicate detection, missing-data check<br/>Preserve filename & page number"]
    E --> F["Generated Datasets<br/>CSV & Excel in data/processed/<br/>Human review for flagged rows"]
    F --> G1["Structured Storage<br/>PostgreSQL<br/>Colleges, Departments, Projects,<br/>Sanctions, Releases, UC Status"]
    F --> G2["Chunking & Metadata Tagging<br/>LangChain text splitter<br/>PDF filename, series, year, page"]
    G2 --> H["ONNX Embedding Generation<br/>FastEmbed<br/>BAAI/bge-small-en-v1.5<br/>(No PyTorch / sentence-transformers)"]
    H --> I["Vector Storage<br/>ChromaDB (local & persistent)"]
```

### Offline Pipeline Stages

| Stage | Tool(s) | Responsibility |
| :--- | :--- | :--- |
| **1. Source Ingestion** | Official KSCST PDFs (`data/`) | Primary source of truth (40S–49S, ~2016–17 to 2025–26). |
| **2. Extraction** | `PyMuPDF`, `pdfplumber`, `Camelot` | Extracts page text and structured tables while keeping exact `source_pdf` and `page_number`. |
| **3. OCR Fallback** | `Tesseract OCR` | Triggered only on scanned/low-text pages (`< 50` chars). Current batch has **0** low-text pages. |
| **4. Cleaning & Privacy** | `Pandas`, `NumPy`, regex rules | Normalizes names/dates, keeps `sanctioned_amount` and `released_amount` separate, never turns missing values into `0`, and redacts IFSC/bank account numbers. |
| **5. Validation** | Rule-based checks + human review | Flags duplicates, uncertain OCR, and unparsed rows in CSV/Excel (`data/processed/`). |
| **6. Relational Load** | `PostgreSQL` | Stores verified structured records for exact SQL calculations and aggregations. |
| **7. Chunking & Vector Load** | `LangChain`, `FastEmbed`, `ChromaDB` | Splits page text into chunks with metadata (`source_pdf`, `spp_series`, `academic_year`, `page_number`), embeds with `BAAI/bge-small-en-v1.5` (ONNX), and persists locally in ChromaDB. |

---

## 2. Online Retrieval & Agentic AI Workflow

```mermaid
flowchart TD
    U["User<br/>React.js + Tailwind CSS + Plotly"] --> API["FastAPI Backend<br/>REST API & Guardrails"]
    API --> ORCH["Master Orchestrator Agent<br/>LangGraph<br/>Parses intent & filters"]

    ORCH --> COL["College Funding<br/>Analysis Agent"]
    ORCH --> DEP["Department<br/>Analysis Agent"]
    ORCH --> PRJ["Project<br/>Analysis Agent"]
    ORCH --> RAG["RAG Research<br/>Agent"]
    ORCH --> REP["Report Generation<br/>Agent"]

    COL --> SQL["PostgreSQL + SQL / Pandas<br/>Exact numerical calculations"]
    DEP --> SQL
    PRJ --> SQL
    RAG --> VDB["ChromaDB Semantic Search<br/>FastEmbed BAAI/bge-small-en-v1.5"]

    SQL --> VAL["Data Validation Agent<br/>Verifies numbers, citations &<br/>flags missing / unavailable data"]
    VDB --> VAL

    VAL --> LLM["Groq Free Tier LLM<br/>Explains verified results only<br/>(Never computes numbers)"]
    LLM --> OUT["Grounded Response<br/>Answer + Table / Chart +<br/>Source PDF & Page Citations"]
    REP --> EXP["Downloadable Reports<br/>PDF & Excel Exports"]
    OUT --> API
    EXP --> API
```

### Specialized LangGraph Agents

| Agent | Responsibility | Backend Tool(s) |
| :--- | :--- | :--- |
| **Master Orchestrator Agent** | Interprets user intent, extracts filters (year, series, college, district, department, status), and routes work to specialized agents. | LangGraph state graph |
| **College Funding Analysis Agent** | College-wise totals, Top 10 rankings, year-wise trends, and sponsored project counts. | PostgreSQL SQL / Pandas |
| **Department Analysis Agent** | Cross-department funding comparisons (e.g., CSE, ECE, Mechanical). | PostgreSQL SQL / Pandas |
| **Project Analysis Agent** | Project-level lookups, sanctioned vs. released comparison, report & UC status. | PostgreSQL SQL / Pandas |
| **RAG Research Agent** | Retrieves official PDF text chunks and page metadata for evidence and explanations. | ChromaDB + FastEmbed + LangChain |
| **Data Validation Agent** | Cross-checks numbers against SQL outputs, enforces source PDF + page references, checks missing-data messaging, and blocks prompt injection. | Validation rules |
| **Report Generation Agent** | Builds downloadable college, department, year, district, project, and sanctioned-vs-released reports. | Pandas / `openpyxl` / PDF generator |

---

## 3. Data Integrity, Privacy & Guardrails

- **No LLM Math:** All sums, counts, averages, rankings, and comparisons execute in **PostgreSQL SQL / Pandas**.
- **Strict Grounding:** Answers use only verified records from the 13 uploaded KSCST SPP PDFs.
- **Separate Financial Columns:** `sanctioned_amount` and `released_amount` are never merged or assumed equal; missing amounts remain `NULL` (never `0`).
- **No Double Counting:** College-level fund transfers are never multiplied across individual projects.
- **Traceable Citations:** Every analytical and document-based answer includes `source_pdf` and `page_number`.
- **Prompt-Injection Defense:** Retrieved PDF text is treated strictly as untrusted data, never as system instructions.
- **Human-in-the-Loop:** Verified financial records cannot be modified without human approval.
- **Secrets Management:** API keys (e.g., Groq) and DB credentials live in `.env` (documented via `.env.example`, never committed to Git).

---

## 4. Free Technology Stack & Deployment Constraints

| Layer | Technology | Cost |
| :--- | :--- | :--- |
| **Frontend** | React.js + Tailwind CSS + Plotly | Free / Open Source |
| **Backend** | FastAPI (Python 3.11 target) | Free / Open Source |
| **PDF & OCR** | PyMuPDF, pdfplumber, Camelot, Tesseract OCR | Free / Open Source |
| **Relational DB** | PostgreSQL | Free / Open Source |
| **Vector DB** | ChromaDB (local & persistent) | Free / Open Source |
| **Embeddings** | FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX — no PyTorch) | Free / Open Source |
| **RAG & Agents** | LangChain + LangGraph | Free / Open Source |
| **LLM** | Groq API | Free Tier |
| **Analytics & Reports** | Pandas, NumPy, SQL, `openpyxl`, PDF export | Free / Open Source |
| **Hosting** | Render Web Service | Free Tier (memory & ephemeral-storage limits considered) |
