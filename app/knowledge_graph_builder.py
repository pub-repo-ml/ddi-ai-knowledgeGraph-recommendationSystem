#!/usr/bin/env python3
"""
Knowledge Graph Builder Module

Builds a cardiovascular/antithrombotic drug knowledge graph from DrugBank XML.
This allows users to provide their own DrugBank data (respecting licensing)
and generates the required CSV files at runtime.

Data Sources:
- DrugBank XML: User-provided (academic license required)
- CTD: Auto-fetched (free for academic use)
- SIDER: Auto-fetched (CC BY-NC-SA 4.0)
- FAERS: Auto-fetched (public domain - FDA)
- DDInter: Severity reference (CC BY-NC-SA 4.0)

Filtering logic:
- Cardiovascular: ATC code starts with "C"
- Antithrombotic: ATC code starts with "B01"
- DDI included if at least one drug is cardiovascular OR antithrombotic
"""

import os
import sys
import json
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional, Tuple


# =============================================================================
# Data Classes
# =============================================================================

@dataclass
class Drug:
    """Drug entity from DrugBank"""
    drugbank_id: str
    name: str
    description: str = ""
    cas_number: str = ""
    categories: List[str] = field(default_factory=list)
    atc_codes: List[str] = field(default_factory=list)
    targets: List[str] = field(default_factory=list)
    enzymes: List[str] = field(default_factory=list)
    indication: str = ""
    mechanism: str = ""
    half_life: str = ""
    synonyms: List[str] = field(default_factory=list)
    is_cardiovascular: bool = False
    is_antithrombotic: bool = False


@dataclass 
class DDI:
    """Drug-Drug Interaction"""
    drug1_id: str
    drug2_id: str
    drug1_name: str
    drug2_name: str
    description: str = ""
    severity: str = "unknown"


@dataclass
class Protein:
    """Protein target from DrugBank"""
    uniprot_id: str
    name: str
    gene_name: str = ""


@dataclass
class SideEffect:
    """Side effect from reference data"""
    name: str
    umls_cui: str = ""
    frequency: str = ""
    source: str = ""  # "sider" or "faers"


@dataclass
class Disease:
    """Disease association from CTD"""
    disease_id: str
    name: str
    direct_evidence: str = ""
    inference_score: str = ""


@dataclass
class Pathway:
    """Pathway association from CTD"""
    pathway_id: str
    name: str
    p_value: str = ""


# =============================================================================
# Knowledge Graph Builder - Cardiovascular & Antithrombotic Filter
# =============================================================================

