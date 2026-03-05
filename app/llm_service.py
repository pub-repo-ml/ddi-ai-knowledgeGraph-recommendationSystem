"""
LLM Service Module

Provides LLM client for Ollama and functions for generating
clinical summaries, monitoring recommendations, and alternative drug suggestions.
"""

import json


class LLMClient:
    """Ollama LLM client - uses Llama3"""
    
    MODELS = {
        "Llama3": "llama3:latest"
    }
    
    DEFAULT_MODEL = "Llama3"
    
    def generate(self, prompt, model_name=None, timeout=45):
        import urllib.request
        if model_name is None:
            model_name = self.DEFAULT_MODEL
        model = self.MODELS.get(model_name, "llama3:latest")
        try:
            print(f"[LLM] Calling {model} (timeout={timeout}s)...")
            data = json.dumps({
                "model": model, "prompt": prompt, "stream": False,
                "options": {"num_predict": 1500, "temperature": 0.3}
            }).encode()
            req = urllib.request.Request(
                "http://localhost:11434/api/generate", data=data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                response = json.loads(resp.read().decode()).get('response', '')
                print(f"[LLM] Response received ({len(response)} chars)")
                return response.strip()
        except Exception as e:
            print(f"[LLM] Error: {str(e)[:80]}")
            return f"[LLM Error: {str(e)[:50]}]"


def generate_llm_summary(llm, interactions, drug_names, risk_level, regimen_pri=None,
                        resolved_drugs=None, shared_se=None, shared_proteins=None):
    """
    Use LLM to generate a comprehensive, human-readable clinical summary
    based on ALL knowledge graph data: interactions, indications, side effects, proteins.
    """
    if not interactions:
        return f"No significant drug-drug interactions were found between {', '.join(drug_names)} in our knowledge graph database."
    
    # Build structured interaction data for LLM (with source)
    interaction_details = []
    for i, inter in enumerate(interactions, 1):
        d1 = inter.get('drug1_name', inter.get('drug1_id', 'Unknown')).title()
        d2 = inter.get('drug2_name', inter.get('drug2_id', 'Unknown')).title()
        sev = inter.get('severity', 'Unknown')
        desc = inter.get('description', 'No description available')
        source = inter.get('source', 'DrugBank')
        
        sev_level = 'contraindicated' if 'contraindicated' in sev.lower() else \
                    'major' if 'major' in sev.lower() else \
                    'moderate' if 'moderate' in sev.lower() else 'minor'
        
        interaction_details.append(f"{i}. {d1} + {d2}: {sev_level.upper()} - {desc} [Source: {source}]")
    
    # Build drug indication context from KG
    indication_context = ""
    if resolved_drugs:
        indications = []
        for drug in resolved_drugs:
            name = drug.get('name', 'Unknown').title()
            indication = str(drug.get('indication', '')).strip()
            if indication and indication != 'nan' and len(indication) > 5:
                # Truncate long indications
                short_ind = indication[:200] + '...' if len(indication) > 200 else indication
                indications.append(f"- {name}: {short_ind}")
        if indications:
            indication_context = f"\n\nDRUG INDICATIONS (from DrugBank KG):\n" + "\n".join(indications)
    
    # Build PRI context if available
    pri_context = ""
    if regimen_pri and regimen_pri.get('drug_pris'):
        high_risk_drugs = [name for name, data in regimen_pri['drug_pris'].items() 
                          if data.get('risk_level') == 'High Risk']
        if high_risk_drugs:
            pri_context = f"\nHigh-risk drugs in regimen (by network centrality): {', '.join(high_risk_drugs)}"
    
    # Build shared side effects context from KG
    se_context = ""
    if shared_se:
        se_list = [f"{se} (affects: {', '.join(drugs)})" for se, drugs in list(shared_se.items())[:8]]
        se_context = f"\n\nSHARED SIDE EFFECTS (from DrugBank KG - additive toxicity risk):\n" + "\n".join([f"- {s}" for s in se_list])
    
    # Build shared protein targets context from KG
    protein_context = ""
    if shared_proteins:
        prot_list = [f"{prot} ({data['gene']}, shared by: {', '.join(data['drugs'])})" 
                     for prot, data in list(shared_proteins.items())[:5]]
        protein_context = f"\n\nSHARED PROTEIN TARGETS (from DrugBank KG - mechanistic overlap):\n" + "\n".join([f"- {p}" for p in prot_list])
    
    # Create comprehensive prompt for LLM
    prompt = f"""Based on the following KNOWLEDGE GRAPH DATA from DrugBank (759,774 DDIs, 4,313 drugs), write a comprehensive clinical summary.

DRUG REGIMEN: {', '.join(drug_names)}
OVERALL RISK LEVEL: {risk_level}{pri_context}

INTERACTIONS FROM KNOWLEDGE GRAPH:
{chr(10).join(interaction_details)}{indication_context}{se_context}{protein_context}

Write a 4-6 sentence clinical summary in flowing prose that:
1. States the overall risk level and number of interactions found in the knowledge graph
2. Explains the clinical implications of each interaction (bleeding risk, hypoglycemia, etc.)
3. Notes any shared side effects that increase additive toxicity risk
4. Mentions relevant protein targets if they explain mechanistic drug-drug interactions
5. Briefly considers whether the drug indications justify the risk profile

Use professional medical language. Be comprehensive but concise. Base ALL statements on the KG data provided above - do NOT invent information."""

    try:
        summary = llm.generate(prompt)
        # Clean up the response
        summary = summary.strip()
        if not summary or summary.startswith("[LLM Error"):
            # Fallback to rule-based summary
            return _fallback_summary(interactions, resolved_drugs, shared_se, shared_proteins)
        return summary
    except Exception as e:
        return _fallback_summary(interactions, resolved_drugs, shared_se, shared_proteins)


def _fallback_summary(interactions, resolved_drugs=None, shared_se=None, shared_proteins=None):
    """Fallback rule-based summary if LLM fails - includes all KG data"""
    summaries = []
    
    # Interaction summaries
    for i in interactions:
        d1 = i.get('drug1_name', i.get('drug1_id', '?')).title()
        d2 = i.get('drug2_name', i.get('drug2_id', '?')).title()
        sev = i.get('severity', 'Unknown').lower()
        desc = str(i.get('description', ''))
        source = i.get('source', 'DrugBank')
        
        severity_text = 'contraindicated' if 'contraindicated' in sev else \
                       'major' if 'major' in sev else \
                       'moderate' if 'moderate' in sev else 'minor'
        
        effect = desc.split('.')[0] if '.' in desc else desc[:80]
        summaries.append(f"**{d1}** and **{d2}** have a {severity_text} interaction — {effect.lower()} (Source: {source})")
    
    result = ". ".join(summaries) + "."
    
    # Add shared side effects
    if shared_se:
        top_se = list(shared_se.keys())[:5]
        result += f" Notably, these drugs share common side effects including {', '.join(top_se)}, increasing additive toxicity risk."
    
    # Add shared proteins
    if shared_proteins:
        top_proteins = list(shared_proteins.keys())[:3]
        result += f" The drugs share target proteins ({', '.join(top_proteins)}), explaining mechanistic interaction pathways."
    
    result += " *Data sourced from DrugBank Knowledge Graph.*"
    return result


def generate_llm_monitoring(llm, interactions, drug_names, shared_se=None, shared_proteins=None):
    """
    Use LLM to generate evidence-based monitoring recommendations with rationale
    based on knowledge graph interaction data. Includes source citations.
    """
    if not interactions:
        return None
    
    # Build interaction context for LLM
    interaction_details = []
    detected_risks = set()
    
    for inter in interactions:
        d1 = inter.get('drug1_name', inter.get('drug1_id', 'Unknown')).title()
        d2 = inter.get('drug2_name', inter.get('drug2_id', 'Unknown')).title()
        desc = str(inter.get('description', '')).lower()
        sev = inter.get('severity', 'Unknown')
        
        interaction_details.append(f"- {d1} + {d2} ({sev}): {inter.get('description', '')}")
        
        # Detect risk categories from description
        if 'bleeding' in desc or 'anticoagul' in desc or 'hemorrhag' in desc:
            detected_risks.add('bleeding')
        if 'serotonin' in desc:
            detected_risks.add('serotonin_syndrome')
        if 'qt' in desc or 'arrhythm' in desc or 'torsade' in desc:
            detected_risks.add('cardiac')
        if 'hypotension' in desc or 'blood pressure' in desc:
            detected_risks.add('hypotension')
        if 'renal' in desc or 'kidney' in desc or 'nephro' in desc:
            detected_risks.add('renal')
        if 'hepat' in desc or 'liver' in desc:
            detected_risks.add('hepatic')
        if 'hypoglycemi' in desc or 'blood sugar' in desc or 'glucose' in desc:
            detected_risks.add('hypoglycemia')
        if 'cns' in desc or 'sedation' in desc or 'drowsiness' in desc:
            detected_risks.add('cns_depression')
        if 'hyperkalemi' in desc or 'potassium' in desc:
            detected_risks.add('hyperkalemia')
    
    # Build shared effects context
    shared_context = ""
    if shared_se:
        top_se = list(shared_se.keys())[:5]
        shared_context += f"\nShared Side Effects (from SIDER database): {', '.join(top_se)}"
    if shared_proteins:
        protein_names = [f"{name} ({data['gene']})" for name, data in list(shared_proteins.items())[:3]]
        shared_context += f"\nShared Drug Targets (from UniProt): {', '.join(protein_names)}"
    
    # Create prompt for LLM
    prompt = f"""Based on the following DRUG-DRUG INTERACTION DATA from DrugBank Knowledge Graph, generate specific monitoring recommendations with clinical rationale.

DRUG REGIMEN: {', '.join(drug_names)}
DETECTED CLINICAL RISKS: {', '.join(detected_risks) if detected_risks else 'General monitoring advised'}

INTERACTIONS FROM DRUGBANK:
{chr(10).join(interaction_details)}
{shared_context}

Generate a monitoring plan with 3-5 specific recommendations. For EACH recommendation:
1. State what to monitor (lab test, vital sign, or symptom)
2. Explain WHY based on the specific interaction data above
3. Suggest monitoring frequency if applicable

Format each recommendation as:
**[Category]:** [What to monitor] - [Rationale based on the drug interactions]

End with: "Data sources: DrugBank, SIDER (side effects), UniProt (protein targets)"

Be specific to the drugs listed. Do NOT add generic recommendations not supported by the interaction data."""

    try:
        recommendations = llm.generate(prompt)
        recommendations = recommendations.strip()
        if not recommendations or recommendations.startswith("[LLM Error"):
            return _fallback_monitoring(interactions, detected_risks)
        return recommendations
    except Exception as e:
        return _fallback_monitoring(interactions, detected_risks)


def _fallback_monitoring(interactions, detected_risks):
    """Fallback rule-based monitoring if LLM fails"""
    monitoring = []
    
    if 'bleeding' in detected_risks:
        monitoring.append("**Bleeding Risk:** Monitor PT/INR, CBC, and signs of bleeding - *Rationale: Anticoagulant interaction detected in DrugBank*")
    if 'serotonin_syndrome' in detected_risks:
        monitoring.append("**Serotonin Syndrome:** Monitor mental status, temperature, reflexes - *Rationale: Serotonergic drug combination identified*")
    if 'cardiac' in detected_risks:
        monitoring.append("**Cardiac:** ECG monitoring for QT prolongation - *Rationale: QT-affecting interaction in DrugBank*")
    if 'hypotension' in detected_risks:
        monitoring.append("**Blood Pressure:** Regular BP monitoring - *Rationale: Hypotensive interaction detected*")
    if 'renal' in detected_risks:
        monitoring.append("**Renal Function:** Monitor creatinine, BUN, GFR - *Rationale: Nephrotoxic interaction in DrugBank*")
    if 'hepatic' in detected_risks:
        monitoring.append("**Hepatic Function:** Monitor LFTs (AST, ALT, bilirubin) - *Rationale: Hepatotoxic interaction detected*")
    if 'hypoglycemia' in detected_risks:
        monitoring.append("**Blood Glucose:** Monitor for hypoglycemia symptoms - *Rationale: Glucose-affecting interaction in DrugBank*")
    if 'cns_depression' in detected_risks:
        monitoring.append("**CNS Depression:** Monitor alertness, respiratory rate - *Rationale: CNS depressant combination detected*")
    if 'hyperkalemia' in detected_risks:
        monitoring.append("**Electrolytes:** Monitor potassium levels - *Rationale: Hyperkalemia risk from interaction*")
    
    if not monitoring:
        monitoring.append("**General:** Regular clinical assessment recommended")
    
    monitoring.append("\n*Data sources: DrugBank Knowledge Graph*")
    
    return "\n".join(monitoring)


def generate_llm_alternatives(llm, alternatives_map, drug_names, interactions):
    """
    Use LLM to generate human-readable alternative drug recommendations
    based on ARS scores from the knowledge graph.
    All data is grounded in DrugBank knowledge graph with clinical evidence.
    """
    if not alternatives_map:
        return None
    
    # Clinical evidence database for common therapeutic alternatives
    clinical_evidence = {
        ('warfarin', 'dabigatran'): "RE-LY trial: 35% fewer intracranial hemorrhages vs warfarin (Connolly et al., NEJM 2009)",
        ('warfarin', 'apixaban'): "ARISTOTLE trial: 31% reduction in major bleeding (Granger et al., NEJM 2011)",
        ('warfarin', 'rivaroxaban'): "ROCKET-AF: established non-inferiority with predictable dosing (Patel et al., NEJM 2011)",
        ('propranolol', 'atenolol'): "ACC/AHA guidelines: cardioselective agents preferred in reactive airway disease/diabetes",
        ('propranolol', 'metoprolol'): "ACC/AHA guidelines: cardioselective beta-blockers have fewer respiratory effects",
        ('propranolol', 'bisoprolol'): "ESC Heart Failure guidelines: bisoprolol has cardioselective advantages",
        ('simvastatin', 'pravastatin'): "ACC guidelines: pravastatin recommended for patients on multiple medications (fewer CYP3A4 interactions)",
        ('simvastatin', 'atorvastatin'): "FDA 2011 warning: simvastatin dose limits due to CYP3A4 interactions",
        ('simvastatin', 'rosuvastatin'): "Clinical guidelines: rosuvastatin has minimal CYP450 metabolism",
        ('indomethacin', 'naproxen'): "AGS Beers Criteria: avoid indomethacin in older adults due to CNS toxicity",
        ('indomethacin', 'diclofenac'): "Henry et al., BMJ 1996: indomethacin has higher GI complication rates",
        ('indomethacin', 'ibuprofen'): "AGS Beers Criteria: ibuprofen preferred over indomethacin in elderly",
        ('aspirin', 'clopidogrel'): "CAPRIE trial: clopidogrel non-inferior with different bleeding profile",
        ('clopidogrel', 'ticagrelor'): "PLATO trial: ticagrelor showed mortality benefit in ACS",
        ('metformin', 'sitagliptin'): "ADA guidelines: DPP-4 inhibitors as alternatives in renal impairment",
        ('amlodipine', 'diltiazem'): "ACC/AHA guidelines: both effective for hypertension with different profiles",
    }
    
    # Build detailed knowledge graph data for each alternative
    kg_data_sections = []
    
    for original_drug, alts in alternatives_map.items():
        if not alts:
            continue
        
        orig_lower = original_drug.lower()
        
        # Get current interactions for this drug from KG
        original_interactions = []
        for inter in interactions:
            d1 = inter.get('drug1_name', inter.get('drug1_id', '')).lower()
            d2 = inter.get('drug2_name', inter.get('drug2_id', '')).lower()
            if orig_lower in [d1, d2]:
                sev = inter.get('severity', 'Unknown')
                desc = inter.get('description', '')[:150]
                other_drug = d1 if orig_lower == d2 else d2
                original_interactions.append({
                    'other_drug': other_drug.title(),
                    'severity': sev,
                    'mechanism': desc
                })
        
        # Determine therapeutic class from ATC
        first_alt = alts[0] if alts else {}
        atc_codes = first_alt.get('atc_codes', '')
        therapeutic_class = _get_therapeutic_class(atc_codes)
        
        # Build section for this drug's alternatives
        drug_section = f"\n**{therapeutic_class.upper()} - ALTERNATIVES FOR {original_drug.upper()}**\n"
        drug_section += f"DrugBank Knowledge Graph Analysis:\n"
        drug_section += f"\nCurrent Interaction Problems:\n"
        for oi in original_interactions[:3]:
            drug_section += f"  • {original_drug.title()} + {oi['other_drug']}: {oi['severity']}\n"
            if oi['mechanism']:
                drug_section += f"    Mechanism: {oi['mechanism']}...\n"
        
        drug_section += f"\nTherapeutic Alternatives (same ATC class, ranked by ARS):\n"
        drug_section += f"{'Substitution':<40} {'Sev.Red':<10} {'ΔPRI':<10} {'ARS':<10}\n"
        drug_section += "-" * 70 + "\n"
        
        for alt in alts[:3]:
            alt_name = alt.get('name', 'Unknown').title()
            ars = alt.get('ars', 0)
            sev_red = alt.get('normalized_sev_red', 0)
            pri_imp = alt.get('pri_improvement', 0)
            drugbank_id = alt.get('drugbank_id', '')
            atc = alt.get('atc_codes', '')[:15]
            orig_pri = alt.get('original_pri', 0)
            alt_pri = alt.get('alternative_pri', 0)
            alt_risk = alt.get('alt_risk_level', 'Unknown')
            num_int = alt.get('num_interactions', 0)
            
            # Get alternative's interactions from KG data
            alt_interactions = alt.get('interactions', [])
            
            drug_section += f"{original_drug.title()} -> {alt_name:<25} {sev_red:.3f}      {pri_imp:.3f}     {ars:.3f}\n"
            drug_section += f"  [{drugbank_id}] ATC: {atc}\n"
            drug_section += f"  PRI: {orig_pri:.3f} -> {alt_pri:.3f} | Risk: {alt_risk} | Regimen interactions: {num_int}\n"
            
            # Add clinical evidence if available
            evidence_key = (orig_lower, alt_name.lower())
            if evidence_key in clinical_evidence:
                drug_section += f"  Clinical Evidence: {clinical_evidence[evidence_key]}\n"
            
            # Show specific interaction details from KG
            if alt_interactions:
                drug_section += f"  Known interactions with regimen:\n"
                for ai in alt_interactions[:2]:
                    ai_sev = ai.get('severity', 'Unknown')
                    ai_desc = ai.get('description', '')[:80]
                    drug_section += f"    - {ai_sev}: {ai_desc}...\n"
            else:
                drug_section += f"  [OK] No severe interactions with current regimen drugs\n"
            drug_section += "\n"
        
        kg_data_sections.append(drug_section)
    
    if not kg_data_sections:
        return None
    
    # Extract expected drug names for validation
    expected_drugs = list(alternatives_map.keys())
    
    # Build the LLM prompt with all KG data - natural language style
    prompt = f"""You are a clinical pharmacist writing a consultation note. Convert the knowledge graph data below into a natural language recommendation paragraph.

=== KNOWLEDGE GRAPH DATA ===
Drugs to replace: {', '.join(expected_drugs)}
{''.join(kg_data_sections)}
=== END DATA ===

Write a natural language clinical recommendation in paragraph form. For each high-risk drug, explain:
1. Why the current drug is problematic (cite the PRI score and interaction concerns)
2. The recommended alternative and why it's safer (mention ARS score, severity reduction %, PRI improvement)
3. Any supporting clinical evidence if provided

Write in flowing prose like a clinical consultation note, NOT bullet points or tables. Example style:
"Based on knowledge graph analysis, **Warfarin** (PRI: 0.73, High Risk) is contributing significantly to the regimen's interaction burden. We recommend considering **Dabigatran** as a safer alternative. This substitution achieves a 94% severity reduction and lowers the network risk from PRI 0.73 to 0.04, supported by the RE-LY trial showing 35% fewer intracranial hemorrhages. The alternative has no severe interactions with the other regimen drugs."

Use the EXACT drug names and numbers from the data. End with:
"*Recommendations derived from DrugBank Knowledge Graph (759,774 DDIs) with ARS scoring.*"
"""

    try:
        recommendation = llm.generate(prompt)
        recommendation = recommendation.strip()
        
        # Validate: ensure response mentions at least one expected drug
        if not recommendation or recommendation.startswith("[LLM Error"):
            return _fallback_alternatives(alternatives_map, interactions)
        
        # Check if LLM hallucinated (response doesn't mention any expected drugs)
        mentions_expected = any(drug.lower() in recommendation.lower() for drug in expected_drugs)
        if not mentions_expected:
            return _fallback_alternatives(alternatives_map, interactions)
            
        return recommendation
    except Exception as e:
        return _fallback_alternatives(alternatives_map, interactions)


def _get_therapeutic_class(atc_codes):
    """Map ATC codes to therapeutic class names"""
    if not atc_codes:
        return "Unknown Class"
    code = atc_codes.split('|')[0][:3] if '|' in atc_codes else atc_codes[:3]
    classes = {
        'B01': 'Antithrombotic Agents',
        'C01': 'Cardiac Therapy',
        'C02': 'Antihypertensives',
        'C03': 'Diuretics',
        'C07': 'Beta-Blockers',
        'C08': 'Calcium Channel Blockers',
        'C09': 'ACE Inhibitors/ARBs',
        'C10': 'Lipid Modifying Agents (Statins)',
        'A10': 'Antidiabetics',
        'M01': 'NSAIDs',
        'N02': 'Analgesics',
        'N03': 'Antiepileptics',
        'N05': 'Psychotropics',
        'N06': 'Psychoanaleptics',
        'J01': 'Antibiotics',
        'R03': 'Anti-Asthmatics',
    }
    return classes.get(code, f"ATC {code}")


def _fallback_alternatives(alternatives_map, interactions=None):
    """Fallback rule-based alternatives in natural language prose"""
    
    # Clinical evidence database
    clinical_evidence = {
        ('warfarin', 'dabigatran'): "the RE-LY trial demonstrated 35% fewer intracranial hemorrhages (NEJM 2009)",
        ('warfarin', 'apixaban'): "the ARISTOTLE trial showed 31% reduction in major bleeding (NEJM 2011)",
        ('warfarin', 'rivaroxaban'): "ROCKET-AF established non-inferiority for stroke prevention (NEJM 2011)",
        ('propranolol', 'atenolol'): "ACC/AHA guidelines recommend cardioselective agents",
        ('simvastatin', 'pravastatin'): "ACC guidelines favor agents with fewer CYP3A4 interactions",
        ('indomethacin', 'naproxen'): "the AGS Beers Criteria advises avoiding indomethacin in elderly patients",
    }
    
    paragraphs = []
    for original_drug, alts in alternatives_map.items():
        if not alts:
            continue
        
        top_alt = alts[0]
        alt_name = top_alt.get('name', 'Unknown').title()
        ars = top_alt.get('ars', 0)
        sev_red = top_alt.get('normalized_sev_red', 0)
        pri_imp = top_alt.get('pri_improvement', 0)
        drugbank_id = top_alt.get('drugbank_id', '')
        orig_pri = top_alt.get('original_pri', 0)
        alt_pri = top_alt.get('alternative_pri', 0)
        alt_risk = top_alt.get('alt_risk_level', 'Unknown')
        num_int = top_alt.get('num_interactions', 0)
        atc_codes = top_alt.get('atc_codes', '')
        
        therapeutic_class = _get_therapeutic_class(atc_codes)
        quality = "excellent" if ars > 0.4 else "strong" if ars > 0.2 else "reasonable"
        severity_pct = int(sev_red * 100)
        pri_pct = int(pri_imp * 100)
        
        # Build natural language paragraph
        para = f"Based on analysis of the DrugBank knowledge graph, **{original_drug.title()}** (PRI: {orig_pri:.2f}) is contributing to the regimen's interaction burden. "
        para += f"We recommend considering **{alt_name}** ({drugbank_id}) from the {therapeutic_class} class as a {quality} alternative. "
        para += f"This substitution achieves a {severity_pct}% severity reduction and a {pri_pct}% improvement in polypharmacy risk, "
        para += f"resulting in an Alternative Recommendation Score (ARS) of {ars:.3f}. "
        para += f"The alternative would lower the drug's risk profile from PRI {orig_pri:.3f} to {alt_pri:.3f} ({alt_risk} risk level)"
        
        if num_int > 0:
            para += f", with only {num_int} interactions in the current regimen"
        
        para += ". "
        
        # Add clinical evidence if available
        evidence_key = (original_drug.lower(), alt_name.lower())
        if evidence_key in clinical_evidence:
            para += f"Clinical evidence supporting this switch includes: {clinical_evidence[evidence_key]}."
        
        paragraphs.append(para)
    
    if paragraphs:
        result = "\n\n".join(paragraphs)
        result += "\n\n*All alternative recommendations are derived from the DrugBank Knowledge Graph (759,774 DDIs, 4,313 drugs) with DDInter-validated severity classification.*"
        return result
    return None
