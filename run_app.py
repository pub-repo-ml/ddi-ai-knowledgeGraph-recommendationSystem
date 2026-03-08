#!/usr/bin/env python3
"""
DDI Risk Analysis Application

Main entry point for the Drug-Drug Interaction Risk Analyzer.

This application builds a knowledge graph filtered to cardiovascular and
antithrombotic drugs from the DrugBank XML database.

Data Licensing:
- DrugBank XML: User must provide their own (academic license - free for academic use)
- FAERS data: Public Domain (FDA) - included in repo
- High-risk drug classes: Public domain reference - included in repo

On first run, the application will:
1. Prompt for DrugBank XML path (or use DRUGBANK_XML env variable)
2. Build the filtered knowledge graph (~4000 drugs, ~750K DDIs)
3. Save CSVs to knowledge_graph_fact_based/neo4j_export/
4. Launch the web interface

Subsequent runs will use the existing knowledge graph unless --rebuild is specified.
"""

import os
import sys
import shutil
import gradio as gr

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.knowledge_graph import KnowledgeGraph
from app.llm_service import LLMClient
from app.chat_assistant import NaturalChatAssistant
from app.analysis import (
    identify_drugs_preview,
    extract_drugs_from_narrative,
    extract_drugs_from_image,
    analyze_ddi,
    reanalyze_with_selection
)
from app.ui import create_app


# Global instances
kg = None
llm = None
chat_assistant = None
current_analysis = {}
identified_drugs = {}

# Knowledge graph paths
KG_DIR = "knowledge_graph_fact_based"
KG_DRUGS_FILE = f"{KG_DIR}/neo4j_export/drugs.csv"


def knowledge_graph_exists():
    """Check if knowledge graph CSV files exist"""
    return os.path.exists(KG_DRUGS_FILE) and os.path.getsize(KG_DRUGS_FILE) > 100


def check_and_build_knowledge_graph(force_rebuild=False, drugbank_path=None):
    """
    Check if knowledge graph exists, build from DrugBank XML if not.
    
    Args:
        force_rebuild: If True, rebuild even if KG exists
        drugbank_path: Path to DrugBank XML (if already known)
    
    Returns:
        True if KG is ready, False if user cancelled
    """
    if knowledge_graph_exists() and not force_rebuild:
        print("[OK] Knowledge graph found")
        return True
    
    if force_rebuild:
        print("\nRebuilding knowledge graph...")
    else:
        print("\n[WARNING] Knowledge graph not found")
        print("   The knowledge graph must be built from DrugBank XML.\n")
    
    # Import builder
    from app.knowledge_graph_builder import (
        CardioKnowledgeGraphBuilder,
        get_drugbank_path,
        build_knowledge_graph
    )
    
    # Get DrugBank path from user (or use provided path)
    try:
        if not drugbank_path:
            drugbank_path = get_drugbank_path()
    except KeyboardInterrupt:
        print("\n\nCancelled by user.")
        return False
    
    # Build knowledge graph
    try:
        build_knowledge_graph(drugbank_path, KG_DIR)
        return True
    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        return False
    except Exception as e:
        print(f"\n[ERROR] Building knowledge graph: {e}")
        import traceback
        traceback.print_exc()
        return False


def initialize():
    """Initialize global instances"""
    global kg, llm, chat_assistant
    
    print("Initializing DDI Risk Analyzer...")
    
    # Initialize and load knowledge graph
    print("Loading knowledge graph...")
    kg = KnowledgeGraph()
    load_result = kg.load()
    print(f"Knowledge graph: {load_result}")
    
    # Initialize LLM client
    print("Initializing LLM client...")
    llm = LLMClient()
    
    # Initialize chat assistant (will be created with first analysis)
    chat_assistant = None
    
    print("Initialization complete!")
    return kg, llm


def get_chat_assistant():
    """Get or create chat assistant"""
    global chat_assistant
    if chat_assistant is None:
        chat_assistant = NaturalChatAssistant(kg, llm)
    return chat_assistant


def identify_drugs_preview_fn(drugs_text, progress=gr.Progress()):
    """Wrapper for identify_drugs_preview"""
    return identify_drugs_preview(drugs_text, kg, identified_drugs, progress)


