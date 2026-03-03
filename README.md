# DDI Risk Analysis Application

A drug-drug interaction (DDI) analysis application that identifies potential risks when taking multiple medications and suggests safer alternatives.

## Features

- **Interaction Detection**: Identifies drug-drug interactions from a list of medications
- **Severity Classification**: Categorizes interactions as Contraindicated, Major, Moderate, or Minor
- **Risk Assessment**: Calculates polypharmacy risk scores (PRI - Polypharmacy Risk Index)
- **Alternative Recommendations**: Suggests safer therapeutic alternatives with ARS scoring
- **Prescription Photo OCR**: Extract drugs from prescription images
- **LLM Chat**: Ask questions about drug interactions using local AI (Ollama)
- **Web Interface**: User-friendly Gradio-based interface

## System Requirements

Before installation, ensure you have:

- **Python 3.8+**
- **4GB RAM minimum**

### Required System Packages

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install -y tesseract-ocr python3-venv

# macOS (with Homebrew)
brew install tesseract

# Fedora/RHEL
sudo dnf install tesseract
```

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/pub-repo-ml/ddi-ai-knowledgeGraph-recommendationSystem.git
cd ddi-ai-knowledgeGraph-recommendationSystem
```

### 2. Run Setup

```bash
chmod +x setup.sh
./setup.sh
```

This will:
- Create a Python virtual environment
- Install Python dependencies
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
# Install system dependencies first (see above)

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Run the application
python run_app.py
```

### Optional: LLM Support

For AI-powered chat features, install Ollama:

```bash
# Linux/macOS
curl -fsSL https://ollama.com/install.sh | sh
ollama serve &  # Start Ollama server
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
ddi-ai-knowledgeGraph-recommendationSystem/
├── run_app.py              # Main entry point
├── main.py                 # Command-line interface
├── requirements.txt        # Python dependencies
├── setup.sh                # Setup script
├── app/                    # Web application modules
│   ├── __init__.py
│   ├── knowledge_graph.py  # Drug data and interaction detection
│   ├── llm_service.py      # LLM client for AI features
│   ├── chat_assistant.py   # Conversational AI assistant
│   ├── analysis.py         # Drug analysis functions
│   ├── report_builder.py   # Report generation
│   └── ui.py               # Gradio web interface
├── modules/                # Additional analysis modules
├── knowledge_graph_fact_based/neo4j_export/  # Drug interaction database
└── data/                   # Sample data files
```

## Requirements

- Python 3.8+
- 4GB RAM minimum
- tesseract-ocr (for prescription photo OCR)
- (Optional) Ollama for LLM chat features

## Disclaimer

This tool is for informational purposes only and should not replace professional medical advice. Always consult healthcare providers before making medication changes.
