"""
Chat Assistant Module

Provides conversational AI assistant for drug interaction queries
with knowledge graph context and conversation memory.
"""


class ConversationMemory:
    """
    Stores conversation context and analysis reports for natural dialogue
    """
    def __init__(self):
        self.report = ""  # Full analysis report
        self.drugs = []
        self.risk_level = ""
        self.interactions = []
        self.alternatives = {}
        self.regimen_pri = {}  # PRI data for each drug
        self.conversation_history = []  # [(role, message), ...]
        self.max_history = 10  # Keep last N exchanges
        
    def update_from_analysis(self, report, drugs, risk, interactions, alternatives, regimen_pri=None):
        """Store analysis results in memory"""
        self.report = report
        self.drugs = drugs
        self.risk_level = risk
        self.interactions = interactions
        self.alternatives = alternatives
        self.regimen_pri = regimen_pri or {}
        
    def add_message(self, role, content):
        """Add message to conversation history"""
        self.conversation_history.append((role, content))
        # Trim to max history
        if len(self.conversation_history) > self.max_history * 2:
            self.conversation_history = self.conversation_history[-self.max_history * 2:]
    
    def get_history_text(self):
        """Get formatted conversation history"""
        if not self.conversation_history:
            return ""
        
        history = []
        for role, content in self.conversation_history[-8:]:  # Last 4 exchanges
            if role == "user":
                history.append(f"User: {content}")
            else:
                history.append(f"Assistant: {content}")
        return "\n".join(history)
    
    def clear(self):
        """Clear memory for new session"""
        self.report = ""
        self.drugs = []
        self.risk_level = ""
        self.interactions = []
        self.alternatives = {}
        self.regimen_pri = {}
        self.conversation_history = []


