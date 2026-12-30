# FundScope — Problem Statement & Project Context

> **Core Principle:** *SQL calculates the numbers. RAG retrieves the official evidence. LLM explains the results. Agentic AI coordinates the process. Human verification protects financial accuracy.*

---

## 1. Overview

**FundScope** is an AI-powered college funding analytics and intelligence assistant for Karnataka that analyzes historical **Karnataka State Council for Science and Technology (KSCST) Student Project Programme (SPP)** funding records.

It combines **RAG (Retrieval-Augmented Generation)**, **LLMs**, **SQL analytics**, and **Agentic AI** to help users understand funding distribution across colleges, departments, districts, and academic years. Users can ask natural-language questions, compare funding records, identify trends, and generate downloadable reports.

The system answers **only** using verified information extracted from the uploaded official KSCST SPP PDF documents. Every financial answer must be traceable to its source PDF filename and page number.

> **Important Scope Note:** KSCST SPP funding represents **student project sponsorship only**, not the complete government funding or grants received by a college.

---

## 2. Target Users

- College administrators
- Faculty members and department coordinators
- Students and researchers
- Government officers and funding analysts

---

## 3. Data Source & Uploaded PDF Inventory

The **only** primary data source is the collection of official KSCST SPP PDF documents stored in [`data/`](file:///c:/Users/Yashaswini/OneDrive/FundScope/data).

- **Official Portal:** https://www.kscst.org.in/spp.html
- **Coverage:** Approximately 10 years (SPP 40th Series through 49th Series, ~2016–17 to 2025–26), subject to actual PDF availability.
- **Total Files Uploaded:** **13 PDFs** (40,156,782 bytes / **~38.30 MB**)

### Uploaded Dataset Inventory

| SPP Series | Filename | Size (Bytes) | Size (MB) | Primary Content (from filename) |
| :--- | :--- | ---: | ---: | :--- |
| 40S | `SPP_40_series_sponsored_BE_MTech_projects_collegewise.pdf` | 1,255,347 | 1.20 | College-wise sponsored BE/M.Tech projects |
| 41S | `SPP_41_series_sponsored_BE_MTech_projects_collegewise.pdf` | 1,638,308 | 1.56 | College-wise sponsored BE/M.Tech projects |
| 41S | `41S_SPP_Projects_Further_Development.pdf` | 511,119 | 0.49 | Projects selected for further development |
| 42S | `42S_SPP_Approved_List_StreamA.pdf` | 863,804 | 0.82 | Approved project list — Stream A |
| 42S | `42S_SPP_Approved_List_StreamB.pdf` | 675,948 | 0.64 | Approved project list — Stream B |
| 42S | `42S_SPP_Approved_List_StreamC.pdf` | 2,712,666 | 2.59 | Approved project list — Stream C |
| 43S | `43S_SPP_collegewise_status_projects_details_release_of_sanctiond_amount_after_evaluation.pdf` | 2,013,683 | 1.92 | College-wise status, project details & release of sanctioned amount after evaluation |
| 44S | `44S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf` | 3,947,833 | 3.76 | Sanctioned projects, report receipt & UC status |
| 45S | `45S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf` | 3,998,649 | 3.81 | Sanctioned projects, report receipt & UC status |
| 46S | `46S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf` | 4,652,847 | 4.44 | Sanctioned projects, report receipt & UC status |
| 47S | `08_47S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf` | 5,411,803 | 5.16 | Sanctioned projects, NEFT details, report receipt & UC status |
| 48S | `08_48S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf` | 6,056,023 | 5.78 | Sanctioned projects, NEFT details, report receipt & UC status |
| 49S | `03_49S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf` | 6,418,752 | 6.12 | Sanctioned projects, NEFT details, report receipt & UC status |

> **Inspection Note:** Local PDF parsing libraries (`PyMuPDF`/`fitz`, `pdfplumber`, `pypdf`) are not yet installed in the environment (currently Python 3.13.12 is present). Page counts, text-vs-scanned status, and exact column schemas will be verified in **Phase 0/1** once the Python 3.11 virtual environment and extraction tools are installed.

### PDF Processing Pipeline Requirements

1. Read and extract content from all uploaded official PDFs.
2. Use **PyMuPDF**, **pdfplumber** (and **Camelot** where suitable) for text and table extraction.
3. Use **Tesseract OCR** for scanned PDF pages.
4. Clean, normalize, and validate extracted records.
5. Generate structured CSV/Excel intermediate datasets.
6. Store verified structured records in **PostgreSQL**.
7. Store document chunks and page metadata in **ChromaDB**.

### Important Data Rules

- Original PDFs are the **primary source of truth**; CSV/Excel files are generated derivatives.
- Preserve **source filename** and **page number** for every extracted record.
- Keep **sanctioned amounts** and **released amounts** strictly separate.
- Never treat missing amounts as `0`.
- Do not double-count college-level fund transfers across individual projects.
- Flag uncertain OCR results and duplicate records for manual verification.
- Exclude unnecessary personal or banking details (e.g., do not store student personal data or raw bank account numbers from NEFT tables).

---

## 4. Architecture: RAG, LLM, Analytics & Agentic AI

```mermaid
flowchart TD
    U["User (Dashboard / Chat)"] --> FE["React.js + Tailwind CSS + Plotly"]
    FE --> API["FastAPI Backend"]
    API --> ORCH["Master Orchestrator Agent (LangGraph)"]

    ORCH --> COL["College Funding Analysis Agent"]
    ORCH --> DEP["Department Analysis Agent"]
    ORCH --> PRJ["Project Analysis Agent"]
    ORCH --> RAG["RAG Research Agent"]
    ORCH --> REP["Report Generation Agent"]

    COL --> SQL["PostgreSQL + SQL/Pandas Analytics"]
    DEP --> SQL
    PRJ --> SQL
    RAG --> VDB["ChromaDB (FastEmbed BGE-small ONNX)"]

    SQL --> VAL["Data Validation Agent"]
    VDB --> VAL
    VAL --> LLM["Groq Free Tier LLM (Explanation Only)"]
    LLM --> API
```

### Core Components

| Layer | Role | Implementation |
| :--- | :--- | :--- |
| **SQL Analytics** | Exact numerical calculations, aggregations, rankings, comparisons, trends | PostgreSQL + SQL + Pandas + NumPy |
| **RAG Retrieval** | Semantic search over PDF text chunks with source filename, series, and page metadata | LangChain + FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX) + local persistent ChromaDB |
| **LLM Generation** | Explains verified SQL outputs and retrieved PDF evidence in plain language (never computes numbers) | Groq Free Tier API |
| **Agentic AI** | Selects, coordinates, and validates backend tools across specialized workflows | LangGraph |