def extract_drugs_from_narrative_fn(narrative, progress=gr.Progress()):
    """Wrapper for extract_drugs_from_narrative"""
    return extract_drugs_from_narrative(narrative, kg, progress)


def extract_drugs_from_image_fn(image, progress=gr.Progress()):
    """Wrapper for extract_drugs_from_image"""
    return extract_drugs_from_image(image, kg, progress)


def analyze_ddi_fn(drugs_text, progress=gr.Progress()):
    """Wrapper for analyze_ddi"""
    global chat_assistant, current_analysis, identified_drugs
    print(f"\n[DEBUG] analyze_ddi_fn called with: {drugs_text}")
    # Clear previous analysis state
    current_analysis.clear()
    identified_drugs.clear()
    print(f"[DEBUG] State cleared, calling analyze_ddi...")
    report = analyze_ddi(drugs_text, kg, llm, current_analysis, identified_drugs, progress)
    print(f"[DEBUG] analyze_ddi returned, report length: {len(report) if report else 0}")
    # Reset chat assistant with new analysis
    chat_assistant = NaturalChatAssistant(kg, llm)
    # Update memory with analysis results
    if current_analysis.get("drugs"):
        chat_assistant.update_memory(
            report=current_analysis.get("report", ""),
            drugs=current_analysis.get("drugs", []),
            risk=current_analysis.get("risk", ""),
            interactions=current_analysis.get("interactions", []),
            alternatives=current_analysis.get("alternatives", {}),
            regimen_pri=current_analysis.get("regimen_pri", {})
        )
    print(f"[DEBUG] Returning report to UI")
    return report


def reanalyze_with_selection_fn(kept_drugs, added_alts, progress=gr.Progress()):
    """Wrapper for reanalyze_with_selection"""
    global chat_assistant
    result = reanalyze_with_selection(kept_drugs, added_alts, kg, llm, current_analysis, identified_drugs, progress)
    # Reset chat assistant with new analysis
    chat_assistant = NaturalChatAssistant(kg, llm)
    # Update memory with analysis results
    if current_analysis.get("drugs"):
        chat_assistant.update_memory(
            report=current_analysis.get("report", ""),
            drugs=current_analysis.get("drugs", []),
            risk=current_analysis.get("risk", ""),
            interactions=current_analysis.get("interactions", []),
            alternatives=current_analysis.get("alternatives", {}),
            regimen_pri=current_analysis.get("regimen_pri", {})
        )
    return result


def main():
    """Main entry point"""
    # Parse command line arguments
    force_rebuild = '--rebuild' in sys.argv or '-r' in sys.argv
    
    # Get DrugBank path from command line (any arg that's not a flag)
    drugbank_path = None
    for arg in sys.argv[1:]:
        if not arg.startswith('-') and (arg.endswith('.xml') or os.path.exists(arg)):
            drugbank_path = arg
            break
    
    # Also check environment variable
    if not drugbank_path:
        drugbank_path = os.environ.get('DRUGBANK_XML')
    
    print("=" * 60)
    print("  DDI Risk Analysis Application")
    print("  Cardiovascular & Antithrombotic Drug Interactions")
    print("=" * 60)
    print()
    
    # Check/build knowledge graph
    if not check_and_build_knowledge_graph(force_rebuild, drugbank_path):
        print("\n[ERROR] Cannot start application without knowledge graph.")
        print("   Please provide DrugBank XML and try again.")
        sys.exit(1)
    
    # Initialize components
    initialize()
    
    # Create Gradio app
    app = create_app(
        kg=kg,
        llm=llm,
        current_analysis=current_analysis,
        identified_drugs=identified_drugs,
        get_chat_assistant=get_chat_assistant,
        identify_drugs_preview_fn=identify_drugs_preview_fn,
        extract_drugs_from_narrative_fn=extract_drugs_from_narrative_fn,
        extract_drugs_from_image_fn=extract_drugs_from_image_fn,
        analyze_ddi_fn=analyze_ddi_fn,
        reanalyze_with_selection_fn=reanalyze_with_selection_fn
    )
    
    # Launch
    print("\nStarting DDI Risk Analyzer web interface...")
    print("Open http://localhost:7860 in your browser\n")
    
    app.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True
    )


if __name__ == "__main__":
    main()