class CardioKnowledgeGraphBuilder:
    """
    Builds KG from DrugBank XML filtered to cardiovascular and antithrombotic drugs.
    
    Filtering logic:
    - Cardiovascular: ATC code starts with "C"
    - Antithrombotic: ATC code starts with "B01"
    - DDI included if at least one drug is cardiovascular OR antithrombotic
    """
    
    NAMESPACE = {'db': 'http://www.drugbank.ca'}
    
    def __init__(self, drugbank_xml_path: str):
        self.xml_path = drugbank_xml_path
        
        # ATC lookup: drug_id -> list of ATC codes
        self.atc_lookup: Dict[str, List[str]] = {}
        
        # Name to ID lookup for DDI resolution
        self.name_to_id: Dict[str, str] = {}
        
        # Filtered data
        self.drugs: Dict[str, Drug] = {}
        self.ddis: List[DDI] = []
        self.proteins: Dict[str, Protein] = {}
        self.categories: Set[str] = set()
        self.side_effects: Dict[str, List[SideEffect]] = {}
        self.diseases: Dict[str, Disease] = {}  # disease_id -> Disease
        self.pathways: Dict[str, Pathway] = {}  # pathway_id -> Pathway
        self.drug_diseases: Dict[str, List[str]] = {}  # drug_id -> [disease_ids]
        self.drug_pathways: Dict[str, List[str]] = {}  # drug_id -> [pathway_ids]
        
        # Stats
        self.stats = {
            'total_drugs': 0,
            'cardiovascular_drugs': 0,
            'antithrombotic_drugs': 0,
            'total_ddis': 0,
            'filtered_ddis': 0,
        }
        
        # Reference data paths (shareable - included in repo)
        self.base_dir = Path(__file__).parent.parent
        self.external_data_dir = self.base_dir / "external_data"
        self.scripts_dir = self.base_dir / "scripts"
        
        # External data cache paths
        self.faers_path = self.external_data_dir / "faers_comprehensive_reports.json"
        self.high_risk_path = self.external_data_dir / "high_risk_drug_classes_reference.json"
        self.ctd_cache_path = self.external_data_dir / "ctd_cache.json"
        self.sider_cache_path = self.external_data_dir / "sider_cache.json"
        self.ddinter_cache_path = self.external_data_dir / "ddinter_cache.json"
        
        # Loaded reference data
        self.faers_data = {}
        self.high_risk_classes = {}
        self.ctd_data = {}
        self.sider_data = {}
        self.ddinter_data = {}
    
    def classify_atc(self, atc_codes: List[str]) -> Tuple[bool, bool]:
        """
        Classify drug based on ATC codes.
        Returns (is_cardiovascular, is_antithrombotic)
        """
        if not atc_codes:
            return False, False
        
        is_cardiovascular = any(code.startswith("C") for code in atc_codes)
        is_antithrombotic = any(code.startswith("B01") for code in atc_codes)
        
        return is_cardiovascular, is_antithrombotic
    
    def load_reference_data(self):
        """Load shareable reference data files, auto-fetching if not cached"""
        print("Loading reference data...")
        
        # Ensure external_data directory exists
        self.external_data_dir.mkdir(parents=True, exist_ok=True)
        
        # Auto-fetch CTD if not cached
        if not self.ctd_cache_path.exists():
            self._auto_fetch_ctd()
        
        # Auto-fetch SIDER if not cached
        if not self.sider_cache_path.exists():
            self._auto_fetch_sider()
        
        # Auto-fetch DDInter reference if not cached
        if not self.ddinter_cache_path.exists():
            self._auto_fetch_ddinter()
        
        # Load CTD data (chemical-gene, chemical-disease, chemical-pathway)
        if self.ctd_cache_path.exists():
            try:
                with open(self.ctd_cache_path, 'r') as f:
                    self.ctd_data = json.load(f)
                chem_gene = len(self.ctd_data.get('chemical_gene_interactions', {}))
                chem_disease = len(self.ctd_data.get('chemical_disease_associations', {}))
                chem_pathway = len(self.ctd_data.get('chemical_pathway_associations', {}))
                print(f"  [OK] CTD data: {chem_gene} gene, {chem_disease} disease, {chem_pathway} pathway associations")
            except Exception as e:
                print(f"  [WARN] Could not load CTD data: {e}")
        else:
            print(f"  [WARN] CTD data not found at {self.ctd_cache_path}")
        
        # Load SIDER data (side effects)
        if self.sider_cache_path.exists():
            try:
                with open(self.sider_cache_path, 'r') as f:
                    self.sider_data = json.load(f)
                drug_count = len(self.sider_data.get('drugs', {}))
                print(f"  [OK] SIDER data: {drug_count} drugs with side effects")
            except Exception as e:
                print(f"  [WARN] Could not load SIDER data: {e}")
        else:
            print(f"  [WARN] SIDER data not found at {self.sider_cache_path}")
        
        # Load DDInter severity reference
        if self.ddinter_cache_path.exists():
            try:
                with open(self.ddinter_cache_path, 'r') as f:
                    self.ddinter_data = json.load(f)
                print(f"  [OK] DDInter severity reference loaded")
            except Exception as e:
                print(f"  [WARN] Could not load DDInter data: {e}")
        
        # Load FAERS adverse event data (public domain - FDA)
        if self.faers_path.exists():
            try:
                with open(self.faers_path, 'r') as f:
                    self.faers_data = json.load(f)
                print(f"  [OK] FAERS data: {len(self.faers_data)} drug profiles")
            except Exception as e:
                print(f"  [WARN] Could not load FAERS data: {e}")
        else:
            print(f"  [WARN] FAERS data not found at {self.faers_path}")
        
        # Load high-risk drug classes reference
        if self.high_risk_path.exists():
            try:
                with open(self.high_risk_path, 'r') as f:
                    self.high_risk_classes = json.load(f)
                print(f"  [OK] High-risk drug classes reference loaded")
            except Exception as e:
                print(f"  [WARN] Could not load high-risk classes: {e}")
        else:
            print(f"  [WARN] High-risk classes not found at {self.high_risk_path}")
    
    def _auto_fetch_ctd(self):
        """Auto-fetch CTD data using the fetch script"""
        print("\n  [AUTO-FETCH] CTD data not found - downloading...")
        script_path = self.scripts_dir / "fetch_ctd_data.py"
        
        if not script_path.exists():
            print(f"  [WARN] CTD fetch script not found at {script_path}")
            return
        
        try:
            # Run the fetch script non-interactively
            result = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                timeout=600,  # 10 minute timeout
                input="n\n"  # Answer 'n' to any prompts (use existing)
            )
            if result.returncode == 0:
                print("  [OK] CTD data fetched successfully")
            else:
                print(f"  [WARN] CTD fetch failed: {result.stderr[:200]}")
        except subprocess.TimeoutExpired:
            print("  [WARN] CTD fetch timed out (10 minutes)")
        except Exception as e:
            print(f"  [WARN] CTD fetch error: {e}")
    
    def _auto_fetch_sider(self):
        """Auto-fetch SIDER data using the fetch script"""
        print("\n  [AUTO-FETCH] SIDER data not found - downloading...")
        script_path = self.scripts_dir / "fetch_sider_data.py"
        
        if not script_path.exists():
            print(f"  [WARN] SIDER fetch script not found at {script_path}")
            return
        
        try:
            result = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
                input="n\n"
            )
            if result.returncode == 0:
                print("  [OK] SIDER data fetched successfully")
            else:
                print(f"  [WARN] SIDER fetch failed: {result.stderr[:200]}")
        except subprocess.TimeoutExpired:
            print("  [WARN] SIDER fetch timed out (5 minutes)")
        except Exception as e:
            print(f"  [WARN] SIDER fetch error: {e}")
    
    def _auto_fetch_ddinter(self):
        """Auto-fetch DDInter reference using the fetch script"""
        print("\n  [AUTO-FETCH] DDInter reference not found - building...")
        script_path = self.scripts_dir / "fetch_ddinter_data.py"
        
        if not script_path.exists():
            print(f"  [WARN] DDInter fetch script not found at {script_path}")
            return
        
        try:
            result = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode == 0:
                print("  [OK] DDInter reference built successfully")
            else:
                print(f"  [WARN] DDInter build failed: {result.stderr[:200]}")
        except Exception as e:
            print(f"  [WARN] DDInter build error: {e}")
    
    def build_atc_lookup(self):
        """
        First pass: Build ATC lookup dictionary for all drugs.
        This is needed to classify DDI partners during second pass.
        """
        print(f"\nBuilding ATC lookup from: {self.xml_path}")
        
        if not os.path.exists(self.xml_path):
            raise FileNotFoundError(f"DrugBank XML not found: {self.xml_path}")
        
        ns = self.NAMESPACE
        drug_tag = f"{{{ns['db']}}}drug"
        
        # Use iterparse for memory efficiency
        context = ET.iterparse(self.xml_path, events=('start', 'end'))
        root = None
        drug_count = 0
        drug_depth = 0  # Track nesting depth of drug elements
        
        for event, elem in context:
            # Get root on first start event
            if event == 'start' and root is None:
                root = elem
                continue
            
            # Track drug element depth to ignore nested drugs (salts, products, etc.)
            if elem.tag == drug_tag:
                if event == 'start':
                    drug_depth += 1
                elif event == 'end':
                    drug_depth -= 1
            
            # Only process top-level drug elements (depth was 1, now 0 after decrement)
            if event == 'end' and elem.tag == drug_tag and drug_depth == 0:
                # Get drug ID
                drug_id = None
                for db_id in elem.findall('db:drugbank-id', ns):
                    if db_id.get('primary') == 'true':
                        drug_id = db_id.text
                        break
                if not drug_id:
                    ids = elem.findall('db:drugbank-id', ns)
                    if ids:
                        drug_id = ids[0].text
                
                if drug_id:
                    # Get drug name for lookup
                    name_elem = elem.find('db:name', ns)
                    if name_elem is not None and name_elem.text:
                        self.name_to_id[name_elem.text.lower()] = drug_id
                    
                    # Get ATC codes
                    atc_codes = []
                    for atc in elem.findall('.//db:atc-code', ns):
                        code = atc.get('code')
                        if code:
                            atc_codes.append(code)
                    
                    if atc_codes or drug_id not in self.atc_lookup:
                        if drug_id in self.atc_lookup and self.atc_lookup[drug_id]:
                            existing = set(self.atc_lookup[drug_id])
                            existing.update(atc_codes)
                            self.atc_lookup[drug_id] = list(existing)
                        else:
                            self.atc_lookup[drug_id] = atc_codes
                    
                    drug_count += 1
                    
                    if drug_count % 5000 == 0:
                        print(f"   Scanned {drug_count:,} drugs for ATC codes...")
                
                # Clear element to free memory
                elem.clear()
                if root is not None:
                    try:
                        root.remove(elem)
                    except ValueError:
                        pass
        
        self.stats['total_drugs'] = drug_count
        print(f"  [OK] ATC lookup built: {drug_count:,} drugs")
        
        # Count cardiovascular and antithrombotic
        for drug_id, atc_codes in self.atc_lookup.items():
            is_cardio, is_antithrombotic = self.classify_atc(atc_codes)
            if is_cardio:
                self.stats['cardiovascular_drugs'] += 1
            if is_antithrombotic:
                self.stats['antithrombotic_drugs'] += 1
        
        print(f"  [OK] Cardiovascular drugs (ATC C*): {self.stats['cardiovascular_drugs']:,}")
        print(f"  [OK] Antithrombotic drugs (ATC B01*): {self.stats['antithrombotic_drugs']:,}")
    
    def _parse_drug_element(self, elem, ns) -> Optional[Drug]:
        """Parse a single drug element from XML"""
        drugbank_id = None
        for db_id in elem.findall('db:drugbank-id', ns):
            if db_id.get('primary') == 'true':
                drugbank_id = db_id.text
                break
        if not drugbank_id:
            ids = elem.findall('db:drugbank-id', ns)
            if ids:
                drugbank_id = ids[0].text
        
        if not drugbank_id:
            return None
            
        name_elem = elem.find('db:name', ns)
        name = name_elem.text if name_elem is not None else ""
        
        desc_elem = elem.find('db:description', ns)
        description = desc_elem.text if desc_elem is not None and desc_elem.text else ""
        
        cas_elem = elem.find('db:cas-number', ns)
        cas_number = cas_elem.text if cas_elem is not None and cas_elem.text else ""
        
        # Categories
        categories = []
        for cat in elem.findall('.//db:category/db:category', ns):
            if cat.text:
                categories.append(cat.text)
        
        # ATC codes from lookup (already built)
        atc_codes = self.atc_lookup.get(drugbank_id, [])
        
        # Targets (UniProt IDs)
        targets = []
        for target in elem.findall('.//db:target/db:polypeptide', ns):
            uniprot = target.find('db:external-identifiers/db:external-identifier[db:resource="UniProtKB"]/db:identifier', ns)
            if uniprot is not None and uniprot.text:
                targets.append(uniprot.text)
        
        # Enzymes (UniProt IDs)
        enzymes = []
        for enzyme in elem.findall('.//db:enzyme/db:polypeptide', ns):
            uniprot = enzyme.find('db:external-identifiers/db:external-identifier[db:resource="UniProtKB"]/db:identifier', ns)
            if uniprot is not None and uniprot.text:
                enzymes.append(uniprot.text)
        
        # Indication
        ind_elem = elem.find('db:indication', ns)
        indication = ind_elem.text if ind_elem is not None and ind_elem.text else ""
        
        # Mechanism
        mech_elem = elem.find('db:mechanism-of-action', ns)
        mechanism = mech_elem.text if mech_elem is not None and mech_elem.text else ""
        
        # Half-life
        hl_elem = elem.find('db:half-life', ns)
        half_life = hl_elem.text if hl_elem is not None and hl_elem.text else ""
        
        # Synonyms
        synonyms = []
        for syn in elem.findall('.//db:synonym', ns):
            if syn.text:
                synonyms.append(syn.text)
        
        return Drug(
            drugbank_id=drugbank_id,
            name=name,
            description=description[:500] if description else "",
            cas_number=cas_number,
            categories=categories,
            atc_codes=atc_codes,
            targets=targets,
            enzymes=enzymes,
            indication=indication[:500] if indication else "",
            mechanism=mechanism[:500] if mechanism else "",
            half_life=half_life,
            synonyms=synonyms[:10]
        )
    
    def _parse_ddi_element(self, ddi_elem, source_drug: Drug, ns) -> Optional[DDI]:
        """Parse a drug-drug interaction element"""
        # Get target drug ID
        target_id_elem = ddi_elem.find('db:drugbank-id', ns)
        if target_id_elem is None or not target_id_elem.text:
            return None
        
        target_id = target_id_elem.text
        
        # Get target name
        target_name_elem = ddi_elem.find('db:name', ns)
        target_name = target_name_elem.text if target_name_elem is not None else ""
        
        # Get description
        desc_elem = ddi_elem.find('db:description', ns)
        description = desc_elem.text if desc_elem is not None and desc_elem.text else ""
        
        # Infer severity from description (basic heuristic)
        severity = self._infer_severity(description)
        
        return DDI(
            drug1_id=source_drug.drugbank_id,
            drug2_id=target_id,
            drug1_name=source_drug.name,
            drug2_name=target_name,
            description=description,
            severity=severity
        )
    
    def _infer_severity(self, description: str) -> str:
        """Infer interaction severity from description text (basic heuristic)"""
        if not description:
            return "unknown"
        
        desc_lower = description.lower()
        
        # Check for severity keywords
        if any(word in desc_lower for word in ['contraindicated', 'avoid', 'do not use', 'fatal', 'life-threatening']):
            return "contraindicated"
        elif any(word in desc_lower for word in ['serious', 'significant', 'major', 'severe', 'dangerous']):
            return "major"
        elif any(word in desc_lower for word in ['moderate', 'caution', 'monitor closely']):
            return "moderate"
        elif any(word in desc_lower for word in ['minor', 'slight', 'minimal']):
            return "minor"
        else:
            return "moderate"  # Default to moderate if uncertain
    
    def _parse_protein_element(self, target_elem, ns) -> Optional[Protein]:
        """Parse a protein target element"""
        polypeptide = target_elem.find('db:polypeptide', ns)
        if polypeptide is None:
            return None
        
        # Get UniProt ID from external identifiers
        uniprot_id = None
        for ext_id in polypeptide.findall('db:external-identifiers/db:external-identifier', ns):
            resource = ext_id.find('db:resource', ns)
            identifier = ext_id.find('db:identifier', ns)
            if resource is not None and resource.text == 'UniProtKB' and identifier is not None:
                uniprot_id = identifier.text
                break
        
        if not uniprot_id:
            return None
        
        name_elem = polypeptide.find('db:name', ns)
        name = name_elem.text if name_elem is not None else ""
        
        gene_elem = polypeptide.find('db:gene-name', ns)
        gene_name = gene_elem.text if gene_elem is not None else ""
        
        return Protein(
            uniprot_id=uniprot_id,
            name=name,
            gene_name=gene_name
        )
    
    def parse_filtered_drugs(self):
        """
        Second pass: Parse drugs and DDIs, filtering to cardio/antithrombotic.
        """
        print(f"\nParsing and filtering to cardiovascular & antithrombotic drugs...")
        
        ns = self.NAMESPACE
        drug_tag = f"{{{ns['db']}}}drug"
        
        context = ET.iterparse(self.xml_path, events=('start', 'end'))
        root = None
        
        drug_count = 0
        ddi_count = 0
        protein_count = 0
        filtered_drugs = 0
        filtered_ddis = 0
        drug_depth = 0  # Track nesting depth
        
        for event, elem in context:
            if event == 'start' and root is None:
                root = elem
                continue
            
            # Track drug element depth to ignore nested drugs
            if elem.tag == drug_tag:
                if event == 'start':
                    drug_depth += 1
                elif event == 'end':
                    drug_depth -= 1
            
            # Only process top-level drug elements
            if event == 'end' and elem.tag == drug_tag and drug_depth == 0:
                drug = self._parse_drug_element(elem, ns)
                
                if drug:
                    drug_count += 1
                    
                    # Check if this drug is cardio or antithrombotic
                    is_cardio_1, is_anti_1 = self.classify_atc(drug.atc_codes)
                    drug.is_cardiovascular = is_cardio_1
                    drug.is_antithrombotic = is_anti_1
                    
                    # Process DDIs
                    for ddi_elem in elem.findall('.//db:drug-interaction', ns):
                        ddi = self._parse_ddi_element(ddi_elem, drug, ns)
                        if ddi:
                            ddi_count += 1
                            
                            # Check if other drug is cardio or antithrombotic
                            other_atc = self.atc_lookup.get(ddi.drug2_id, [])
                            is_cardio_2, is_anti_2 = self.classify_atc(other_atc)
                            
                            # Include DDI if at least one drug is cardio OR antithrombotic
                            if is_cardio_1 or is_anti_1 or is_cardio_2 or is_anti_2:
                                self.ddis.append(ddi)
                                filtered_ddis += 1
                                
                                # Add source drug to our dataset
                                if drug.drugbank_id not in self.drugs:
                                    self.drugs[drug.drugbank_id] = drug
                                    filtered_drugs += 1
                    
                    # Extract proteins for filtered drugs
                    if drug.drugbank_id in self.drugs:
                        for target in elem.findall('.//db:target', ns):
                            protein = self._parse_protein_element(target, ns)
                            if protein and protein.uniprot_id not in self.proteins:
                                self.proteins[protein.uniprot_id] = protein
                                protein_count += 1
                        
                        # Add categories
                        for cat in drug.categories:
                            self.categories.add(cat)
                    
                    if drug_count % 2000 == 0:
                        print(f"   Processed {drug_count:,} drugs, kept {filtered_drugs:,} drugs, {filtered_ddis:,} DDIs...")
                
                # Clear element to free memory
                elem.clear()
                if root is not None:
                    try:
                        root.remove(elem)
                    except ValueError:
                        pass
        
        self.stats['total_ddis'] = ddi_count
        self.stats['filtered_ddis'] = filtered_ddis
        
        print(f"\n[DONE] Filtering complete:")
        print(f"   Total drugs scanned: {drug_count:,}")
        print(f"   Filtered drugs (cardio/antithrombotic): {len(self.drugs):,}")
        print(f"   Total DDIs: {ddi_count:,}")
        print(f"   Filtered DDIs: {filtered_ddis:,}")
        print(f"   Proteins: {len(self.proteins):,}")
        print(f"   Categories: {len(self.categories):,}")
    
    def enrich_with_external_data(self):
        """Enrich drugs with data from SIDER, FAERS, and CTD"""
        print("\nEnriching with external data sources...")
        
        sider_matched = 0
        faers_matched = 0
        ctd_disease_matched = 0
        ctd_pathway_matched = 0
        
        for drug_id, drug in self.drugs.items():
            drug_name_lower = drug.name.lower()
            
            # 1. SIDER side effects (primary source - more comprehensive)
            if self.sider_data and 'drugs' in self.sider_data:
                sider_drug = self.sider_data['drugs'].get(drug_name_lower)
                if sider_drug and 'side_effects' in sider_drug:
                    for se in sider_drug['side_effects'][:30]:  # Top 30
                        if drug_id not in self.side_effects:
                            self.side_effects[drug_id] = []
                        self.side_effects[drug_id].append(SideEffect(
                            name=se.get('side_effect', ''),
                            umls_cui=se.get('umls_cui', ''),
                            frequency=se.get('frequency', ''),
                            source='sider'
                        ))
                    sider_matched += 1
            
            # 2. FAERS adverse events (supplement SIDER data)
            if self.faers_data and drug_name_lower in self.faers_data:
                faers_profile = self.faers_data[drug_name_lower]
                if 'adverse_events' in faers_profile:
                    existing_names = set()
                    if drug_id in self.side_effects:
                        existing_names = {se.name.lower() for se in self.side_effects[drug_id]}
                    
                    for ae in faers_profile.get('adverse_events', [])[:20]:
                        ae_name = ae.get('term', '')
                        if ae_name.lower() not in existing_names:
                            if drug_id not in self.side_effects:
                                self.side_effects[drug_id] = []
                            self.side_effects[drug_id].append(SideEffect(
                                name=ae_name,
                                umls_cui=ae.get('cui', ''),
                                frequency='',
                                source='faers'
                            ))
                    faers_matched += 1
            
            # 3. CTD disease associations
            if self.ctd_data and 'chemical_disease_associations' in self.ctd_data:
                ctd_diseases = self.ctd_data['chemical_disease_associations'].get(drug_name_lower, [])
                for assoc in ctd_diseases[:10]:  # Top 10 diseases
                    disease_id = assoc.get('disease_id', '')
                    disease_name = assoc.get('disease', '')
                    if disease_id and disease_name:
                        if disease_id not in self.diseases:
                            self.diseases[disease_id] = Disease(
                                disease_id=disease_id,
                                name=disease_name,
                                direct_evidence=assoc.get('direct_evidence', ''),
                                inference_score=assoc.get('inference_score', '')
                            )
                        if drug_id not in self.drug_diseases:
                            self.drug_diseases[drug_id] = []
                        if disease_id not in self.drug_diseases[drug_id]:
                            self.drug_diseases[drug_id].append(disease_id)
                            ctd_disease_matched += 1
            
            # 4. CTD pathway associations
            if self.ctd_data and 'chemical_pathway_associations' in self.ctd_data:
                ctd_pathways = self.ctd_data['chemical_pathway_associations'].get(drug_name_lower, [])
                for assoc in ctd_pathways[:10]:  # Top 10 pathways
                    pathway_id = assoc.get('pathway_id', '')
                    pathway_name = assoc.get('pathway', '')
                    if pathway_id and pathway_name:
                        if pathway_id not in self.pathways:
                            self.pathways[pathway_id] = Pathway(
                                pathway_id=pathway_id,
                                name=pathway_name,
                                p_value=assoc.get('p_value', '')
                            )
                        if drug_id not in self.drug_pathways:
                            self.drug_pathways[drug_id] = []
                        if pathway_id not in self.drug_pathways[drug_id]:
                            self.drug_pathways[drug_id].append(pathway_id)
                            ctd_pathway_matched += 1
        
        print(f"  [OK] SIDER side effects: {sider_matched:,} drugs matched")
        print(f"  [OK] FAERS adverse events: {faers_matched:,} drugs matched")
        print(f"  [OK] CTD diseases: {len(self.diseases):,} diseases, {ctd_disease_matched:,} associations")
        print(f"  [OK] CTD pathways: {len(self.pathways):,} pathways, {ctd_pathway_matched:,} associations")
    
    def enrich_with_faers(self):
        """Legacy method - calls enrich_with_external_data for compatibility"""
        self.enrich_with_external_data()
    
    def export_for_app(self, output_dir: str):
        """Export knowledge graph as CSV files for the DDI app"""
        os.makedirs(output_dir, exist_ok=True)
        neo4j_dir = os.path.join(output_dir, 'neo4j_export')
        os.makedirs(neo4j_dir, exist_ok=True)
        
        print(f"\nExporting knowledge graph to {output_dir}/")
        
        # Export drugs
        drugs_file = os.path.join(neo4j_dir, 'drugs.csv')
        with open(drugs_file, 'w', encoding='utf-8') as f:
            f.write('drugbank_id,name,description,cas_number,indication,mechanism,half_life,atc_codes,is_cardiovascular,is_antithrombotic\n')
            for drug in self.drugs.values():
                desc = drug.description.replace('"', '""')[:200] if drug.description else ""
                ind = drug.indication.replace('"', '""')[:200] if drug.indication else ""
                mech = drug.mechanism.replace('"', '""')[:200] if drug.mechanism else ""
                atc = '|'.join(drug.atc_codes)
                f.write(f'"{drug.drugbank_id}","{drug.name}","{desc}","{drug.cas_number}","{ind}","{mech}","{drug.half_life}","{atc}",{drug.is_cardiovascular},{drug.is_antithrombotic}\n')
        print(f"  [OK] drugs.csv: {len(self.drugs):,} drugs")
        
        # Export DDIs
        ddi_file = os.path.join(neo4j_dir, 'ddi_edges.csv')
        with open(ddi_file, 'w', encoding='utf-8') as f:
            f.write('drug1_id,drug2_id,drug1_name,drug2_name,description,severity\n')
            for ddi in self.ddis:
                desc = ddi.description.replace('"', '""')[:200] if ddi.description else ""
                f.write(f'"{ddi.drug1_id}","{ddi.drug2_id}","{ddi.drug1_name}","{ddi.drug2_name}","{desc}","{ddi.severity}"\n')
        print(f"  [OK] ddi_edges.csv: {len(self.ddis):,} interactions")
        
        # Export proteins
        proteins_file = os.path.join(neo4j_dir, 'proteins.csv')
        with open(proteins_file, 'w', encoding='utf-8') as f:
            f.write('uniprot_id,name,gene_name\n')
            for protein in self.proteins.values():
                name = protein.name.replace('"', '""') if protein.name else ""
                f.write(f'"{protein.uniprot_id}","{name}","{protein.gene_name}"\n')
        print(f"  [OK] proteins.csv: {len(self.proteins):,} proteins")
        
        # Export drug-protein edges
        drug_protein_file = os.path.join(neo4j_dir, 'drug_protein_edges.csv')
        count = 0
        with open(drug_protein_file, 'w', encoding='utf-8') as f:
            f.write('drug_id,protein_id,protein_name,gene_name\n')
            for drug in self.drugs.values():
                for target in drug.targets:
                    if target in self.proteins:
                        protein = self.proteins[target]
                        f.write(f'"{drug.drugbank_id}","{target}","{protein.name}","{protein.gene_name}"\n')
                        count += 1
        print(f"  [OK] drug_protein_edges.csv: {count:,} edges")
        
        # Export categories
        categories_file = os.path.join(neo4j_dir, 'categories.csv')
        with open(categories_file, 'w', encoding='utf-8') as f:
            f.write('category_id,name\n')
            for i, cat in enumerate(sorted(self.categories)):
                cat_clean = cat.replace('"', '""') if cat else ""
                f.write(f'"CAT{i}","{cat_clean}"\n')
        print(f"  [OK] categories.csv: {len(self.categories):,} categories")
        
        # Create category lookup for edges
        cat_to_id = {cat: f"CAT{i}" for i, cat in enumerate(sorted(self.categories))}
        
        # Export drug-category edges
        drug_cat_file = os.path.join(neo4j_dir, 'drug_category_edges.csv')
        count = 0
        with open(drug_cat_file, 'w', encoding='utf-8') as f:
            f.write('drug_id,category_id\n')
            for drug in self.drugs.values():
                for cat in drug.categories:
                    if cat in cat_to_id:
                        f.write(f'"{drug.drugbank_id}","{cat_to_id[cat]}"\n')
                        count += 1
        print(f"  [OK] drug_category_edges.csv: {count:,} edges")
        
        # Export side effects (from SIDER + FAERS)
        se_file = os.path.join(neo4j_dir, 'side_effects.csv')
        se_edge_file = os.path.join(neo4j_dir, 'drug_side_effect_edges.csv')
        
        all_side_effects = {}
        with open(se_edge_file, 'w', encoding='utf-8') as f:
            f.write('drug_id,side_effect_name,umls_cui,frequency,source\n')
            for drug_id, effects in self.side_effects.items():
                for se in effects:
                    name_clean = se.name.replace('"', '""') if se.name else ""
                    f.write(f'"{drug_id}","{name_clean}","{se.umls_cui}","{se.frequency}","{se.source}"\n')
                    all_side_effects[se.name] = se.umls_cui
        
        with open(se_file, 'w', encoding='utf-8') as f:
            f.write('name,umls_cui\n')
            for name, cui in all_side_effects.items():
                name_clean = name.replace('"', '""') if name else ""
                f.write(f'"{name_clean}","{cui}"\n')
        
        print(f"  [OK] side_effects.csv: {len(all_side_effects):,} unique side effects")
        print(f"  [OK] drug_side_effect_edges.csv: {sum(len(v) for v in self.side_effects.values()):,} edges")
        
        # Export diseases (from CTD)
        disease_file = os.path.join(neo4j_dir, 'diseases.csv')
        with open(disease_file, 'w', encoding='utf-8') as f:
            f.write('disease_id,name,direct_evidence,inference_score\n')
            for disease in self.diseases.values():
                name_clean = disease.name.replace('"', '""') if disease.name else ""
                f.write(f'"{disease.disease_id}","{name_clean}","{disease.direct_evidence}","{disease.inference_score}"\n')
        print(f"  [OK] diseases.csv: {len(self.diseases):,} diseases (from CTD)")
        
        # Export drug-disease edges
        drug_disease_file = os.path.join(neo4j_dir, 'drug_disease_edges.csv')
        disease_edge_count = 0
        with open(drug_disease_file, 'w', encoding='utf-8') as f:
            f.write('drug_id,disease_id,disease_name\n')
            for drug_id, disease_ids in self.drug_diseases.items():
                for disease_id in disease_ids:
                    if disease_id in self.diseases:
                        disease_name = self.diseases[disease_id].name.replace('"', '""')
                        f.write(f'"{drug_id}","{disease_id}","{disease_name}"\n')
                        disease_edge_count += 1
        print(f"  [OK] drug_disease_edges.csv: {disease_edge_count:,} edges")
        
        # Export pathways (from CTD)
        pathway_file = os.path.join(neo4j_dir, 'pathways.csv')
        with open(pathway_file, 'w', encoding='utf-8') as f:
            f.write('pathway_id,name,p_value\n')
            for pathway in self.pathways.values():
                name_clean = pathway.name.replace('"', '""') if pathway.name else ""
                f.write(f'"{pathway.pathway_id}","{name_clean}","{pathway.p_value}"\n')
        print(f"  [OK] pathways.csv: {len(self.pathways):,} pathways (from CTD)")
        
        # Export drug-pathway edges
        drug_pathway_file = os.path.join(neo4j_dir, 'drug_pathway_edges.csv')
        pathway_edge_count = 0
        with open(drug_pathway_file, 'w', encoding='utf-8') as f:
            f.write('drug_id,pathway_id,pathway_name\n')
            for drug_id, pathway_ids in self.drug_pathways.items():
                for pathway_id in pathway_ids:
                    if pathway_id in self.pathways:
                        pathway_name = self.pathways[pathway_id].name.replace('"', '""')
                        f.write(f'"{drug_id}","{pathway_id}","{pathway_name}"\n')
                        pathway_edge_count += 1
        print(f"  [OK] drug_pathway_edges.csv: {pathway_edge_count:,} edges")
        
        # Create placeholder files for SNP data (not currently sourced)
        for placeholder in ['snp_effects.csv', 'snp_adverse_reactions.csv']:
            placeholder_path = os.path.join(neo4j_dir, placeholder)
            with open(placeholder_path, 'w') as f:
                if placeholder == 'snp_effects.csv':
                    f.write('drug_id,snp_id,effect\n')
                elif placeholder == 'snp_adverse_reactions.csv':
                    f.write('drug_id,snp_id,adverse_reaction\n')
        
        # Export statistics
        stats = {
            'total_drugs_scanned': self.stats['total_drugs'],
            'cardiovascular_drugs': self.stats['cardiovascular_drugs'],
            'antithrombotic_drugs': self.stats['antithrombotic_drugs'],
            'filtered_drugs': len(self.drugs),
            'total_ddis_scanned': self.stats['total_ddis'],
            'filtered_ddis': len(self.ddis),
            'proteins': len(self.proteins),
            'categories': len(self.categories),
            'side_effects': len(all_side_effects),
            'diseases': len(self.diseases),
            'pathways': len(self.pathways),
            'data_sources': {
                'drugbank': 'User-provided (academic license)',
                'ctd': 'Auto-fetched (free for academic use)',
                'sider': 'Auto-fetched (CC BY-NC-SA 4.0)',
                'faers': 'Auto-fetched (public domain - FDA)'
            },
            'filter_criteria': 'At least one drug is cardiovascular (ATC C*) OR antithrombotic (ATC B01*)'
        }
        with open(os.path.join(output_dir, 'statistics.json'), 'w') as f:
            json.dump(stats, f, indent=2)
        print(f"  [OK] statistics.json")
        
        return output_dir