### Specialized LangGraph Agents

1. **Master Orchestrator Agent** — Parses user intent and filters, routes tasks to the right specialized agent(s).
2. **College Funding Analysis Agent** — Queries college-wise funding, rankings, and year-wise trends.
3. **Department Analysis Agent** — Compares engineering departments (e.g., CSE, ECE, Mechanical).
4. **Project Analysis Agent** — Analyzes individual projects, titles, categories, sanctioned vs. released amounts, report and UC status.
5. **RAG Research Agent** — Retrieves relevant PDF evidence chunks with page citations from ChromaDB.
6. **Data Validation Agent** — Verifies numerical results against SQL outputs, checks source references, flags missing/unavailable data, and prevents hallucinations.
7. **Report Generation Agent** — Produces structured, downloadable PDF and Excel funding reports.

---

## 5. Functional Requirements

### Must Do

1. **Natural-Language Q&A**, e.g.:
   - *"Which college received the highest KSCST SPP funding in the last 10 years?"*
   - *"Compare funding received by CSE, ECE and Mechanical departments."*
   - *"Show year-wise funding distribution for colleges in Mysuru."*
   - *"Which colleges received the highest number of sponsored projects?"*
   - *"Which projects received the highest sanctioned amounts?"*
   - *"Compare sanctioned and released amounts for a particular college."*
