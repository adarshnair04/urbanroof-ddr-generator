# UrbanRoof DDR Generator

An AI system that reads two property inspection PDFs — a site observation report and a thermal imaging report — and generates a single structured **Detailed Diagnostic Report (DDR)** with thermal images placed inline under each finding.

Built for the UrbanRoof Applied AI Builder assignment.

---

## Demo

> **Live App →** [yourname-ddr-generator.streamlit.app](https://yourname-ddr-generator.streamlit.app/)
>
> **Sample Output →** [`samples/Final_Diagnostic_Report.pdf`](https://claude.ai/chat/samples/Final_Diagnostic_Report.pdf)

---

## What it does

Upload an inspection report PDF and a thermal report PDF. The system fuses both into one client-ready DDR — merged observations, deduplicated findings, inline thermal images, severity ratings, root cause analysis, and a full missing-information audit.

No manual copy-pasting. No re-reading both documents. One click.

---

## Architecture


```mermaid
graph TD
    classDef input fill:#e1f5fe,stroke:#039be5,stroke-width:2px;
    classDef process fill:#f3e5f5,stroke:#8e24aa,stroke-width:2px;
    classDef ai fill:#fff3e0,stroke:#f57c00,stroke-width:2px;
    classDef output fill:#e8f5e9,stroke:#43a047,stroke-width:2px;

    A1[📄 Inspection Text PDF]:::input --> B
    A2[📸 Thermal Images PDF]:::input --> B

    B(💻 app.py <br/> Streamlit UI & Orchestrator):::process -->|Temporary Files| C
  
    C(⚙️ pdf_processor.py <br/> Base64 Converter):::process -->|Vision Payloads| D
  
    D(🧠 llm_client.py <br/> API Handler & Schema Validator):::process -->|Prompt + Images| E
  
    E{🤖 Claude 4.6 Sonnet <br/> Multimodal Fusion}:::ai -->|Strict JSON| D
  
    D -->|Validated JSON Data| B
  
    B -->|JSON + Source PDFs| F
  
    F(📝 report_generator.py <br/> PDF Compiler):::process -->|Extracts & Injects Images| G
  
    G[📊 Final_Diagnostic_Report.pdf]:::output
```


---

## DDR Output Structure

| Section                           | Content                                                     |
| --------------------------------- | ----------------------------------------------------------- |
| 1. Property Issue Summary         | 2–3 sentence overview of overall site condition            |
| 2. Area-wise Observations         | Per-area merged finding + severity + inline thermal image   |
| 3. Probable Root Cause            | Layered: Primary → Secondary → Contributing → Underlying |
| 4. Severity Assessment            | Overall rating with reasoning referencing specific areas    |
| 5. Recommended Actions            | Split: Immediate / Short term / Long term                   |
| 6. Additional Notes               | Inspector details, checklist flags, contextual info         |
| 7. Missing or Unclear Information | Explicit audit of gaps — never left blank                  |

---

## Stack

| Component      | Tool               | Why                                                               |
| -------------- | ------------------ | ----------------------------------------------------------------- |
| Multimodal AI  | Claude Sonnet 4.6  | Handles mixed image+text at scale, reliable JSON schema adherence |
| PDF extraction | pdf2image + Pillow | Page-level JPEG conversion with size control                      |
| PDF generation | ReportLab          | Programmatic layout with inline image placement                   |
| UI             | Streamlit          | Right tool for a document pipeline demo, fast to deploy           |

---

## Setup

**System requirement: Poppler**

pdf2image needs Poppler installed — it is not a pip package.

```bash
# Ubuntu / Debian / WSL
sudo apt-get install poppler-utils

# macOS
brew install poppler

# Windows
# Download from https://github.com/oschwartz10612/poppler-windows
# Extract and add the bin/ folder to your system PATH
```

**Install Python dependencies**

Python 3.11 recommended.

```bash
pip install -r requirements.txt
```

**Run**

```bash
streamlit run app.py
```

Enter your Anthropic API key in the sidebar when the app opens.

---

## Project Structure

```
urbanroof-ddr-generator/
├── app.py                  # Streamlit UI — upload, trigger, download
├── pdf_processor.py        # PDF → JPEG blocks with page reference labels
├── llm_client.py           # Claude API call + schema validation
├── report_generator.py     # JSON → formatted PDF with inline images
├── requirements.txt
├── prompts/
│   └── ddr_prompt.txt      # System prompt with fusion and output rules
└── samples/
    └── Final_Diagnostic_Report.pdf   # Sample generated output
```

---

## Known Limitations

**Page cap at 10** — Both PDFs are capped at 10 pages to stay within Anthropic's request size limit. The sample thermal PDF had 30 pages; the last 20 were not analyzed. The fix for production is Anthropic's Files API which accepts native PDF uploads with no size constraint.

**Sequential thermal mapping** — Thermal images are matched to inspection areas by page order. If the thermal report is ordered differently from the inspection report, some image-to-area assignments will be wrong. The generated report flags this in Section 7. The proper fix is embedding-based semantic matching between area labels and thermal image captions.

---

## How I would improve it

**Files API** — removes the page cap entirely. Drop-in replacement for the current base64 extraction step, no other code changes needed.

**Semantic thermal matching** — embed area names from the inspection report and captions from the thermal report, match by cosine similarity. Thermal page 8 maps to Master Bedroom because the content says so, not because it is the 8th page.

**Multi-agent pipeline** — split the single LLM call into four agents: inspection extraction, thermal extraction, fusion and deduplication, and a rule-based severity engine. The severity engine uses deterministic logic — active leakage through a structural slab equals Critical, multiple confirmed sources equals High — removing severity from the model's judgment entirely and making it auditable across every report.

---

## Author

**Adarsh Nair**

Computer Engineering, NMIET Pune

[linkedin.com/in/adarshnair04](https://www.linkedin.com/in/adarshnair04) · [github.com/adarshnair04](https://github.com/adarshnair04)
