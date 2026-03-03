"""
Analysis Module

Core drug analysis functions including drug identification,
extraction from text/images, and interaction analysis.
"""

import re
import gradio as gr
from difflib import SequenceMatcher
from .report_builder import build_report

# Optional: Image processing for prescription photos
try:
    from PIL import Image
    import pytesseract
    HAS_OCR = True
except ImportError:
    HAS_OCR = False


def identify_drugs_preview(drug_input, kg, identified_drugs, progress=gr.Progress()):
    """
    Step 1: Parse input and identify drugs with fuzzy matching.
    Shows compact preview with tables for suggestions.
    """
    if not drug_input or not drug_input.strip():
        return "Please enter drug names", "", gr.update(visible=False)
    
    # Load KG if needed
    progress(0.2, desc="Loading Knowledge Graph...")
    if not kg.loaded:
        kg.load()
    
    progress(0.5, desc="Identifying drugs...")
    
    found_drugs, suggestions, not_found = kg.identify_drugs(drug_input)
    
    # Store for later use
    identified_drugs["confirmed"] = found_drugs
    identified_drugs["suggestions"] = suggestions
    identified_drugs["not_found"] = not_found
    
    total_found = len(found_drugs)
    total_issues = len(suggestions) + len(not_found)
    
    # === Build compact preview ===
    preview = "## Drug Identification\n\n"
    
    # Summary paragraph
    if found_drugs:
        matched_names = [f"**{d[1]}**" for d in found_drugs]
        preview += f"Successfully identified **{total_found}** drug(s): {', '.join(matched_names)}.\n\n"
    
    # Confirmed drugs table (if any name mappings occurred)
    name_changes = [(i, m, d) for i, m, d in found_drugs if i.lower() != m.lower()]
    if name_changes:
        preview += "| Your Input | Matched As | DrugBank |\n"
        preview += "|------------|------------|----------|\n"
        for inp, matched, data in name_changes:
            db_id = data.get('drugbank_id', '')
            preview += f"| {inp} | {matched} | [{db_id}](https://go.drugbank.com/drugs/{db_id}) |\n"
        preview += "\n"
    
    # Suggestions for misspelled names
    if suggestions:
        preview += "### Possible Matches (please verify)\n\n"
        preview += "The following terms were not found exactly. Did you mean:\n\n"
        preview += "| You Entered | Suggestion | Match % |\n"
        preview += "|-------------|------------|--------|\n"
        for input_name, matches in suggestions.items():
            top = matches[0]
            preview += f"| `{input_name}` | **{top[0]}** | {int(top[1]*100)}% |\n"
        preview += "\n*Edit your input with the correct spelling and click 'Identify' again.*\n\n"
    
    # Not found
    if not_found:
        preview += f"### Not Found: `{', '.join(not_found)}`\n\n"
        preview += "Try using generic drug names instead of brand names, or check spelling.\n\n"
    
    # Next step guidance
    preview += "---\n\n"
    if total_found >= 2:
        preview += f"**Ready!** {total_found} drugs confirmed. Click **'Generate Comprehensive Report'** to check interactions"
        if total_issues > 0:
            preview += f" (or fix the {total_issues} unmatched term(s) above first)"
        preview += ".\n"
    elif total_found == 1:
        preview += "Only 1 drug confirmed — enter at least 2 drugs to analyze interactions.\n"
    else:
        preview += "No drugs identified. Check spelling or try generic names (e.g., 'acetaminophen' instead of 'Tylenol').\n"
    
    # Build confirmed list for editing
    confirmed_list = ", ".join([d[1] for d in found_drugs])
    
    progress(1.0, desc="Done")
    
    # Show edit group if we found any drugs
    show_edit = len(found_drugs) > 0
    return preview, confirmed_list, gr.update(visible=show_edit)


