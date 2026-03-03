"""
UI Module

Gradio web interface for the DDI Risk Analysis Application.
"""

import gradio as gr
from .llm_service import LLMClient


def extract_text_from_message(msg):
    """Extract plain text from various Gradio 6 message formats"""
    if msg is None:
        return ""
    if isinstance(msg, str):
        return msg
    if isinstance(msg, dict):
        # Check for 'content' key (standard format)
        if 'content' in msg:
            content = msg['content']
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                # Content might be list of parts
                texts = []
                for part in content:
                    if isinstance(part, str):
                        texts.append(part)
                    elif isinstance(part, dict) and 'text' in part:
                        texts.append(part['text'])
                return ' '.join(texts)
        # Check for 'text' key directly
        if 'text' in msg:
            return msg['text']
    if isinstance(msg, list):
        # List of message parts
        texts = []
        for part in msg:
            if isinstance(part, str):
                texts.append(part)
            elif isinstance(part, dict) and 'text' in part:
                texts.append(part['text'])
        return ' '.join(texts)
    return str(msg)


def create_app(kg, llm, current_analysis, identified_drugs, get_chat_assistant,
               identify_drugs_preview_fn, extract_drugs_from_narrative_fn,
               extract_drugs_from_image_fn, analyze_ddi_fn, reanalyze_with_selection_fn):
    """Create and return the Gradio application"""
    
    # Beautiful iOS-style CSS with vibrant colors
    custom_css = """
    :root {
        --blue: #007AFF;
        --green: #34C759;
        --red: #FF3B30;
        --orange: #FF9500;
        --gray-1: #F2F2F7;
        --gray-2: #E5E5EA;
        --gray-3: #8E8E93;
        --text: #1C1C1E;
        --white: #FFFFFF;
    }
    
    /* Full width layout */
    .gradio-container { 
        max-width: 100% !important; 
        background: var(--gray-1) !important;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    }
    .main { max-width: 100% !important; padding: 20px 30px !important; }
    .contain, .wrap { max-width: 100% !important; }
    
    /* Section title cards */
    .section-title { 
        display: block !important;
        font-size: 13px !important; 
        font-weight: 700 !important; 
        color: var(--white) !important;
        text-transform: uppercase;
        letter-spacing: 1px;
        margin-bottom: 20px !important; 
        padding: 12px 18px !important;
        background: linear-gradient(135deg, #5AC8FA 0%, #AF52DE 100%) !important;
        border-radius: 10px !important;
        box-shadow: 0 3px 10px rgba(90,200,250,0.3) !important;
    }
    
    /* Clean buttons */
    .gr-button {
        border-radius: 10px !important;
        font-weight: 600 !important;
        font-size: 14px !important;
        padding: 10px 20px !important;
    }
    .gr-button-primary {
        background: var(--blue) !important;
        color: white !important;
    }
    .gr-button-secondary {
        background: var(--white) !important;
        color: var(--blue) !important;
        border: 1px solid var(--blue) !important;
    }
    .gr-button-stop {
        background: var(--white) !important;
        color: var(--red) !important;
        border: 1px solid var(--red) !important;
    }
    button[size="lg"] {
        padding: 14px 28px !important;
        font-size: 15px !important;
    }
    
    /* Form inputs */
    .gr-textbox, .gr-dropdown { 
        border-radius: 10px !important;
        border: 1px solid var(--gray-2) !important;
        background: var(--white) !important;
    }
    .gr-textbox:focus-within, .gr-dropdown:focus-within {
        border-color: var(--blue) !important;
    }
    
    /* Three-column panels - remove Gradio default boxes */
    .column-panel,
    .gr-column,
    .gradio-column,
    [class*="column"],
    .gr-row > div,
    .gr-block { 
        background: transparent !important;
        box-shadow: none !important;
        border: none !important;
        border-radius: 0 !important;
    }
    /* Keep padding on main columns only */
    .gr-row > div {
        padding: 0 12px !important;
    }
    .gr-row > div:first-child {
        padding-left: 0 !important;
    }
    .gr-row > div:last-child {
        padding-right: 0 !important;
    }
    
    /* Collapsible sections */
    details { 
        background: #f8f9fa;
        padding: 14px 18px; 
        border-radius: 12px; 
        margin: 12px 0; 
        border: 1px solid var(--gray-2);
    }
    details[open] {
        background: var(--white);
        border-color: var(--blue);
    }
    details summary { 
        cursor: pointer; 
        font-weight: 600; 
        color: var(--blue);
        font-size: 14px;
        list-style: none;
    }
    details summary::-webkit-details-marker { display: none; }
    
    /* Chatbot */
    .chatbot { 
        border-radius: 16px !important; 
        border: 1px solid var(--gray-2) !important;
        background: linear-gradient(180deg, #fafafa 0%, #f5f5f7 100%) !important;
    }
    .chatbot .message, .chatbot .message p, .chatbot .message span,
    .chatbot .wrap, .chatbot .wrap p, .chatbot .wrap span,
    .chatbot [data-testid="bot"], .chatbot [data-testid="user"],
    .chatbot .prose, .chatbot .prose p, .chatbot .prose span,
    .chatbot .markdown, .chatbot .markdown p {
        font-size: 10px !important;
        line-height: 1.35 !important;
        font-weight: 400 !important;
        font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif !important;
    }
    .chatbot .message {
        border-radius: 18px !important;
        padding: 6px 10px !important;
        max-width: 85% !important;
    }
    .chatbot .user, .chatbot .user p, .chatbot [data-testid="user"] {
        background: linear-gradient(135deg, #5AC8FA 0%, #AF52DE 100%) !important;
        color: white !important;
        font-size: 10px !important;
        font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif !important;
    }
    .chatbot .bot, .chatbot .bot p, .chatbot [data-testid="bot"] {
        background: var(--white) !important;
        border: 1px solid var(--gray-2) !important;
        color: #1D1D1F !important;
        font-size: 10px !important;
        font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif !important;
    }
    
    /* Tables */
    table { 
        width: 100%; 
        border-collapse: collapse;
        font-size: 13px;
        margin: 16px 0;
        border-radius: 12px;
        overflow: hidden;
        background: var(--white);
    }
    th { 
        background: #f8f9fa;
        font-weight: 600; 
        text-align: left;
        padding: 12px 16px;
        color: var(--blue);
        font-size: 11px;
        text-transform: uppercase;
        border-bottom: 2px solid var(--blue);
    }
    td { 
        padding: 12px 16px; 
        border-bottom: 1px solid var(--gray-2);
    }
    tr:last-child td { border-bottom: none; }
    
    /* Tabs */
    .tab-nav {
        background: var(--gray-1) !important;
        border-radius: 8px !important;
        padding: 3px !important;
    }
    .tab-nav button {
        font-weight: 600 !important;
        font-size: 13px !important;
        border-radius: 6px !important;
        padding: 8px 16px !important;
        border: none !important;
        background: transparent !important;
    }
    .tab-nav button.selected {
        background: var(--white) !important;
        color: var(--blue) !important;
    }
    
    /* Accordion */
    .accordion { 
        border-radius: 12px !important;
        border: 1px solid var(--gray-2) !important;
        background: var(--white) !important;
    }
    
    /* Checkboxes */
    .gr-checkbox-group label {
        font-size: 14px !important;
        padding: 10px 14px !important;
        border-radius: 8px !important;
    }
    
    /* Typography */
    .markdown-text h3 {
        font-size: 16px !important;
        font-weight: 600 !important;
        margin-top: 20px !important;
        margin-bottom: 10px !important;
        color: var(--text) !important;
    }
    .markdown-text p {
        line-height: 1.6 !important;
    }
    
    /* Links */
    a { color: var(--blue) !important; text-decoration: none !important; }
    
    /* Image upload */
    .gr-image {
        border-radius: 12px !important;
        border: 2px dashed var(--blue) !important;
        background: linear-gradient(135deg, #f8f9fa 0%, #e8f4fd 100%) !important;
        min-height: 220px !important;
        overflow: visible !important;
    }
    .gr-image:hover {
        border-color: #AF52DE !important;
        background: linear-gradient(135deg, #e8f4fd 0%, #f3e8ff 100%) !important;
    }
    .gr-image img {
        max-height: 180px !important;
        object-fit: contain !important;
        border-radius: 8px !important;
    }
    .gr-image [data-testid="image"], .gr-image .image-container,
    .gr-image .upload-container {
        min-height: auto !important;
        overflow: visible !important;
    }
    /* Hide ALL icons in image upload */
    .gr-image .icon-buttons,
    .gr-image svg,
    .gr-image .upload-icon,
    .gr-image [data-testid="upload-icon"],
    .gr-image .icon,
    .gr-image button[aria-label],
    .gr-image .source-selection,
    .gr-image .webcam-icon,
    .gr-image .upload-text,
    .gr-image .source-container,
    .gr-image .source-icon,
    .gr-image [data-testid="upload"],
    .gr-image .wrap svg,
    .gr-image .upload svg,
    .gr-image path,
    .gr-image .pending,
    .gr-image .upload-button,
    [data-testid="image"] svg,
    [data-testid="image"] .upload,
    [data-testid="image"] .icon-wrap {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
    }
    
    /* Scrollbar */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: var(--gray-1); }
    ::-webkit-scrollbar-thumb { background: var(--gray-3); border-radius: 3px; }
    """
    
    # Chat function
    def chat(message, history, model_name):
        """
        Natural Conversation Chat
        
        Uses conversation memory and stored analysis report for
        fluid, ChatGPT-like dialogue about drug interactions.
        """
        try:
            # Extract clean text from message (handles Gradio 6 format)
            clean_message = extract_text_from_message(message)
            if not clean_message.strip():
                return history, ""
            
            # Get the natural chat assistant
            assistant = get_chat_assistant()
            
            # Generate natural response using conversation memory
            response = assistant.respond(clean_message, model_name)
            
            # Handle empty or error response
            if not response or response.startswith("[LLM Error"):
                response = f"I apologize, but I'm having trouble connecting to the language model. Please make sure Ollama is running (`ollama serve`) and the model is available.\n\nError: {response}"
            
            # Return in Gradio 4.x tuple format [(user_msg, assistant_msg), ...]
            if history is None:
                history = []
            
            history.append((clean_message, response))
            return history, ""
        except Exception as e:
            # Handle any unexpected errors
            if history is None:
                history = []
            error_msg = f"An error occurred: {str(e)}"
            history.append((str(message), error_msg))
            return history, ""
    
    with gr.Blocks(title="DDI Risk Analyzer", css=custom_css) as app:
        
        gr.HTML("""
        <div style="background:linear-gradient(135deg, #5AC8FA 0%, #AF52DE 100%); border-radius:20px; padding:32px 40px; margin-bottom:24px; box-shadow:0 8px 32px rgba(90,200,250,0.3); text-align:center;">
        <h1 style="margin:0; font-size:32px; font-weight:800; color:#fff; letter-spacing:-0.5px;">Drug Interaction Analyzer</h1>
        <p style="margin:10px 0 0 0; color:rgba(255,255,255,0.9); font-size:16px; font-weight:500;">AI-based DDI Risk Analysis and Alternative Recommendation</p>
        </div>
        """)
        
        # Three columns layout with equal spacing - full width
        with gr.Row(equal_height=True):
            # COLUMN 1: Drug Input (List, Narrative, or Image)
            with gr.Column(scale=1, min_width=300):
                gr.Markdown("INPUT", elem_classes=["section-title"])
                
                with gr.Tabs():
                    # Tab 1: Drug List
                    with gr.Tab("Drugs"):
                        drug_input = gr.Textbox(
                            label="Enter medications",
                            placeholder="warfarin, aspirin, metoprolol, lisinopril",
                            lines=3,
                            info="Enter drug names separated by commas"
                        )
                    
                    # Tab 2: Narrative Description
                    with gr.Tab("Text"):
                        narrative_input = gr.Textbox(
                            label="Describe your medications",
                            placeholder="I take cardace 5mg in the morning and aspirin 81mg at night for my heart condition...",
                            lines=4,
                            info="We'll extract drug names automatically"
                        )
                        extract_narrative_btn = gr.Button("Extract Drugs", variant="secondary")
                        narrative_status = gr.Markdown("*Describe your medications in your own words*")
                    
                    # Tab 3: Image Upload
                    with gr.Tab("Photo"):
                        image_input = gr.Image(
                            label="Upload prescription or medication photo",
                            type="pil",
                            height=240,
                            sources=["upload", "clipboard"],
                            show_download_button=False,
                            show_share_button=False
                        )
                        extract_image_btn = gr.Button("Extract Drugs from Photo", variant="secondary")
                        image_status = gr.Markdown("*Upload or paste a photo of your prescription*")
                
                with gr.Row():
                    quick_check_btn = gr.Button("Validate", variant="primary")
                    clear_btn = gr.Button("Clear", variant="stop")
                
                # Drug identification preview
                preview_output = gr.Markdown(
                    value="*Enter medications and click Validate to identify them*"
                )
                
                # Editable confirmed drugs list (shows after checking)
                with gr.Group(visible=False) as edit_group:
                    gr.Markdown("**Confirmed medications**")
                    confirmed_drugs = gr.Textbox(
                        label="",
                        placeholder="Edit drug names here...",
                        lines=2,
                        info="Edit and click Re-validate to update"
                    )
                    with gr.Row():
                        recheck_btn = gr.Button("Re-validate", variant="secondary", size="sm")
                        use_list_btn = gr.Button("Use List", variant="primary", size="sm")
                
                # Edit panel (shows after analysis for alternatives)
                with gr.Accordion("Alternative Options", open=True, visible=False) as selection_panel:
                    gr.Markdown("**Current medications**")
                    current_drugs_check = gr.CheckboxGroup(choices=[], value=[], label="", interactive=True)
                    gr.Markdown("**Suggested alternatives**")
                    alternatives_check = gr.CheckboxGroup(choices=[], value=[], label="", interactive=True)
                    
                    reanalyze_btn = gr.Button("Re-analyze", variant="primary")
                    selection_status = gr.Markdown("")
                
                analyze_btn = gr.Button("Analyze Interactions", variant="primary", size="lg")
            
            # COLUMN 2: Report
            with gr.Column(scale=3, min_width=400):
                gr.Markdown("REPORT", elem_classes=["section-title"])
                
                report_output = gr.Markdown(
                    value="*Enter medications and click Analyze Interactions*"
                )
            
            # COLUMN 3: Chat Assistant
            with gr.Column(scale=2, min_width=350):
                gr.Markdown("ASSISTANT", elem_classes=["section-title"])
                
                gr.Markdown("""<div style="display:flex; align-items:center; gap:8px; padding:8px 12px; background:#f8f9fa; border-radius:8px; margin-bottom:12px;">
<div style="width:6px; height:6px; background:#34C759; border-radius:50%;"></div>
<span style="font-size:11px; color:#3C3C43; font-family:-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif;">Llama 3 7B</span>
</div>""")
                
                # Hidden dropdown for backend compatibility
                model_select = gr.Dropdown(
                    choices=list(LLMClient.MODELS.keys()),
                    value="Llama3",
                    visible=False
                )
                
                chatbot = gr.Chatbot(
                    height=400, 
                    label="",
                    show_label=False,
                    avatar_images=(None, None),
                    bubble_full_width=False
                )
                
                with gr.Row():
                    chat_input = gr.Textbox(
                        placeholder="Ask about drug interactions, alternatives, or mechanisms...",
                        label="",
                        show_label=False,
                        lines=1,
                        scale=4,
                        container=False
                    )
                    send_btn = gr.Button("Send", variant="primary", scale=1)
        
        # Event handlers
        quick_check_btn.click(
            identify_drugs_preview_fn, 
            inputs=[drug_input], 
            outputs=[preview_output, confirmed_drugs, edit_group], 
            show_progress="full"
        )
        
        # Re-check edited drug list
        recheck_btn.click(
            identify_drugs_preview_fn, 
            inputs=[confirmed_drugs], 
            outputs=[preview_output, confirmed_drugs, edit_group], 
            show_progress="full"
        )
        
        # Use confirmed list and copy to main input
        def use_confirmed_list(drugs):
            """Copy confirmed drugs to main input"""
            return drugs
        
        use_list_btn.click(
            use_confirmed_list,
            inputs=[confirmed_drugs],
            outputs=[drug_input]
        )
        
        # Wrapper to use confirmed_drugs if available, else drug_input
        def analyze_with_fallback(confirmed, raw_input, progress=gr.Progress()):
            """Use confirmed drugs if available, otherwise use raw input"""
            drugs_to_analyze = confirmed if confirmed and confirmed.strip() else raw_input
            return analyze_ddi_fn(drugs_to_analyze, progress)
        
        analyze_btn.click(
            analyze_with_fallback, 
            inputs=[confirmed_drugs, drug_input], 
            outputs=[report_output, selection_panel, current_drugs_check, alternatives_check, selection_status], 
            show_progress="full"
        )
        
        drug_input.submit(
            identify_drugs_preview_fn,
            inputs=[drug_input],
            outputs=[preview_output, confirmed_drugs, edit_group],
            show_progress="full"
        )
        
        reanalyze_btn.click(
            reanalyze_with_selection_fn,
            inputs=[current_drugs_check, alternatives_check],
            outputs=[report_output, selection_panel, current_drugs_check, alternatives_check, selection_status],
            show_progress="full"
        )
        
        # Narrative extraction handler
        extract_narrative_btn.click(
            extract_drugs_from_narrative_fn,
            inputs=[narrative_input],
            outputs=[drug_input, narrative_status],
            show_progress="full"
        )
        
        # Image extraction handler
        extract_image_btn.click(
            extract_drugs_from_image_fn,
            inputs=[image_input],
            outputs=[drug_input, image_status],
            show_progress="full"
        )
        
        def clear_all():
            return (
                "",  # drug_input
                "",  # narrative_input 
                None,  # image_input
                "*Enter medications and click Validate to identify them*",  # preview_output
                "",  # confirmed_drugs
                gr.update(visible=False),  # edit_group
                "*Enter medications and click Analyze Interactions*",  # report_output
                [],  # chatbot
                gr.update(visible=False),  # selection_panel
                gr.update(choices=[], value=[]),  # current_drugs_check
                gr.update(choices=[], value=[]),  # alternatives_check
                "",  # selection_status
                "*Describe your medications in your own words*",  # narrative_status
                "*Upload or paste a photo of your prescription*"  # image_status
            )
        
        clear_btn.click(
            clear_all, 
            outputs=[drug_input, narrative_input, image_input, preview_output, confirmed_drugs, edit_group, report_output, chatbot,
                     selection_panel, current_drugs_check, alternatives_check, selection_status, narrative_status, image_status]
        )
        
        send_btn.click(chat, inputs=[chat_input, chatbot, model_select], outputs=[chatbot, chat_input])
        chat_input.submit(chat, inputs=[chat_input, chatbot, model_select], outputs=[chatbot, chat_input])
    
    return app
