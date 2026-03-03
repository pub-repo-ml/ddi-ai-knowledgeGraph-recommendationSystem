# DDI Risk Analysis Application

A drug-drug interaction (DDI) analysis application that identifies potential risks when taking multiple medications and suggests safer alternatives.

## Features

- **Interaction Detection**: Identifies drug-drug interactions from a list of medications
- **Severity Classification**: Categorizes interactions as Contraindicated, Major, Moderate, or Minor
- **Risk Assessment**: Calculates polypharmacy risk scores
- **Alternative Recommendations**: Suggests safer therapeutic alternatives based on ATC classification
- **LLM Chat**: Ask questions about drug interactions using local AI (Ollama)
- **Web Interface**: User-friendly Gradio-based interface

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd DDI-Application
```

### 2. Run Setup

```bash
chmod +x setup.sh
./setup.sh
```

This will:
- Create a Python virtual environment
- Install dependencies
- Install Ollama for LLM features (optional)
- Download the llama3 model (optional)

### 3. Start the Application

```bash
source .venv/bin/activate
python run_app.py
```

Open your browser to: **http://localhost:7860**

## Manual Installation

If you prefer manual setup:

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the application
python run_app.py
```

### Optional: LLM Support

For AI-powered chat features, install Ollama:

```bash
# Linux/macOS
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3
```

## Command Line Interface

For scripted or command-line usage:

```bash
source .venv/bin/activate

# Analyze specific drugs
python main.py --drugs "Warfarin,Aspirin,Metoprolol"

# Interactive mode
python main.py --interactive

# Use sample drug combinations
python main.py --sample cardiovascular_basic
```

## Project Structure

```
DDI-Application/
├── ddi_app.py              # Web application (Gradio UI)
├── main.py                 # Command-line interface
├── requirements.txt        # Python dependencies
├── setup.sh               # Setup script
├── modules/               # Core analysis modules
│   ├── orchestrator.py    # Pipeline controller
│   ├── interaction_detector.py
│   ├── severity_classifier.py
│   ├── alternative_finder.py
│   └── ...
├── knowledge_graph_fact_based/neo4j_export/  # Drug interaction database
└── data/                  # Sample data files
```

## Requirements

- Python 3.8+
- 4GB RAM minimum
- (Optional) Ollama for LLM chat features

## Disclaimer

This tool is for informational purposes only and should not replace professional medical advice. Always consult healthcare providers before making medication changes.