def extract_drugs_from_narrative(narrative_text, kg, progress=gr.Progress()):
    """
    Extract drug names from a natural language narrative.
    Example: "I take cardace 5mg in the morning and aspirin at night for my heart"
    Returns: comma-separated drug list
    """
    if not narrative_text or not narrative_text.strip():
        return "", "*Enter a description of your medications*"
    
    progress(0.2, desc="Loading drug database...")
    if not kg.loaded:
        kg.load()
    
    progress(0.4, desc="Analyzing text...")
    
    # Normalize text
    text = narrative_text.lower()
    
    # Common patterns to remove (dosages, frequencies, etc.)
    text = re.sub(r'\d+\s*(mg|ml|mcg|g|iu|units?)\b', ' ', text)  # Remove dosages
    text = re.sub(r'\b(once|twice|thrice|\d+\s*times?)\s*(daily|a\s*day|per\s*day|weekly)?\b', ' ', text)
    text = re.sub(r'\b(morning|evening|night|afternoon|bedtime|before|after|with)\s*(meals?|food|breakfast|lunch|dinner)?\b', ' ', text)
    text = re.sub(r'\b(tablet|capsule|pill|dose|dosage)s?\b', ' ', text)
    
    # Extract potential drug words (2+ char words)
    words = re.findall(r'\b[a-z]{2,}\b', text)
    
    # Also try 2-word combinations (for drugs like "folic acid")
    words_list = text.split()
    bigrams = [' '.join(words_list[i:i+2]) for i in range(len(words_list)-1)]
    
    # Try to match each word/bigram against database
    found_drugs = []
    matched_terms = set()
    
    # Check bigrams first (longer matches preferred)
    for phrase in bigrams:
        phrase = phrase.strip()
        if len(phrase) < 3 or phrase in matched_terms:
            continue
        
        # Check exact match first
        if phrase in kg.aliases:
            found_drugs.append(kg.aliases[phrase])
            matched_terms.add(phrase)
            continue
            
        # Check if it's a known drug name
        for drug_name in kg.drug_names:
            if phrase == drug_name.lower():
                found_drugs.append(drug_name)
                matched_terms.add(phrase)
                break
        else:
            # Fuzzy match if close enough
            for drug_name in kg.drug_names[:500]:  # Check top drugs
                if SequenceMatcher(None, phrase, drug_name.lower()).ratio() > 0.85:
                    found_drugs.append(drug_name)
                    matched_terms.add(phrase)
                    break
    
    # Then check single words
    for word in words:
        if word in matched_terms or len(word) < 3:
            continue
        
        # Check aliases
        if word in kg.aliases:
            found_drugs.append(kg.aliases[word])
            matched_terms.add(word)
            continue
        
        # Exact match check
        for drug_name in kg.drug_names:
            if word == drug_name.lower():
                found_drugs.append(drug_name)
                matched_terms.add(word)
                break
        else:
            # Higher threshold for single words to avoid false positives
            for drug_name in kg.drug_names[:500]:
                if len(word) >= 4 and SequenceMatcher(None, word, drug_name.lower()).ratio() > 0.88:
                    found_drugs.append(drug_name)
                    matched_terms.add(word)
                    break
    
    progress(1.0, desc="Done")
    
    # Remove duplicates preserving order
    seen = set()
    unique_drugs = []
    for d in found_drugs:
        d_lower = d.lower()
        if d_lower not in seen:
            seen.add(d_lower)
            unique_drugs.append(d)
    
    if unique_drugs:
        drug_list = ", ".join(unique_drugs)
        status = f"**Found {len(unique_drugs)} drug(s):** {drug_list}\n\n*Review and click 'Check Drugs' to validate*"
        return drug_list, status
    else:
        return "", "*No drugs detected in the text. Try including drug names like 'aspirin', 'metoprolol', 'cardace', etc.*"


def extract_drugs_from_image(image, kg, progress=gr.Progress()):
    """
    Extract drug names from an uploaded image using OCR.
    Works with photos of prescription labels, medication bottles, etc.
    """
    if image is None:
        return "", "*Upload an image of your prescription or medication*"
    
    if not HAS_OCR:
        return "", "**OCR not available.** Install pytesseract: `pip install pytesseract pillow` and ensure tesseract is installed on your system."
    
    progress(0.2, desc="Processing image...")
    
    try:
        # Convert to PIL Image if needed
        if not isinstance(image, Image.Image):
            image = Image.fromarray(image)
        
        # Convert to grayscale for better OCR
        image = image.convert('L')
        
        progress(0.5, desc="Extracting text with OCR...")
        
        # Run OCR
        extracted_text = pytesseract.image_to_string(image)
        
        progress(0.7, desc="Finding drug names...")
        
        if not extracted_text.strip():
            return "", "*Could not extract text from image. Try a clearer photo.*"
        
        # Use the narrative extractor on OCR text
        drug_list, status = extract_drugs_from_narrative(extracted_text, kg, progress=progress)
        
        if drug_list:
            status = f"**OCR Text:** _{extracted_text[:200]}{'...' if len(extracted_text) > 200 else ''}_\n\n" + status
        else:
            status = f"**OCR Text:** _{extracted_text[:200]}{'...' if len(extracted_text) > 200 else ''}_\n\n*No drugs detected. The image may be unclear or not contain drug names.*"
        
        return drug_list, status
        
    except Exception as e:
        return "", f"**Error processing image:** {str(e)}"