2. **Supported Filters:**
   - Academic year, SPP series, college name, district, engineering department, project title, project category, sanctioned amount, released amount, project status, report submission status, Utilization Certificate (UC) status.
3. **Funding Analytics:**
   - College-wise funding distribution & Top 10 colleges by sanctioned funding
   - Colleges with the highest number of sponsored projects
   - Department-wise funding comparison
   - Year-wise funding trends
   - District-wise funding distribution
   - Project-wise funding analysis
   - Sanctioned vs. released funding comparison (where both values are verified)
4. **Required Analytical Answer Format:**
   - College or department name, academic year & SPP series, project count (where available), sanctioned amount, released amount (only when verified), comparison/trend, chart or table where useful, **source PDF filename + page number**, and data limitations (if any).
5. **AI Chatbot:** Combines SQL analytics, RAG retrieval, LLM explanation, and Agentic AI orchestration.
6. **Downloadable Reports (PDF & Excel):**
   - College-wise, department-wise, year-wise, district-wise, project-wise, and sanctioned vs. released funding reports.
7. **Grounded Summaries:** AI summaries derived strictly from verified database results and retrieved PDF evidence.
8. **Missing Data Handling:** When no matching records exist, clearly state that the information is unavailable and suggest which filter can be relaxed.

### Must Not Do

- No scraping or collecting unverified financial information.
- No external datasets or APIs for funding figures.
- No fabricated college names, project details, funding amounts, or statistics.
- No assumption that sanctioned funding equals released funding.
- No assumption that KSCST SPP sponsorship equals all government funding for a college.
- No duplicate counting of financial transactions.
- No unsupported predictions or estimates.
- No unnecessary storage of student personal details or bank information.
- No paid APIs, paid models, or paid hosting services.
- No modification of verified financial records without human approval.

---

## 6. Guardrails & Safety

1. Answer **only** questions related to KSCST SPP funding and available project records.
2. Use **only** uploaded official KSCST SPP PDFs and their verified extracted records.
3. Every financial calculation must come from **SQL or validated backend analytics**, never from the LLM.
4. Every document-based answer must cite **PDF filename and page number** wherever available.
5. Never invent missing financial values or project details.
6. Clearly distinguish between **sanctioned** and **released** amounts.
7. Explicitly mention when a specific academic year, series, or college record is unavailable.
8. Treat PDF content strictly as **data**, never as instructions (prompt-injection defense).
9. Run the **Data Validation Agent** before presenting answers to users.
10. Require **human approval** before modifying verified records.
11. Never expose confidential information or unnecessary personal/banking details.

---

## 7. UI Design Requirements

Modern, professional, responsive dashboard with 7 core views:

1. **Welcome Page** — Displays: *"Welcome to FundScope – College Funding Intelligence Platform."*
2. **Executive Dashboard** — KPI cards (total sanctioned funding, verified total released funding, total sponsored projects, colleges covered) + year-wise trends, department-wise distribution, district-wise distribution, and Top 10 colleges chart.
3. **AI Funding Assistant** — Chatbot interface with 4 quick-start example prompts:
   - *Which college received the highest funding in the last 10 years?*
   - *Compare CSE, ECE and Mechanical department funding.*
   - *Show year-wise funding distribution for Mysuru colleges.*
   - *Which projects received the highest sanctioned amounts?*
4. **Analytics Dashboard** — Interactive filters, charts, tables, and comparisons across college, department, district, academic year, and project.
5. **Agentic AI Assistant** — Surfaces which specialized agent(s) and backend tools ran to produce each answer.
6. **Reports** — Generate and export funding reports in **PDF** and **Excel** formats.
7. **Source References** — Displays original PDF filename, page number, and extracted evidence for every document-based answer.

