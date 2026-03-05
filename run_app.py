#!/usr/bin/env python3
"""
DDI Risk Analysis Application

Main entry point for the Drug-Drug Interaction Risk Analyzer.
"""

import os
import sys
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
