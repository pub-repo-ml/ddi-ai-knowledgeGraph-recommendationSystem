"""
Knowledge Graph Module

Handles loading and querying the DrugBank-based drug interaction database.
Provides drug identification, interaction detection, risk scoring, and
alternative drug recommendations using PRI and ARS metrics.
"""

import os
import re
import pandas as pd
from collections import defaultdict
from difflib import SequenceMatcher


class KnowledgeGraph:
    """Drug-Drug Interaction Knowledge Graph with Alternative Drug Finder"""
    
    def __init__(self):
        self.drugs = {}
        self.drugs_by_id = {}
        self.ddis = []
        self.ddi_index = {}  # {(drug1_id, drug2_id): ddi_info}
        self.side_effects = {}
        self.proteins = {}
        self.atc_index = defaultdict(list)  # {atc_prefix: [drug_ids]}
        self.loaded = False
        
        # Common drug name aliases (brand -> generic)
        self.aliases = {
            'aspirin': 'acetylsalicylic acid', 'tylenol': 'acetaminophen',
            'advil': 'ibuprofen', 'motrin': 'ibuprofen', 'coumadin': 'warfarin',
            'lipitor': 'atorvastatin', 'zocor': 'simvastatin', 'plavix': 'clopidogrel',
            'nexium': 'esomeprazole', 'prilosec': 'omeprazole', 'zoloft': 'sertraline',
            'prozac': 'fluoxetine', 'xanax': 'alprazolam', 'valium': 'diazepam',
            # ACE inhibitors
            'cardace': 'ramipril', 'altace': 'ramipril', 'tritace': 'ramipril',
            'vasotec': 'enalapril', 'zestril': 'lisinopril', 'prinivil': 'lisinopril',
            'lotensin': 'benazepril', 'capoten': 'captopril',
            # Beta blockers
            'lopressor': 'metoprolol', 'toprol': 'metoprolol', 'tenormin': 'atenolol',
            'coreg': 'carvedilol', 'inderal': 'propranolol',
            # Calcium channel blockers
            'norvasc': 'amlodipine', 'cardizem': 'diltiazem', 'calan': 'verapamil',
            # Diuretics
            'lasix': 'furosemide', 'bumex': 'bumetanide', 'demadex': 'torsemide',
            # Statins
            'crestor': 'rosuvastatin', 'lescol': 'fluvastatin', 'pravachol': 'pravastatin',
            # Anticoagulants
            'eliquis': 'apixaban', 'xarelto': 'rivaroxaban', 'pradaxa': 'dabigatran',
            # Diabetes
            'glucophage': 'metformin', 'januvia': 'sitagliptin', 'jardiance': 'empagliflozin',
            # Pain
            'celebrex': 'celecoxib', 'voltaren': 'diclofenac', 'aleve': 'naproxen',
            'ultram': 'tramadol', 'vicodin': 'hydrocodone', 'percocet': 'oxycodone',
            # Antibiotics
            'augmentin': 'amoxicillin', 'zithromax': 'azithromycin', 'cipro': 'ciprofloxacin',
            # GI
            'pepcid': 'famotidine', 'zantac': 'ranitidine', 'prevacid': 'lansoprazole',
        }
        
        # Severity weights for risk calculation
        self.severity_weights = {
            'contraindicated': 1.0,
            'major': 0.7,
            'moderate': 0.4,
            'minor': 0.15,
            'unknown': 0.2
        }
        
        # Drug name list for fuzzy matching
        self.drug_names = []
    
    def load(self):
        """Load knowledge graph from CSV files"""
        base = "knowledge_graph_fact_based/neo4j_export"
        
        # Load drugs
        if os.path.exists(f"{base}/drugs.csv"):
            df = pd.read_csv(f"{base}/drugs.csv", low_memory=False)
            for _, row in df.iterrows():
                name = str(row.get('name', '')).lower().strip()
                drug_id = row.get('drugbank_id', '')
                if name and drug_id:
                    drug_data = dict(row)
                    self.drugs[name] = drug_data
                    self.drugs_by_id[drug_id] = drug_data
                    
                    # Build ATC index for finding alternatives
                    atc = str(row.get('atc_codes', ''))
                    if atc and atc != 'nan':
                        for code in atc.split('|'):
                            if len(code) >= 4:
                                # Index by first 4 chars (therapeutic subgroup)
                                prefix = code[:4]
                                self.atc_index[prefix].append(drug_id)
                                # Also index by first 5 chars (chemical subgroup)
                                if len(code) >= 5:
                                    prefix5 = code[:5]
                                    self.atc_index[prefix5].append(drug_id)
        
        # Load DDIs and build index
        if os.path.exists(f"{base}/ddi_edges.csv"):
            df = pd.read_csv(f"{base}/ddi_edges.csv", low_memory=False)
            self.ddis = df.to_dict('records')
            
            # Build DDI lookup index
            for ddi in self.ddis:
                d1 = ddi.get('drug1_id', ddi.get('source', ''))
                d2 = ddi.get('drug2_id', ddi.get('target', ''))
                if d1 and d2:
                    # Store both directions for easy lookup
                    self.ddi_index[(d1, d2)] = ddi
                    self.ddi_index[(d2, d1)] = ddi
        
        # Load side effects (from SIDER + FAERS)
        if os.path.exists(f"{base}/drug_side_effect_edges.csv"):
            df = pd.read_csv(f"{base}/drug_side_effect_edges.csv", low_memory=False)
            for _, row in df.iterrows():
                drug_id = row.get('drug_id', '')
                if drug_id not in self.side_effects:
                    self.side_effects[drug_id] = []
                self.side_effects[drug_id].append({
                    'name': row.get('side_effect_name', row.get('umls_name', '')),
                    'umls_cui': row.get('umls_cui', ''),
                    'frequency': row.get('frequency', ''),
                    'source': row.get('source', 'sider'),
                })
        
        # Load diseases (from CTD)
        self.diseases = {}
        self.drug_diseases = {}
        if os.path.exists(f"{base}/drug_disease_edges.csv"):
            df = pd.read_csv(f"{base}/drug_disease_edges.csv", low_memory=False)
            for _, row in df.iterrows():
                drug_id = row.get('drug_id', '')
                disease_id = row.get('disease_id', '')
                disease_name = row.get('disease_name', '')
                if drug_id and disease_id:
                    if drug_id not in self.drug_diseases:
                        self.drug_diseases[drug_id] = []
                    self.drug_diseases[drug_id].append({
                        'disease_id': disease_id,
                        'name': disease_name
                    })
                    self.diseases[disease_id] = disease_name
        
        # Load pathways (from CTD)
        self.pathways = {}
        self.drug_pathways = {}
        if os.path.exists(f"{base}/drug_pathway_edges.csv"):
            df = pd.read_csv(f"{base}/drug_pathway_edges.csv", low_memory=False)
            for _, row in df.iterrows():
                drug_id = row.get('drug_id', '')
                pathway_id = row.get('pathway_id', '')
                pathway_name = row.get('pathway_name', '')
                if drug_id and pathway_id:
                    if drug_id not in self.drug_pathways:
                        self.drug_pathways[drug_id] = []
                    self.drug_pathways[drug_id].append({
                        'pathway_id': pathway_id,
                        'name': pathway_name
                    })
                    self.pathways[pathway_id] = pathway_name
        
        # Load proteins
        if os.path.exists(f"{base}/drug_protein_edges.csv"):
            df = pd.read_csv(f"{base}/drug_protein_edges.csv", low_memory=False)
            for _, row in df.iterrows():
                drug_id = row.get('drug_id', '')
                if drug_id not in self.proteins:
                    self.proteins[drug_id] = []
                self.proteins[drug_id].append({
                    'name': row.get('protein_name', ''),
                    'gene': row.get('gene_name', ''),
                })
        
        # Build list of drug names for fuzzy matching
        self.drug_names = list(self.drugs.keys())
        
        self.loaded = True
        disease_count = len(self.diseases) if hasattr(self, 'diseases') else 0
        pathway_count = len(self.pathways) if hasattr(self, 'pathways') else 0
        return f"Loaded {len(self.drugs):,} drugs, {len(self.ddis):,} DDIs, {disease_count} diseases, {pathway_count} pathways, {len(self.atc_index)} ATC groups"
    
    def parse_drug_input(self, raw_input):
        """Parse drug input with various separators: +, comma, newline, 'and'"""
        # Normalize separators
        text = raw_input.lower()
        # Replace various separators with comma
        text = re.sub(r'\s*\+\s*', ',', text)  # + separator
        text = re.sub(r'\s+and\s+', ',', text)  # "and" separator
        text = re.sub(r'\s*[;|]\s*', ',', text)  # semicolon, pipe
        text = re.sub(r'\n+', ',', text)  # newlines
        
        # Split and clean
        drugs = [d.strip() for d in text.split(',') if d.strip()]
        # Remove duplicates while preserving order
        seen = set()
        unique_drugs = []
        for d in drugs:
            if d not in seen:
                seen.add(d)
                unique_drugs.append(d)
        return unique_drugs
    
    def fuzzy_match(self, query, threshold=0.6):
        """Find closest drug name matches using string similarity"""
        query = query.lower().strip()
        
        # First check exact match
        if query in self.drugs:
            return [(query, 1.0, self.drugs[query])]
        
        # Check aliases
        if query in self.aliases:
            alias_name = self.aliases[query]
            if alias_name in self.drugs:
                return [(alias_name, 1.0, self.drugs[alias_name])]
        
        # Check partial match
        for name in self.drug_names:
            if query in name or name in query:
                return [(name, 0.95, self.drugs[name])]
        
        # Fuzzy match using SequenceMatcher
        matches = []
        for name in self.drug_names:
            ratio = SequenceMatcher(None, query, name).ratio()
            if ratio >= threshold:
                matches.append((name, ratio, self.drugs[name]))
        
        # Sort by similarity
        matches.sort(key=lambda x: -x[1])
        return matches[:5]  # Return top 5 matches
    
    def identify_drugs(self, raw_input):
        """
        Parse input and identify drugs with fuzzy matching.
        Returns: (found_drugs, suggestions, not_found)
        """
        parsed_names = self.parse_drug_input(raw_input)
        
        found_drugs = []  # List of (input_name, matched_name, drug_data)
        suggestions = {}  # {input_name: [(match_name, score, drug_data), ...]}
        not_found = []    # Names with no good matches
        
        for name in parsed_names:
            matches = self.fuzzy_match(name)
            
            if not matches:
                not_found.append(name)
            elif matches[0][1] >= 0.95:  # High confidence match
                found_drugs.append((name, matches[0][0], matches[0][2]))
            elif matches[0][1] >= 0.6:   # Possible matches - need confirmation
                suggestions[name] = matches
            else:
                not_found.append(name)
        
        return found_drugs, suggestions, not_found
    
    def resolve(self, name):
        """Resolve drug name to database entry"""
        n = name.lower().strip()
        if n in self.aliases:
            n = self.aliases[n]
        if n in self.drugs:
            return self.drugs[n]
        for k, v in self.drugs.items():
            if n in k or k in n:
                return v
        return None
    
    def get_severity_weight(self, severity_str):
        """Get numerical weight for severity string"""
        sev = severity_str.lower() if severity_str else ''
        for key, weight in self.severity_weights.items():
            if key in sev:
                return weight
        return 0.2  # default unknown
    
    def get_interaction(self, drug1_id, drug2_id):
        """Get interaction between two drugs"""
        return self.ddi_index.get((drug1_id, drug2_id))
    
    def get_interactions(self, drug_ids):
        """Find all interactions between a set of drugs"""
        interactions = []
        id_list = list(drug_ids)
        for i in range(len(id_list)):
            for j in range(i + 1, len(id_list)):
                ddi = self.get_interaction(id_list[i], id_list[j])
                if ddi:
                    interactions.append(ddi)
        return interactions
    
    def calculate_risk_score(self, drug_ids):
        """Calculate polypharmacy risk score for a set of drugs"""
        interactions = self.get_interactions(drug_ids)
        if not interactions:
            return 0.0, [], {}
        
        score = 0.0
        counts = {'contraindicated': 0, 'major': 0, 'moderate': 0, 'minor': 0}
        
        for i in interactions:
            sev = i.get('severity', '').lower()
            weight = self.get_severity_weight(sev)
            score += weight
            
            for key in counts:
                if key in sev:
                    counts[key] += 1
                    break
        
        # Normalize score (max 1.0)
        score = min(score / max(len(interactions), 1), 1.0)
        return score, interactions, counts
    
    def find_alternatives(self, drug_id, other_drug_ids, max_alternatives=5):
        """Find alternative drugs with lower interaction risk"""
        drug_data = self.drugs_by_id.get(drug_id, {})
        if not drug_data:
            return []
        
        atc = str(drug_data.get('atc_codes', ''))
        if not atc or atc == 'nan':
            return []
        
        # Get ATC prefixes for this drug
        prefixes = []
        for code in atc.split('|'):
            if len(code) >= 5:
                prefixes.append(code[:5])
            if len(code) >= 4:
                prefixes.append(code[:4])
        
        # Find candidate alternatives from same therapeutic class
        candidates = set()
        for prefix in prefixes:
            for cand_id in self.atc_index.get(prefix, []):
                if cand_id != drug_id and cand_id not in other_drug_ids:
                    candidates.add(cand_id)
        
        if not candidates:
            return []
        
        # Calculate risk for each alternative
        original_risk, _, _ = self.calculate_risk_score(set(other_drug_ids) | {drug_id})
        
        alternatives = []
        for cand_id in candidates:
            cand_data = self.drugs_by_id.get(cand_id, {})
            if not cand_data:
                continue
            
            # Calculate risk with this alternative
            test_ids = set(other_drug_ids) | {cand_id}
            alt_risk, alt_interactions, _ = self.calculate_risk_score(test_ids)
            
            # Get specific interaction with each other drug
            interactions_with_others = []
            for other_id in other_drug_ids:
                ddi = self.get_interaction(cand_id, other_id)
                if ddi:
                    interactions_with_others.append(ddi)
            
            if alt_risk < original_risk:
                alternatives.append({
                    'drug_id': cand_id,
                    'name': cand_data.get('name', ''),
                    'drugbank_id': cand_id,
                    'atc_codes': cand_data.get('atc_codes', ''),
                    'original_risk': original_risk,
                    'alternative_risk': alt_risk,
                    'risk_reduction': original_risk - alt_risk,
                    'num_interactions': len(interactions_with_others),
                    'interactions': interactions_with_others
                })
        
        # Sort by risk reduction (best first)
        alternatives.sort(key=lambda x: -x['risk_reduction'])
        return alternatives[:max_alternatives]
    
    # Polypharmacy Risk Index (PRI) Calculations
    
    def _compute_network_stats(self):
        """Compute network-wide statistics for PRI normalization (called once on load)"""
        if hasattr(self, '_network_stats'):
            return self._network_stats
        
        # Build adjacency info for each drug
        drug_interactions = {}  # drug_id -> list of (other_id, severity_weight)
        
        for (d1, d2), ddi in self.ddi_index.items():
            if d1 not in drug_interactions:
                drug_interactions[d1] = []
            sev = ddi.get('severity', '')
            weight = self.get_severity_weight(sev)
            drug_interactions[d1].append((d2, weight))
        
        # Compute max values for normalization
        max_degree = 0
        max_weighted = 0
        all_betweenness = []  # Simplified: degree-based proxy
        
        for drug_id, interactions in drug_interactions.items():
            degree = len(interactions)
            weighted = sum(w for _, w in interactions)
            max_degree = max(max_degree, degree)
            max_weighted = max(max_weighted, weighted)
            # Use degree as betweenness proxy (full betweenness is expensive)
            all_betweenness.append(degree)
        
        max_betweenness = max(all_betweenness) if all_betweenness else 1
        
        self._network_stats = {
            'drug_interactions': drug_interactions,
            'max_degree': max_degree or 1,
            'max_weighted': max_weighted or 1,
            'max_betweenness': max_betweenness or 1,
            'num_drugs': len(drug_interactions)
        }
        return self._network_stats
    
    def calculate_pri(self, drug_id):
        """
        Calculate Polypharmacy Risk Index (PRI) for a single drug.
        
        PRI(d) = 0.25 * C_degree + 0.30 * C_weighted + 0.20 * C_betweenness + 0.25 * S(d)
        
        Components:
        - C_degree: Normalized interaction count (how many drugs it interacts with)
        - C_weighted: Severity-weighted interaction sum (contraindicated=10, major=7, etc.)
        - C_betweenness: Network centrality (proxy: normalized degree)
        - S: Severity profile (proportion of severe interactions)
        
        Returns: dict with PRI score and component breakdown
        """
        stats = self._compute_network_stats()
        drug_ints = stats['drug_interactions'].get(drug_id, [])
        
        if not drug_ints:
            return {
                'pri': 0.0,
                'risk_level': 'Lower Risk',
                'degree': 0, 'c_degree': 0.0,
                'weighted_sum': 0, 'c_weighted': 0.0,
                'c_betweenness': 0.0,
                'severity_profile': 0.0,
                'num_interactions': 0,
                'num_severe': 0
            }
        
        # Component calculations
        degree = len(drug_ints)
        weighted_sum = sum(w for _, w in drug_ints)
        
        # Severity profile: proportion of severe (contraindicated + major) interactions
        severe_count = sum(1 for _, w in drug_ints if w >= 0.7)  # major (0.7) or contraindicated (1.0)
        severity_profile = severe_count / degree if degree > 0 else 0
        
        # Normalize components (0-1 scale)
        c_degree = degree / stats['max_degree']
        c_weighted = weighted_sum / stats['max_weighted']
        c_betweenness = degree / stats['max_betweenness']  # Proxy for betweenness
        
        # PRI formula from methods brief
        pri = (0.25 * c_degree + 
               0.30 * c_weighted + 
               0.20 * c_betweenness + 
               0.25 * severity_profile)
        
        # Risk classification from methods brief
        if pri > 0.5:
            risk_level = 'High Risk'
        elif pri >= 0.3:
            risk_level = 'Medium Risk'
        else:
            risk_level = 'Lower Risk'
        
        return {
            'pri': round(pri, 3),
            'risk_level': risk_level,
            'degree': degree,
            'c_degree': round(c_degree, 3),
            'weighted_sum': round(weighted_sum, 2),
            'c_weighted': round(c_weighted, 3),
            'c_betweenness': round(c_betweenness, 3),
            'severity_profile': round(severity_profile, 3),
            'num_interactions': degree,
            'num_severe': severe_count
        }
    
    def calculate_regimen_pri(self, drug_ids):
        """
        Calculate aggregate PRI statistics for a medication regimen.
        
        Returns: dict with per-drug PRIs, average, and max risk drug
        """
        drug_pris = {}
        max_pri = 0
        max_pri_drug = None
        
        for drug_id in drug_ids:
            pri_data = self.calculate_pri(drug_id)
            drug_name = self.drugs_by_id.get(drug_id, {}).get('name', drug_id)
            drug_pris[drug_name] = pri_data
            
            if pri_data['pri'] > max_pri:
                max_pri = pri_data['pri']
                max_pri_drug = drug_name
        
        avg_pri = sum(p['pri'] for p in drug_pris.values()) / len(drug_pris) if drug_pris else 0
        
        return {
            'drug_pris': drug_pris,
            'average_pri': round(avg_pri, 3),
            'max_pri': round(max_pri, 3),
            'highest_risk_drug': max_pri_drug,
            'num_high_risk': sum(1 for p in drug_pris.values() if p['risk_level'] == 'High Risk'),
            'num_medium_risk': sum(1 for p in drug_pris.values() if p['risk_level'] == 'Medium Risk')
        }
    
    def calculate_ars(self, original_drug_id, alternative_drug_id, other_drug_ids):
        """
        Calculate Alternative Recommendation Score (ARS) for a drug substitution.
        
        ARS = 0.70 * (Severity Reduction / W_max) + 0.30 * (PRI_original - PRI_alternative)
        
        Where:
        - Severity Reduction: Sum of severity weight reductions with regimen drugs
        - W_max: 10 * |other_drugs| (maximum possible reduction)
        - PRI diff: Improvement in network-wide risk
        
        Returns: dict with ARS score and components
        """
        other_ids = list(other_drug_ids)
        
        # Calculate severity weights with original and alternative
        original_severity_sum = 0
        alt_severity_sum = 0
        
        for other_id in other_ids:
            # Original drug's interactions
            orig_ddi = self.get_interaction(original_drug_id, other_id)
            if orig_ddi:
                original_severity_sum += self.get_severity_weight(orig_ddi.get('severity', ''))
            
            # Alternative drug's interactions
            alt_ddi = self.get_interaction(alternative_drug_id, other_id)
            if alt_ddi:
                alt_severity_sum += self.get_severity_weight(alt_ddi.get('severity', ''))
        
        # Severity reduction
        severity_reduction = original_severity_sum - alt_severity_sum
        w_max = 1.0 * len(other_ids)  # Max possible reduction (contraindicated weight = 1.0 in our system)
        normalized_sev_red = severity_reduction / w_max if w_max > 0 else 0
        
        # PRI improvement
        orig_pri = self.calculate_pri(original_drug_id)['pri']
        alt_pri = self.calculate_pri(alternative_drug_id)['pri']
        pri_improvement = orig_pri - alt_pri
        
        # ARS formula (0.70 severity + 0.30 PRI)
        ars = 0.70 * max(0, normalized_sev_red) + 0.30 * max(0, pri_improvement)
        
        return {
            'ars': round(ars, 3),
            'severity_reduction': round(severity_reduction, 3),
            'normalized_sev_red': round(normalized_sev_red, 3),
            'original_severity': round(original_severity_sum, 3),
            'alternative_severity': round(alt_severity_sum, 3),
            'original_pri': round(orig_pri, 3),
            'alternative_pri': round(alt_pri, 3),
            'pri_improvement': round(pri_improvement, 3)
        }
    
    def find_alternatives_with_ars(self, drug_id, other_drug_ids, max_alternatives=5):
        """
        Find alternative drugs ranked by Alternative Recommendation Score (ARS).
        Enhanced version of find_alternatives with PRI/ARS metrics.
        """
        drug_data = self.drugs_by_id.get(drug_id, {})
        if not drug_data:
            return []
        
        atc = str(drug_data.get('atc_codes', ''))
        if not atc or atc == 'nan':
            return []
        
        # Get ATC prefixes for this drug
        prefixes = []
        for code in atc.split('|'):
            if len(code) >= 5:
                prefixes.append(code[:5])
            if len(code) >= 4:
                prefixes.append(code[:4])
        
        # Find candidate alternatives from same therapeutic class
        candidates = set()
        for prefix in prefixes:
            for cand_id in self.atc_index.get(prefix, []):
                if cand_id != drug_id and cand_id not in other_drug_ids:
                    candidates.add(cand_id)
        
        if not candidates:
            return []
        
        # Original PRI for comparison
        orig_pri_data = self.calculate_pri(drug_id)
        
        alternatives = []
        for cand_id in candidates:
            cand_data = self.drugs_by_id.get(cand_id, {})
            if not cand_data:
                continue
            
            # Calculate ARS for this substitution
            ars_data = self.calculate_ars(drug_id, cand_id, other_drug_ids)
            
            # Only include if there's improvement
            if ars_data['ars'] > 0 or ars_data['pri_improvement'] > 0:
                # Get specific interactions with regimen drugs
                interactions_with_others = []
                for other_id in other_drug_ids:
                    ddi = self.get_interaction(cand_id, other_id)
                    if ddi:
                        interactions_with_others.append(ddi)
                
                alt_pri_data = self.calculate_pri(cand_id)
                
                alternatives.append({
                    'drug_id': cand_id,
                    'name': cand_data.get('name', ''),
                    'drugbank_id': cand_id,
                    'atc_codes': cand_data.get('atc_codes', ''),
                    # ARS metrics
                    'ars': ars_data['ars'],
                    'severity_reduction': ars_data['severity_reduction'],
                    'normalized_sev_red': ars_data['normalized_sev_red'],
                    'pri_improvement': ars_data['pri_improvement'],
                    # PRI comparison
                    'original_pri': orig_pri_data['pri'],
                    'alternative_pri': alt_pri_data['pri'],
                    'alt_risk_level': alt_pri_data['risk_level'],
                    # Interaction details
                    'num_interactions': len(interactions_with_others),
                    'interactions': interactions_with_others,
                    # Legacy compatibility fields
                    'risk_reduction': ars_data['ars'],  # Map to old field for compatibility
                    'original_risk': orig_pri_data['pri'],
                    'alternative_risk': alt_pri_data['pri']
                })
        
        # Sort by ARS (highest first = best alternative)
        alternatives.sort(key=lambda x: -x['ars'])
        return alternatives[:max_alternatives]
