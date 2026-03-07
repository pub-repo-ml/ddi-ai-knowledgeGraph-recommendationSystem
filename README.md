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

- **Python 3.8+**
- **4GB RAM minimum**
- **Git** (for cloning the repository)
- **Ollama + Llama3** (required for LLM chat features - runs locally)

> **Note:** The LLM-powered chat and summary features require Ollama running locally with the Llama3 model. The application calls the Llama3 model via Ollama's local API (`http://localhost:11434`). Without Ollama, the core DDI analysis features still work, but AI chat will be unavailable.

---

## Installation Instructions

### Linux (Ubuntu/Debian)

#### 1. Install Prerequisites

```bash
# Update package list
sudo apt-get update

# Install Python, pip, venv, git, and Tesseract OCR
sudo apt-get install -y python3 python3-pip python3-venv git tesseract-ocr
```

#### 2. Clone and Setup

```bash
# Clone the repository
git clone https://github.com/nir-ML/App-DDIRecommendation.git
cd App-DDIRecommendation

# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

#### 3. Run the Application

```bash
# Make sure virtual environment is activated
source .venv/bin/activate

# Start the web application
python run_app.py
```

Open your browser to: **http://localhost:7860**

---

### Linux (Fedora/RHEL/CentOS)

#### 1. Install Prerequisites

```bash
# Install Python, pip, git, and Tesseract OCR
sudo dnf install -y python3 python3-pip git tesseract
```

#### 2. Clone and Setup

```bash
# Clone the repository
git clone https://github.com/nir-ML/App-DDIRecommendation.git
cd App-DDIRecommendation

# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

#### 3. Run the Application

```bash
source .venv/bin/activate
python run_app.py
```

Open your browser to: **http://localhost:7860**

---

### macOS

#### 1. Install Prerequisites

**Option A: Using Homebrew (Recommended)**

```bash
# Install Homebrew if not installed
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install Python and Tesseract OCR
brew install python tesseract git
```

**Option B: Using Official Python Installer**

1. Download Python from https://www.python.org/downloads/macos/
2. Run the installer
3. Install Tesseract: `brew install tesseract` (requires Homebrew)

#### 2. Clone and Setup

```bash
# Clone the repository
git clone https://github.com/nir-ML/App-DDIRecommendation.git
cd App-DDIRecommendation

# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

#### 3. Run the Application

```bash
source .venv/bin/activate
python run_app.py
```

Open your browser to: **http://localhost:7860**

---

### Windows

#### 1. Install Prerequisites

**Install Python:**
1. Download Python 3.8+ from https://www.python.org/downloads/windows/
2. Run the installer
3. **IMPORTANT:** Check "Add Python to PATH" during installation
4. Click "Install Now"

**Install Git:**
1. Download Git from https://git-scm.com/download/win
2. Run the installer with default settings

**Install Tesseract OCR (Optional - for prescription photo feature):**
1. Download from https://github.com/UB-Mannheim/tesseract/wiki
2. Run the installer
3. Add Tesseract to your PATH (default: `C:\Program Files\Tesseract-OCR`)

#### 2. Clone and Setup

Open **Command Prompt** or **PowerShell**:

```cmd
# Clone the repository
git clone https://github.com/nir-ML/App-DDIRecommendation.git
cd App-DDIRecommendation

# Create virtual environment
python -m venv .venv

# Activate virtual environment (Command Prompt)
.venv\Scripts\activate.bat

# OR Activate virtual environment (PowerShell)
.venv\Scripts\Activate.ps1

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

**Note:** If you get a PowerShell execution policy error, run:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

#### 3. Run the Application

```cmd
# Make sure virtual environment is activated
.venv\Scripts\activate.bat

# Start the web application
python run_app.py
```

Open your browser to: **http://localhost:7860**

---

## Quick Setup Script (Linux/macOS)

For convenience, you can use the automated setup script:

```bash
git clone https://github.com/nir-ML/App-DDIRecommendation.git
cd App-DDIRecommendation
chmod +x setup.sh
./setup.sh
```

This will:
- Create a Python virtual environment
- Install Python dependencies
- Install Ollama for LLM features (optional)
- Download the llama3 model (optional)

---

## LLM Chat Support (Ollama + Llama3)

> **Important:** The LLM features require Ollama running locally with the Llama3 model. The app communicates with Llama3 via Ollama's local REST API on port 11434. No cloud API keys are needed - everything runs on your machine.

To enable AI-powered chat and clinical summary features, install Ollama:

### Linux

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama serve &
ollama pull llama3
```

### macOS

```bash
# Using Homebrew
brew install ollama

# Or using the install script
curl -fsSL https://ollama.com/install.sh | sh

# Start Ollama and download model
ollama serve &
ollama pull llama3
```

### Windows

1. Download Ollama from https://ollama.com/download/windows
2. Run the installer
3. Open Command Prompt and run:
```cmd
ollama serve
ollama pull llama3
```

---

## Command Line Interface

For scripted or command-line usage:

```bash
# Activate virtual environment first
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\Scripts\activate.bat

# Analyze specific drugs
python main.py --drugs "Warfarin,Aspirin,Metoprolol"

# Interactive mode
python main.py --interactive

# Use sample drug combinations
python main.py --sample cardiovascular_basic
```

---

## Troubleshooting

### Common Issues

**"python" or "python3" not found:**
- Ensure Python is installed and added to PATH
- On Windows, try `py` instead of `python`

**Permission denied (Linux/macOS):**
```bash
chmod +x setup.sh
```

**Virtual environment activation fails (Windows PowerShell):**
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**Tesseract not found:**
- Ensure Tesseract is installed and added to PATH
- The OCR feature is optional; the app works without it

**Port 7860 already in use:**
- Another application is using the port
- Close other Gradio apps or change the port in the code

---

## Project Structure

```
ddi-ai-knowledgeGraph-recommendationSystem/
├── run_app.py              # Web application entry point
├── main.py                 # Command-line interface
├── requirements.txt        # Python dependencies
├── setup.sh                # Setup script (Linux/macOS)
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

---

## Disclaimer

This tool is for informational purposes only and should not replace professional medical advice. Always consult healthcare providers before making medication changes.