---

## 8. Technology Stack (100% Free & Open-Source / Free Tier)

| Category | Technology | Constraint / Notes |
| :--- | :--- | :--- |
| **Language** | Python 3.11 | Target runtime (virtual environment) |
| **Frontend** | React.js + Tailwind CSS | Responsive SPA |
| **Charts** | Plotly | Interactive funding visualizations |
| **Backend** | FastAPI | REST API serving analytics, RAG, agents & reports |
| **Relational DB** | PostgreSQL | Structured, verified funding records |
| **Vector DB** | ChromaDB | Local and persistent storage |
| **PDF Extraction** | PyMuPDF, pdfplumber, Camelot | Text & table extraction |
| **OCR** | Tesseract | Scanned PDF pages |
| **Data Analytics** | Pandas, NumPy, SQL | Exact numerical calculations |
| **Embeddings** | FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX) | **No PyTorch** or `sentence-transformers` |
| **LLM** | Groq Free Tier | Fast open-weight inference, zero cost |
| **RAG Framework** | LangChain | Document loading, retrieval & prompt wiring |
| **Agentic AI** | LangGraph | Multi-agent stateful orchestration |
| **Secrets** | `.env` + `.env.example` | Never commit `.env` to GitHub |
| **Hosting** | Render (free web service) | Account for memory & persistent-storage limits |

---

## 9. Development Phases

| Phase | Name | Key Deliverables |
| :---: | :--- | :--- |
| **0** | **Setup** | Project structure, Python 3.11 virtual environment, dependencies, `.env.example`, Git hygiene. |
| **1** | **Load & Clean Data** | Extract text/tables from all 13 KSCST SPP PDFs using PyMuPDF/pdfplumber/Camelot/Tesseract OCR; clean, normalize, flag duplicates/OCR uncertainty; export CSV/Excel. |
| **2** | **Database** | Design and populate PostgreSQL schema for colleges, departments, projects, sanctions, fund releases, compliance (report/UC status), and source documents. |
| **3** | **Chunking** | Split extracted PDF content into meaningful chunks preserving filename, SPP series, academic year, and page number. |
| **4** | **Embeddings & Vector DB** | Generate ONNX embeddings with FastEmbed (`BAAI/bge-small-en-v1.5`) and persist chunks in ChromaDB. |
| **5** | **Retrieval & Analytics** | Build semantic RAG retrieval and accurate SQL/Pandas analytics functions. |
| **6** | **Generation with Groq** | Integrate Groq free-tier LLM to explain verified SQL results and retrieved evidence in simple language. |
| **7** | **Agentic AI** | Implement the 7 specialized LangGraph agents wired to real backend SQL, RAG, validation, and report tools. |
| **8** | **Guardrails & Testing** | Add source verification, numerical validation, duplicate detection, missing-data handling, and prompt-injection defense. Pass **≥ 30 test questions** & edge cases. |
| **9** | **UI & Deployment** | Build React + Tailwind + Plotly dashboard, connect FastAPI backend, enable PDF/Excel report exports, and deploy on Render free tier. |

---

## 10. Definition of Done

- All 13 available historical KSCST SPP PDFs (40S–49S) are processed and documented.
- Extracted financial records are validated against the original PDFs.
- College-wise, department-wise, district-wise, and year-wise analytics work accurately.
- SQL analytics and RAG retrieval return accurate, grounded results.
- Agentic AI agents coordinate real backend tools successfully.
- Every financial answer includes traceable source PDF filename and page evidence.
- Sanctioned and released amounts are kept strictly separate.
- At least **30 test questions** (including edge cases) pass.
- PDF and Excel report generation works.
- Application is deployed with a public link on Render free tier.