def get_drugbank_path() -> str:
    """Get DrugBank XML path from args, env, or prompt"""
    print("=" * 70)
    print("  DDI Risk Analysis - Knowledge Graph Builder")
    print("=" * 70)
    print()
    print("This application builds a knowledge graph filtered to:")
    print("  • Cardiovascular drugs (ATC code starts with C)")
    print("  • Antithrombotic drugs (ATC code starts with B01)")
    print()
    print("DrugBank XML required (academic license - free for academic use):")
    print("  → https://go.drugbank.com/releases/latest")
    print()
    
    # Check command line arguments first (for direct invocation)
    for arg in sys.argv[1:]:
        if not arg.startswith('-') and os.path.exists(arg):
            print(f"Using DrugBank from argument: {arg}")
            return arg
    
    # Check environment variable
    env_path = os.environ.get('DRUGBANK_XML')
    if env_path and os.path.exists(env_path):
        print(f"Using DrugBank from DRUGBANK_XML env: {env_path}")
        return env_path
    
    # Check common locations
    common_paths = [
        "data/full database.xml",
        "data/drugbank.xml",
        "drugbank.xml",
        "../drugbank/full database.xml",
        os.path.expanduser("~/Downloads/full database.xml"),
    ]
    
    for path in common_paths:
        if os.path.exists(path):
            print(f"Found DrugBank at: {path}")
            use_it = input("Use this file? [Y/n]: ").strip().lower()
            if use_it != 'n':
                return path
    
    # Prompt user
    print("\nPlease enter the path to your DrugBank XML file:")
    print("(Download from https://go.drugbank.com/releases/latest)")
    
    while True:
        path = input("\nDrugBank XML path: ").strip()
        
        # Handle quoted paths
        if path.startswith('"') and path.endswith('"'):
            path = path[1:-1]
        if path.startswith("'") and path.endswith("'"):
            path = path[1:-1]
        
        if os.path.exists(path):
            return path
        else:
            print(f"  [X] File not found: {path}")
            print("  Please check the path and try again.")


def build_knowledge_graph(drugbank_path: str, output_dir: str = "knowledge_graph_fact_based") -> str:
    """Build the filtered knowledge graph from DrugBank XML"""
    print()
    builder = CardioKnowledgeGraphBuilder(drugbank_path)
    builder.load_reference_data()
    builder.build_atc_lookup()
    builder.parse_filtered_drugs()
    builder.enrich_with_faers()
    builder.export_for_app(output_dir)
    
    print()
    print("=" * 70)
    print("  Knowledge Graph Built Successfully!")
    print("=" * 70)
    print()
    print(f"  Filter: Cardiovascular (ATC C*) OR Antithrombotic (ATC B01*)")
    print(f"  Drugs: {len(builder.drugs):,}")
    print(f"  DDIs: {len(builder.ddis):,}")
    print(f"  Output: {output_dir}/")
    print()
    
    return output_dir


if __name__ == "__main__":
    # When run directly, build the knowledge graph
    drugbank_path = get_drugbank_path()
    build_knowledge_graph(drugbank_path)