def analyze_ddi(drug_input, kg, llm, current_analysis, identified_drugs, progress=gr.Progress()):
    """Analyze drug interactions and find safer alternatives"""
    
    if not drug_input or not drug_input.strip():
        return (
            "Please enter drug names separated by commas, + signs, or newlines\n\n**Examples:**\n- `warfarin, aspirin, ibuprofen`\n- `Warfarin + Aspirin`\n- `sildenafil + nitroglycerin`",
            gr.update(visible=False), gr.update(), gr.update(), ""
        )
    
    # Load KG if needed
    progress(0.1, desc="Loading Knowledge Graph...")
    if not kg.loaded:
        kg.load()
    
    # Parse drugs with smart separator handling
    progress(0.2, desc="Identifying drugs...")
    found_drugs, suggestions, not_found = kg.identify_drugs(drug_input)
    
    if len(found_drugs) < 2:
        # Not enough drugs - show preview instead
        preview = "**Need at least 2 identified drugs for interaction analysis.**\n\n"
        preview += "---\n\n"
        if found_drugs:
            preview += f"Found: {', '.join([d[1] for d in found_drugs])}\n\n"
        if suggestions:
            preview += "**Did you mean:**\n"
            for input_name, matches in suggestions.items():
                top_match = matches[0]
                preview += f"- `{input_name}` -> **{top_match[0]}** ({int(top_match[1]*100)}% match)\n"
            preview += "\n*Edit your input with the correct spelling and try again.*\n\n"
        if not_found:
            preview += f"Not found: {', '.join(not_found)}\n"
        return (preview, gr.update(visible=False), gr.update(), gr.update(), "")
    
    # Resolve confirmed drugs
    progress(0.3, desc="Resolving drug data...")
    resolved = [d[2] for d in found_drugs]  # drug_data is third element
    not_found_final = [s for s in suggestions.keys()] + not_found
    
    if not resolved:
        input_drugs = kg.parse_drug_input(drug_input)
        return (f"No drugs found in database: {', '.join(input_drugs)}", gr.update(visible=False), gr.update(), gr.update(), "")
    
    # Get drug IDs
    drug_ids = [d.get('drugbank_id', '') for d in resolved if d.get('drugbank_id')]
    
    # Calculate risk score
    progress(0.4, desc="Calculating polypharmacy risk...")
    risk_score, interactions, counts = kg.calculate_risk_score(drug_ids)
    
    # Populate drug names in interactions for better reporting
    for interaction in interactions:
        d1_id = interaction.get('drug1_id', '')
        d2_id = interaction.get('drug2_id', '')
        d1_data = kg.drugs_by_id.get(d1_id, {})
        d2_data = kg.drugs_by_id.get(d2_id, {})
        interaction['drug1_name'] = d1_data.get('name', d1_id)
        interaction['drug2_name'] = d2_data.get('name', d2_id)
    
    # Calculate Polypharmacy Risk Index (PRI) for each drug
    progress(0.5, desc="Computing PRI metrics...")
    regimen_pri = kg.calculate_regimen_pri(drug_ids)
    
    risk_level = "CRITICAL" if risk_score >= 0.8 else "HIGH" if risk_score >= 0.5 else "MODERATE" if risk_score >= 0.2 else "LOW"
    
    # Find alternatives with ARS scoring for high-risk drugs
    progress(0.6, desc="Finding safer alternatives with ARS...")
    alternatives_map = {}
    
    if interactions:
        # Find which drugs should have alternatives suggested:
        # 1. Drugs involved in contraindicated/major interactions
        # 2. High-PRI drugs (PRI > 0.5) - per methods brief recommendations
        candidate_drugs = set()
        
        # Add drugs in severe interactions
        for i in interactions:
            sev = i.get('severity', '').lower()
            if 'contraindicated' in sev or 'major' in sev:
                candidate_drugs.add(i.get('drug1_id', ''))
                candidate_drugs.add(i.get('drug2_id', ''))
        
        # Also add high-PRI drugs (>0.5 = High Risk threshold)
        if regimen_pri and 'drug_pris' in regimen_pri:
            for drug_name, pri_data in regimen_pri.get('drug_pris', {}).items():
                if pri_data.get('pri', 0) > 0.5:
                    # Find the drug_id for this drug_name
                    for did in drug_ids:
                        ddata = kg.drugs_by_id.get(did, {})
                        if ddata.get('name', '').lower() == drug_name.lower():
                            candidate_drugs.add(did)
                            break
        
        # Find alternatives with ARS for each candidate drug
        for drug_id in candidate_drugs:
            if drug_id in drug_ids:
                other_ids = [d for d in drug_ids if d != drug_id]
                alternatives = kg.find_alternatives_with_ars(drug_id, other_ids)
                if alternatives:
                    drug_name = kg.drugs_by_id.get(drug_id, {}).get('name', drug_id)
                    alternatives_map[drug_name] = alternatives
    
    # Get shared side effects
    progress(0.75, desc="Analyzing shared effects...")
    all_se = {}
    all_proteins = {}
    for drug in resolved:
        did = drug.get('drugbank_id', '')
        for se in kg.side_effects.get(did, []):
            n = se['name']
            if n not in all_se: all_se[n] = []
            all_se[n].append(drug.get('name', ''))
        for p in kg.proteins.get(did, []):
            n = p['name']
            if n and n not in all_proteins: all_proteins[n] = {'drugs': [], 'gene': p['gene']}
            if n: all_proteins[n]['drugs'].append(drug.get('name', ''))
    
    shared_se = {k: v for k, v in all_se.items() if len(v) > 1}
    shared_proteins = {k: v for k, v in all_proteins.items() if len(v['drugs']) > 1}
    
    # Store for chat context (including PRI data)
    current_analysis["drugs"] = [d.get('name', '') for d in resolved]
    current_analysis["interactions"] = interactions
    current_analysis["risk"] = risk_level
    current_analysis["alternatives"] = alternatives_map
    current_analysis["regimen_pri"] = regimen_pri
    
    # Build comprehensive report with PRI/ARS metrics
    progress(0.9, desc="Generating report...")
    report = build_report(
        kg, llm, resolved, not_found_final, interactions, risk_level, risk_score, counts, 
        shared_se, shared_proteins, alternatives_map, regimen_pri
    )
    current_analysis["report"] = report
    
    # Prepare checkbox choices for drug selection panel
    current_drug_names = [d.get('name', '').title() for d in resolved]
    
    # Collect all alternative names (flatten)
    alt_choices = []
    for original_drug, alts in alternatives_map.items():
        for alt in alts[:3]:  # Top 3 alternatives per drug
            alt_name = alt['name'].title()
            if alt_name not in alt_choices and alt_name.lower() not in [d.lower() for d in current_drug_names]:
                alt_choices.append(f"{alt_name} (replaces {original_drug.title()})")
    
    progress(1.0, desc="Complete")
    
    # Return: report, selection panel visibility, current drugs checkbox, alternatives checkbox
    return (
        report,
        gr.update(visible=True),  # selection_panel
        gr.update(choices=current_drug_names, value=current_drug_names),  # current_drugs_check (all selected)
        gr.update(choices=alt_choices, value=[]),  # alternatives_check (none selected)
        ""  # selection_status
    )


