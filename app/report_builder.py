"""
Report Builder Module

Generates comprehensive DDI analysis reports with PRI/ARS metrics,
clinical summaries, monitoring recommendations, and alternative suggestions.
"""

from datetime import datetime
from .llm_service import generate_llm_summary, generate_llm_monitoring, generate_llm_alternatives


def build_report(kg, llm, drugs, not_found, interactions, risk_level, risk_score, counts, 
                 shared_se, shared_proteins, alternatives_map, regimen_pri=None):
    """Build clean, modern DDI report with PRI/ARS metrics"""
    
    drug_names = [d.get('name', 'Unknown').title() for d in drugs]
    
    # iOS-style risk colors with gradients
    risk_styles = {
        'CRITICAL': ('linear-gradient(135deg, #FF3B30 0%, #FF2D55 100%)', '#FFF5F5', '#FF3B30', 'Avoid this combination'),
        'HIGH': ('linear-gradient(135deg, #FF9500 0%, #FF3B30 100%)', '#FFF8F0', '#FF9500', 'Use with extreme caution'),
        'MODERATE': ('linear-gradient(135deg, #FFCC00 0%, #FF9500 100%)', '#FFFBF0', '#FF9500', 'Monitor closely'),
        'LOW': ('linear-gradient(135deg, #34C759 0%, #30B0C7 100%)', '#F0FFF5', '#34C759', 'Generally safe')
    }
    gradient, bg_color, text_color, advice = risk_styles.get(risk_level, ('linear-gradient(135deg, #8E8E93 0%, #636366 100%)', '#F5F5F7', '#8E8E93', 'Unknown'))
    
    # === iOS-STYLE RISK CARD ===
    pri_display = ""
    if regimen_pri:
        avg_pri = regimen_pri.get('average_pri', 0)
        pri_gradient = 'linear-gradient(135deg, #FF3B30 0%, #FF2D55 100%)' if avg_pri > 0.5 else 'linear-gradient(135deg, #FF9500 0%, #FFCC00 100%)' if avg_pri >= 0.3 else 'linear-gradient(135deg, #34C759 0%, #30B0C7 100%)'
        pri_display = f"""<div style="display:flex; flex-direction:column; align-items:center; gap:4px; padding:12px 16px; background:rgba(0,0,0,0.03); border-radius:12px;">
<span style="font-size:11px; font-weight:600; color:#8E8E93; text-transform:uppercase; letter-spacing:0.05em;">PRI Score</span>
<span style="font-size:24px; font-weight:700; background:{pri_gradient}; -webkit-background-clip:text; -webkit-text-fill-color:transparent;">{avg_pri:.2f}</span>
</div>"""
    
    report = f"""<div style="background:{bg_color}; border-radius:20px; padding:24px; margin-bottom:24px; box-shadow:0 2px 12px rgba(0,0,0,0.06);">
<div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:16px;">
<div>
<div style="display:inline-flex; align-items:center; gap:8px; padding:8px 18px; background:{gradient}; border-radius:24px; margin-bottom:12px; box-shadow:0 4px 12px rgba(0,0,0,0.15);">
<span style="font-size:14px; font-weight:700; letter-spacing:0.03em; color:white; text-transform:uppercase;">{risk_level} RISK</span>
</div>
<p style="margin:0; color:#000; font-size:17px; font-weight:600;">{', '.join(drug_names)}</p>
<p style="margin:6px 0 0 0; color:#8E8E93; font-size:14px;">{advice}</p>
</div>
{pri_display}
</div>
</div>
"""
    
    if not_found:
        report += f"\n<p style='color:#94a3b8; font-size:0.85rem;'>Not found: {', '.join(not_found)}</p>"
    
    # === INTERACTIONS TABLE ===
    if interactions:
        severity_order = {'contraindicated': 0, 'major': 1, 'moderate': 2, 'minor': 3}
        sorted_interactions = sorted(interactions, 
            key=lambda x: severity_order.get(x.get('severity', '').lower().split()[0], 4))
        
        report += f"\n\n### Interactions ({len(interactions)})\n"
        report += "| Drug Pair | Severity | Effect |\n"
        report += "|-----------|----------|--------|\n"
        
        for i in sorted_interactions:
            d1 = i.get('drug1_name', i.get('drug1_id', '?')).title()
            d2 = i.get('drug2_name', i.get('drug2_id', '?')).title()
            sev = i.get('severity', 'Unknown')
            sev_lower = sev.lower()
            
            # Clean severity labels
            if 'contraindicated' in sev_lower:
                sev_badge = "**Contraindicated**"
            elif 'major' in sev_lower:
                sev_badge = "**Major**"
            elif 'moderate' in sev_lower:
                sev_badge = "Moderate"
            else:
                sev_badge = "Minor"
            
            desc = str(i.get('description', 'No description'))
            if len(desc) > 100:
                desc = desc[:97] + "..."
            
            report += f"| {d1} + {d2} | {sev_badge} | {desc} |\n"
        
        # === Clinical Summary (Collapsible) ===
        llm_summary = generate_llm_summary(
            llm, sorted_interactions, drug_names, risk_level, regimen_pri,
            resolved_drugs=drugs, shared_se=shared_se, shared_proteins=shared_proteins
        )
        report += f"""

<details open>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Clinical Summary</summary>

{llm_summary}

</details>"""
    else:
        report += f"\n\n### No Interactions Found\nNo known drug-drug interactions detected between {', '.join(drug_names)}."
    
    # === PRI RISK ASSESSMENT (collapsible) ===
    if regimen_pri and regimen_pri.get('drug_pris'):
        pri_content = ""
        
        # Show highest risk drug prominently
        if regimen_pri.get('highest_risk_drug'):
            highest = regimen_pri['highest_risk_drug']
            highest_pri = regimen_pri['max_pri']
            pri_content += f"**Highest Risk:** {highest.title()} (PRI: {highest_pri:.3f})\n\n"
        
        # Summary counts
        high_count = regimen_pri.get('num_high_risk', 0)
        med_count = regimen_pri.get('num_medium_risk', 0)
        if high_count > 0 or med_count > 0:
            risk_counts = []
            if high_count > 0:
                risk_counts.append(f"{high_count} High Risk")
            if med_count > 0:
                risk_counts.append(f"{med_count} Medium Risk")
            pri_content += f"{' | '.join(risk_counts)}\n\n"
        
        # PRI details table
        pri_content += """| Drug | PRI Score | Risk Level | Interactions | Severe |
|------|-----------|------------|--------------|--------|"""
        for drug_name, pri_data in regimen_pri['drug_pris'].items():
            pri_content += f"\n| {drug_name.title()} | {pri_data['pri']:.3f} | {pri_data['risk_level']} | {pri_data['num_interactions']} | {pri_data['num_severe']} |"
        
        pri_content += """

**Formula:** PRI = 0.25×Degree + 0.30×WeightedDegree + 0.20×Betweenness + 0.25×SeverityProfile
**Thresholds:** High Risk (>0.5) • Medium Risk (0.3-0.5) • Lower Risk (<0.3)"""
        
        report += f"""

<details>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Polypharmacy Risk Index</summary>

{pri_content}

</details>"""
    
    # === LLM-Generated Alternatives Recommendations (Collapsible) ===
    if alternatives_map:
        alternatives_text = generate_llm_alternatives(llm, alternatives_map, drug_names, interactions)
        if alternatives_text:
            report += f"""

<details>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Alternative Recommendations</summary>

{alternatives_text}

<details style="margin-top:12px;">
<summary style="font-size:13px;">View ARS Score Details</summary>

| Original Drug | Alternative | ARS Score | Severity Reduction | PRI Improvement |
|---------------|-------------|-----------|-------------------|-----------------|"""
            for orig, alts in alternatives_map.items():
                if not alts:
                    continue
                for alt in alts[:3]:
                    ars = alt.get('ars', 0)
                    sev_red = alt.get('normalized_sev_red', 0) * 100
                    pri_imp = alt.get('pri_improvement', 0) * 100
                    alt_link = f"[{alt['name'].title()}](https://go.drugbank.com/drugs/{alt['drugbank_id']})"
                    report += f"\n| {orig.title()} | {alt_link} | **{ars:.3f}** | {sev_red:.0f}% | {pri_imp:.1f}% |"
            
            report += """

**ARS Formula:** ARS = 0.70×(Severity Reduction) + 0.30×(PRI Improvement)
*Higher ARS scores indicate better alternatives that reduce both interaction severity and overall polypharmacy network risk.*

</details>

</details>"""
    
    # === LLM-Generated Monitoring Recommendations (Collapsible) ===
    if interactions:
        monitoring_recommendations = generate_llm_monitoring(
            llm, interactions, drug_names, shared_se, shared_proteins
        )
        if monitoring_recommendations:
            report += f"""

<details>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Monitoring Recommendations</summary>

{monitoring_recommendations}

</details>"""
    
    # === COLLAPSIBLE: Drug Details ===
    report += """

<details>
<summary>Drug Details</summary>

| Drug | DrugBank ID |
|------|-------------|"""
    for d in drugs:
        db_id = d.get('drugbank_id', 'N/A')
        report += f"\n| {d.get('name', 'Unknown').title()} | [{db_id}](https://go.drugbank.com/drugs/{db_id}) |"
    report += "\n\n</details>"
    
    # === COLLAPSIBLE: Molecular (only if data exists) ===
    if shared_se or shared_proteins:
        report += """

<details>
<summary>Molecular Overlap</summary>

"""
        if shared_proteins:
            prots = [f"{name} ({data['gene']})" for name, data in list(shared_proteins.items())[:3]]
            report += f"**Shared targets:** {', '.join(prots)}\n\n"
        if shared_se:
            ses = [f"{name}" for name, _ in list(shared_se.items())[:5]]
            report += f"**Overlapping side effects:** {', '.join(ses)}\n\n"
        report += "</details>"
    
    # === COMPACT FOOTER ===
    report += f"""

---
<p style="text-align:center; font-size:0.8em; color:#888;">
Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} • DrugBank • SIDER • UniProt<br/>
<em>For educational purposes only — consult healthcare professionals</em>
</p>
"""
    
    return report
