# DDI Risk Analysis Application

A drug-drug interaction (DDI) analysis application that identifies potential risks when taking multiple medications and suggests safer alternatives.

**Focus:** Cardiovascular and Antithrombotic drugs

---

## 🚀 Quick Start (5 minutes)

### Step 1: Clone and Setup

```bash
# Clone the repository
git clone https://github.com/nir-ML/App-DDIRecommendation.git
cd App-DDIRecommendation

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate    # Linux/macOS
# .venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Get DrugBank Data (One-time)

1. Go to [DrugBank](https://go.drugbank.com/) and register (free for academic use)
2. Download **"Full Database"** in XML format
3. Save the file (e.g., `~/Downloads/full database.xml`)

### Step 3: Run the Application

```bash
python run_app.py
```

**First run:** The app will prompt for your DrugBank XML path and build the knowledge graph (~5-10 minutes).

**Subsequent runs:** Starts immediately using the cached knowledge graph.

### Step 4: Open in Browser

Visit: **http://localhost:7860**

---

## Features

| Feature | Description |
|---------|-------------|
| **Interaction Detection** | Identifies DDIs from medication lists |
| **Severity Classification** | Contraindicated, Major, Moderate, Minor |
| **Risk Assessment** | Polypharmacy Risk Index (PRI) scoring |
| **Alternative Recommendations** | Safer therapeutic alternatives (ARS) |
| **Prescription OCR** | Extract drugs from prescription photos |
| **LLM Chat** | Ask questions using local AI (Ollama) |
| **Web Interface** | User-friendly Gradio UI |

---

## Data Licensing

This repository respects data licensing by **not redistributing licensed datasets**:

| Data Source | License | Included | Notes |
|-------------|---------|----------|-------|
| DrugBank XML | Academic License | ❌ No | User provides at runtime |
| Knowledge Graph | Derived from DrugBank | ❌ No | Built at runtime |
| FAERS Data | Public Domain (FDA) | ✅ Yes | Included |
| High-Risk Classes | Public Domain | ✅ Yes | Included |

**Why?** DrugBank's license prohibits redistribution. Each user must obtain their own copy.

---

## Alternative Ways to Specify DrugBank Path

```bash
# Option 1: Command line argument
python run_app.py /path/to/full\ database.xml

# Option 2: Environment variable
DRUGBANK_XML=/path/to/drugbank.xml python run_app.py

# Option 3: Interactive prompt (default)
python run_app.py
# → Enter path when prompted
```

**Rebuild knowledge graph:**
```bash
python run_app.py --rebuild
```

---

## Drug Filter Criteria

The application filters DrugBank to cardiovascular-relevant drugs:

| Category | ATC Code | Examples |
|----------|----------|----------|
| Cardiovascular | C* | Warfarin, Metoprolol, Atorvastatin |
| Antithrombotic | B01* | Aspirin, Clopidogrel, Rivaroxaban |

**Result:** ~4,300 drugs with ~750,000 interactions

---

## System Requirements

- **Python 3.8+**
- **4GB RAM minimum** (8GB recommended for KG build)
- **1.5GB disk space** for DrugBank XML
- **Ollama** (optional - for LLM chat features)

---

## Project Structure

```
App-DDIRecommendation/
├── run_app.py                    # Main entry point
├── app/
│   ├── knowledge_graph.py        # KG loading/querying
│   ├── knowledge_graph_builder.py # Builds KG from DrugBank XML
│   ├── llm_service.py            # Ollama LLM client
│   ├── analysis.py               # Drug analysis
│   └── ui.py                     # Gradio interface
├── external_data/                # Public domain data (included)
│   ├── faers_comprehensive_reports.json
│   └── high_risk_drug_classes_reference.json
├── knowledge_graph_fact_based/   # Generated at runtime (not in repo)
└── data/                         # User provides DrugBank XML here
```

---

## Optional: LLM Chat Support

For AI-powered summaries, install Ollama:

```bash
# Linux
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3

# macOS
brew install ollama
ollama pull llama3
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "DrugBank XML not found" | Download from https://go.drugbank.com/ |
| Memory error during build | Close other apps, need 4GB+ RAM |
| Port 7860 in use | Close other Gradio apps |
| Tesseract not found | Optional - OCR feature disabled |

---

## Disclaimer

**For informational and research purposes only.**

- Not a substitute for professional medical advice
- Consult healthcare providers before medication changes
- Drug interaction data may not be complete

---

## License

Code: Research/Educational use

Data licensing:
- DrugBank - Academic license required (free for academic use)
- FAERS - Public Domain

See [DATA_SOURCES.md](DATA_SOURCES.md) for details.