def reanalyze_with_selection(kept_drugs, added_alts, kg, llm, current_analysis, identified_drugs, progress=gr.Progress()):
    """Re-run analysis with user's selected drugs (original + chosen alternatives)"""
    
    # Extract drug names from selections
    selected_drugs = list(kept_drugs) if kept_drugs else []
    
    # Extract alternative drug names (format: "DrugName (replaces Original)")
    for alt in (added_alts or []):
        # Parse "DrugName (replaces Original)"
        if " (replaces " in alt:
            drug_name = alt.split(" (replaces ")[0].strip()
        else:
            drug_name = alt.strip()
        if drug_name and drug_name not in selected_drugs:
            selected_drugs.append(drug_name)
    
    if len(selected_drugs) < 2:
        return (
            f"Select at least 2 drugs to analyze. Currently selected: {', '.join(selected_drugs) if selected_drugs else 'none'}",
            gr.update(), gr.update(), gr.update(),
            f"Need at least 2 drugs (have {len(selected_drugs)})"
        )
    
    # Run analysis with the selected drug combination
    drug_input = ", ".join(selected_drugs)
    
    status_msg = f"Re-analyzing with: **{', '.join(selected_drugs)}**"
    
    # Call analyze_ddi with new combination
    result = analyze_ddi(drug_input, kg, llm, current_analysis, identified_drugs, progress)
    
    # Update status with what was analyzed
    new_status = f"Analyzed **{len(selected_drugs)}** drugs: {', '.join(selected_drugs)}"
    
    # Result is a tuple (report, panel_visible, current_drugs, alternatives, status)
    # Return with updated status
    return (result[0], result[1], result[2], result[3], new_status)