class NaturalChatAssistant:
    """
    Knowledge Graph-First Conversational Assistant
    
    Prioritizes data from the knowledge graph and only uses LLM's 
    own knowledge when KG data is insufficient.
    """
    
    SYSTEM_PROMPT = """You are a clinical pharmacology assistant powered by a DrugBank Knowledge Graph with advanced risk metrics.

CRITICAL: Your answers must be based on the KNOWLEDGE GRAPH DATA provided below.
- ALWAYS cite specific data from the knowledge graph when available
- When referencing interactions, quote the exact description from the KG
- Mention DrugBank IDs when discussing specific drugs
- Use PRI (Polypharmacy Risk Index) scores to explain drug risk levels
- Use ARS (Alternative Recommendation Score) to justify alternative drug suggestions
- If data is NOT in your knowledge context, clearly state: "This information is not in my knowledge graph, but based on general pharmacology..."

RISK METRICS YOU HAVE ACCESS TO:
1. PRI (Polypharmacy Risk Index): Composite score (0-1) based on:
   - Degree centrality (number of interactions)
   - Weighted degree (severity-weighted interactions)
   - Betweenness centrality (network position)
   - Severity profile (proportion of severe interactions)
   Risk levels: High Risk (>0.5), Medium Risk (0.3-0.5), Lower Risk (<0.3)

2. ARS (Alternative Recommendation Score): Ranks safer alternatives based on:
   - 70% Severity Reduction with current regimen
   - 30% PRI Improvement (lower network-wide risk)
   Higher ARS = Better alternative

Your style:
- Warm and professional, like a knowledgeable pharmacist
- Educational without being condescending
- Use markdown formatting (bold, bullet points) for clarity
- When discussing risk, reference specific PRI scores and risk levels
- When suggesting alternatives, cite ARS scores and explain why they're safer
- Keep responses focused and evidence-based

For greetings/casual chat: respond briefly and naturally.
For drug questions: provide detailed KG-sourced information with risk metrics."""

    def __init__(self, knowledge_graph, llm_client):
        self.kg = knowledge_graph
        self.llm = llm_client
        self.memory = ConversationMemory()
        
    def update_memory(self, report, drugs, risk, interactions, alternatives, regimen_pri=None):
        """Update conversation memory with new analysis including PRI"""
        self.memory.update_from_analysis(report, drugs, risk, interactions, alternatives, regimen_pri)
    
    def extract_drug_from_query(self, message):
        """Extract drug names mentioned in the user's query"""
        msg_lower = message.lower()
        mentioned_drugs = []
        
        # Check analyzed drugs first
        for drug in self.memory.drugs:
            if drug.lower() in msg_lower:
                mentioned_drugs.append(drug)
        
        # Check knowledge graph for any other drug mentions
        for drug_name in self.kg.drugs.keys():
            if drug_name in msg_lower and drug_name not in [d.lower() for d in mentioned_drugs]:
                mentioned_drugs.append(drug_name)
                if len(mentioned_drugs) >= 4:  # Limit to avoid huge context
                    break
        
        return mentioned_drugs
    
    def get_drug_details_from_kg(self, drug_name):
        """Extract comprehensive drug information from knowledge graph"""
        drug_data = self.kg.drugs.get(drug_name.lower(), {})
        if not drug_data:
            return None
        
        details = {
            'name': drug_name.title(),
            'drugbank_id': drug_data.get('drugbank_id', 'Unknown'),
            'description': str(drug_data.get('description', ''))[:500] if str(drug_data.get('description', '')) != 'nan' else '',
            'mechanism': str(drug_data.get('mechanism_of_action', ''))[:600] if str(drug_data.get('mechanism_of_action', '')) != 'nan' else '',
            'pharmacodynamics': str(drug_data.get('pharmacodynamics', ''))[:400] if str(drug_data.get('pharmacodynamics', '')) != 'nan' else '',
            'indication': str(drug_data.get('indication', ''))[:300] if str(drug_data.get('indication', '')) != 'nan' else '',
            'atc_codes': str(drug_data.get('atc_codes', '')) if str(drug_data.get('atc_codes', '')) != 'nan' else '',
            'half_life': str(drug_data.get('half_life', '')) if str(drug_data.get('half_life', '')) != 'nan' else '',
            'route': str(drug_data.get('route', '')) if str(drug_data.get('route', '')) != 'nan' else '',
        }
        
        # Get protein targets
        db_id = drug_data.get('drugbank_id', '')
        proteins = self.kg.proteins.get(db_id, [])[:5]
        if proteins:
            details['proteins'] = [{'name': p.get('name', ''), 'uniprot': p.get('uniprot_id', '')} for p in proteins if p.get('name')]
        
        # Get side effects
        side_effects = self.kg.side_effects.get(db_id, [])[:10]
        if side_effects:
            details['side_effects'] = [se.get('name', '') for se in side_effects if se.get('name')]
        
        return details
    
    def get_interaction_details(self, drug1, drug2):
        """Get specific interaction details from KG"""
        for inter in self.memory.interactions:
            d1 = inter.get('drug1_name', inter.get('drug1_id', '')).lower()
            d2 = inter.get('drug2_name', inter.get('drug2_id', '')).lower()
            if (drug1.lower() in [d1, d2]) and (drug2.lower() in [d1, d2]):
                return inter
        return None
        
    def build_knowledge_context(self, user_message=""):
        """Build comprehensive knowledge context from KG data"""
        context_parts = []
        
        # Extract drugs mentioned in query
        query_drugs = self.extract_drug_from_query(user_message)
        all_drugs = list(set(self.memory.drugs + query_drugs))
        
        if not all_drugs and not self.memory.drugs:
            context_parts.append("=== NO ANALYSIS YET ===")
            context_parts.append("User hasn't analyzed any drugs yet. Guide them to use the left panel.")
            return "\n".join(context_parts)
        
        # Add analysis summary
        if self.memory.report:
            context_parts.append("=== ANALYSIS SUMMARY ===")
            context_parts.append(f"Analyzed drugs: {', '.join(self.memory.drugs)}")
            context_parts.append(f"Risk Level: {self.memory.risk_level}")
            context_parts.append(f"Total interactions found: {len(self.memory.interactions)}")
        
        # Add detailed drug information from KG
        context_parts.append("\n=== KNOWLEDGE GRAPH: DRUG DATA ===")
        for drug_name in all_drugs[:5]:
            details = self.get_drug_details_from_kg(drug_name)
            if details:
                context_parts.append(f"\n### {details['name']} ({details['drugbank_id']})")
                
                if details.get('description'):
                    context_parts.append(f"**Description:** {details['description']}")
                
                if details.get('mechanism'):
                    context_parts.append(f"**Mechanism of Action:** {details['mechanism']}")
                
                if details.get('pharmacodynamics'):
                    context_parts.append(f"**Pharmacodynamics:** {details['pharmacodynamics']}")
                
                if details.get('indication'):
                    context_parts.append(f"**Indication:** {details['indication']}")
                
                if details.get('proteins'):
                    prot_str = ', '.join([f"{p['name']} ({p['uniprot']})" for p in details['proteins'][:3]])
                    context_parts.append(f"**Protein Targets:** {prot_str}")
                
                if details.get('side_effects'):
                    se_str = ', '.join(details['side_effects'][:8])
                    context_parts.append(f"**Known Side Effects:** {se_str}")
                
                if details.get('half_life'):
                    context_parts.append(f"**Half-life:** {details['half_life']}")
        
        # Add interaction details from KG
        if self.memory.interactions:
            context_parts.append("\n=== KNOWLEDGE GRAPH: INTERACTIONS ===")
            for inter in self.memory.interactions[:8]:
                d1 = inter.get('drug1_name', inter.get('drug1_id', ''))
                d2 = inter.get('drug2_name', inter.get('drug2_id', ''))
                sev = inter.get('severity', 'Unknown')
                desc = str(inter.get('description', ''))[:400]
                context_parts.append(f"\n**{d1} + {d2}** (Severity: {sev})")
                context_parts.append(f"Description: {desc}")
        
        # Add alternatives from KG with ARS scores
        if self.memory.alternatives:
            context_parts.append("\n=== KNOWLEDGE GRAPH: ALTERNATIVES WITH ARS ===")
            for drug, alts in list(self.memory.alternatives.items())[:4]:
                if alts:
                    context_parts.append(f"\n**Alternatives to {drug.title()}:**")
                    for alt in alts[:4]:
                        alt_name = alt['name']
                        ars = alt.get('ars', 0)
                        sev_red = alt.get('normalized_sev_red', 0) * 100
                        pri_imp = alt.get('pri_improvement', 0) * 100
                        context_parts.append(f"- {alt_name}: ARS={ars:.3f} (Severity reduction: {sev_red:.0f}%, PRI improvement: {pri_imp:.1f}%)")
        
        # Add PRI risk assessment data
        if self.memory.regimen_pri and self.memory.regimen_pri.get('drug_pris'):
            context_parts.append("\n=== POLYPHARMACY RISK INDEX (PRI) ===")
            context_parts.append("PRI Formula: 0.25×Degree + 0.30×WeightedDegree + 0.20×Betweenness + 0.25×SeverityProfile")
            context_parts.append("Risk Levels: High Risk (>0.5), Medium Risk (0.3-0.5), Lower Risk (<0.3)")
            context_parts.append(f"Average Regimen PRI: {self.memory.regimen_pri.get('average_pri', 0):.3f}")
            context_parts.append(f"Highest Risk Drug: {self.memory.regimen_pri.get('highest_risk_drug', 'N/A')}")
            
            for drug_name, pri_data in self.memory.regimen_pri['drug_pris'].items():
                context_parts.append(f"\n**{drug_name.title()}:**")
                context_parts.append(f"  PRI Score: {pri_data['pri']:.3f} ({pri_data['risk_level']})")
                context_parts.append(f"  Total Interactions: {pri_data['num_interactions']}")
                context_parts.append(f"  Severe Interactions: {pri_data['num_severe']}")
        
        return "\n".join(context_parts)
    
    def respond(self, user_message, model_name="Llama3"):
        """
        Generate a KG-informed response to the user's message
        """
        # Add user message to history
        self.memory.add_message("user", user_message)
        
        # Build comprehensive knowledge context
        knowledge = self.build_knowledge_context(user_message)
        history = self.memory.get_history_text()
        
        prompt = f"""{self.SYSTEM_PROMPT}

=== KNOWLEDGE GRAPH DATA ===
{knowledge}

=== CONVERSATION HISTORY ===
{history}

=== USER MESSAGE ===
{user_message}

Provide a helpful response. Base your answer on the KNOWLEDGE GRAPH DATA above. 
If the information isn't in the knowledge graph, state that clearly before adding general knowledge:"""

        # Generate response
        response = self.llm.generate(prompt, model_name)
        
        # Store assistant response in history
        self.memory.add_message("assistant", response)
        
        return response
