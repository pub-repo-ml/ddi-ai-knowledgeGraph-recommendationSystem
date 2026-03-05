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
        
        report += f"\n\n<h3>Interactions ({len(interactions)})</h3>\n"
        report += """<table style="width:100%; border-collapse:collapse; margin:16px 0;">
<thead><tr style="background:#f8f9fa; border-bottom:2px solid #007AFF;">
<th style="padding:12px; text-align:left; color:#007AFF;">Drug Pair</th>
<th style="padding:12px; text-align:left; color:#007AFF;">Severity</th>
<th style="padding:12px; text-align:left; color:#007AFF;">Effect</th>
</tr></thead><tbody>"""
        
        for i in sorted_interactions:
            d1 = i.get('drug1_name', i.get('drug1_id', '?')).title()
            d2 = i.get('drug2_name', i.get('drug2_id', '?')).title()
            sev = i.get('severity', 'Unknown')
            sev_lower = sev.lower()
            
            # Clean severity labels with colors
            if 'contraindicated' in sev_lower:
                sev_badge = "<strong style='color:#FF3B30;'>Contraindicated</strong>"
            elif 'major' in sev_lower:
                sev_badge = "<strong style='color:#FF9500;'>Major</strong>"
            elif 'moderate' in sev_lower:
                sev_badge = "<span style='color:#FFCC00;'>Moderate</span>"
            else:
                sev_badge = "<span style='color:#34C759;'>Minor</span>"
            
            desc = str(i.get('description', 'No description'))
            if len(desc) > 100:
                desc = desc[:97] + "..."
            
            report += f"<tr style='border-bottom:1px solid #E5E5EA;'><td style='padding:12px;'>{d1} + {d2}</td><td style='padding:12px;'>{sev_badge}</td><td style='padding:12px;'>{desc}</td></tr>\n"
        
        report += "</tbody></table>"
        
        # === Clinical Summary (Collapsible) ===
        print("[REPORT] Generating clinical summary...")
        llm_summary = generate_llm_summary(
            llm, sorted_interactions, drug_names, risk_level, regimen_pri,
            resolved_drugs=drugs, shared_se=shared_se, shared_proteins=shared_proteins
        )
        print(f"[REPORT] Summary done ({len(llm_summary)} chars)")
        report += f"""

<details open>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Clinical Summary</summary>

{llm_summary}

</details>"""
    else:
        report += f"\n\n<h3>No Interactions Found</h3><p>No known drug-drug interactions detected between {', '.join(drug_names)}.</p>"
    
    # === PRI RISK ASSESSMENT (collapsible) ===
    if regimen_pri and regimen_pri.get('drug_pris'):
        pri_content = ""
        
        # Show highest risk drug prominently
        if regimen_pri.get('highest_risk_drug'):
            highest = regimen_pri['highest_risk_drug']
            highest_pri = regimen_pri['max_pri']
            pri_content += f"<p><strong>Highest Risk:</strong> {highest.title()} (PRI: {highest_pri:.3f})</p>"
        
        # Summary counts
        high_count = regimen_pri.get('num_high_risk', 0)
        med_count = regimen_pri.get('num_medium_risk', 0)
        if high_count > 0 or med_count > 0:
            risk_counts = []
            if high_count > 0:
                risk_counts.append(f"{high_count} High Risk")
            if med_count > 0:
                risk_counts.append(f"{med_count} Medium Risk")
            pri_content += f"<p>{' | '.join(risk_counts)}</p>"
        
        # PRI details table
        pri_content += """<table style="width:100%; border-collapse:collapse; margin:10px 0; font-size:13px;">
<thead><tr style="background:#f8f9fa;"><th style="padding:8px; text-align:left;">Drug</th><th style="padding:8px;">PRI Score</th><th style="padding:8px;">Risk Level</th><th style="padding:8px;">Interactions</th><th style="padding:8px;">Severe</th></tr></thead><tbody>"""
        for drug_name, pri_data in regimen_pri['drug_pris'].items():
            pri_content += f"<tr style='border-bottom:1px solid #E5E5EA;'><td style='padding:8px;'>{drug_name.title()}</td><td style='padding:8px; text-align:center;'>{pri_data['pri']:.3f}</td><td style='padding:8px; text-align:center;'>{pri_data['risk_level']}</td><td style='padding:8px; text-align:center;'>{pri_data['num_interactions']}</td><td style='padding:8px; text-align:center;'>{pri_data['num_severe']}</td></tr>"
        
        pri_content += """</tbody></table>
<p style="font-size:11px; color:#8E8E93;"><strong>Formula:</strong> PRI = 0.25×Degree + 0.30×WeightedDegree + 0.20×Betweenness + 0.25×SeverityProfile<br/>
<strong>Thresholds:</strong> High Risk (&gt;0.5) • Medium Risk (0.3-0.5) • Lower Risk (&lt;0.3)</p>"""
        
        report += f"""

<details>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Polypharmacy Risk Index</summary>

{pri_content}

</details>"""
    
    # === LLM-Generated Monitoring Recommendations (Collapsible) ===
    if interactions:
        print("[REPORT] Generating monitoring recommendations...")
        monitoring_recommendations = generate_llm_monitoring(
            llm, interactions, drug_names, shared_se, shared_proteins
        )
        print(f"[REPORT] Monitoring done ({len(monitoring_recommendations) if monitoring_recommendations else 0} chars)")
        if monitoring_recommendations:
            report += f"""

<details>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Monitoring Recommendations</summary>

{monitoring_recommendations}

</details>"""
    
    # === COLLAPSIBLE: Drug Details ===
    report += """

<details>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Drug Details</summary>
<table style="width:100%; border-collapse:collapse; margin:10px 0; font-size:13px;">
<thead><tr style="background:#f8f9fa;"><th style="padding:8px; text-align:left;">Drug</th><th style="padding:8px; text-align:left;">DrugBank ID</th></tr></thead><tbody>"""
    for d in drugs:
        db_id = d.get('drugbank_id', 'N/A')
        report += f"<tr style='border-bottom:1px solid #E5E5EA;'><td style='padding:8px;'>{d.get('name', 'Unknown').title()}</td><td style='padding:8px;'><a href='https://go.drugbank.com/drugs/{db_id}' target='_blank'>{db_id}</a></td></tr>"
    report += "</tbody></table></details>"
    
    # === COLLAPSIBLE: Molecular (only if data exists) ===
    if shared_se or shared_proteins:
        report += """

<details>
<summary style="font-weight:600; font-size:15px; cursor:pointer; padding:12px 0;">Molecular Overlap</summary>
"""
        if shared_proteins:
            prots = [f"{name} ({data['gene']})" for name, data in list(shared_proteins.items())[:3]]
            report += f"<p><strong>Shared targets:</strong> {', '.join(prots)}</p>"
        if shared_se:
            ses = [f"{name}" for name, _ in list(shared_se.items())[:5]]
            report += f"<p><strong>Overlapping side effects:</strong> {', '.join(ses)}</p>"
        report += "</details>"
    
    # === COMPACT FOOTER ===
    report += f"""

<hr style="border:none; border-top:1px solid #E5E5EA; margin:20px 0;" />
<p style="text-align:center; font-size:0.8em; color:#888;">
Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} • DrugBank • SIDER • UniProt<br/>
<em>For educational purposes only — consult healthcare professionals</em>
</p>
"""
    
    return report
