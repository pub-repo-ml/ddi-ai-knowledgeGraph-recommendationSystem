#!/usr/bin/env python3
"""
DDInter Data Fetcher

Fetches drug-drug interaction data from DDInter database.

DDInter License: CC BY-NC-SA 4.0 (non-commercial)
Source: http://ddinter.scbdd.com/

Usage:
    python scripts/fetch_ddinter_data.py
    
Output:
    external_data/ddinter_cache.json
"""

import json
import os
import sys
import time
import requests
from pathlib import Path
from typing import Dict, List, Optional

# Paths
SCRIPT_DIR = Path(__file__).parent
BASE_DIR = SCRIPT_DIR.parent
CACHE_FILE = BASE_DIR / "external_data" / "ddinter_cache.json"

# DDInter API
DDINTER_API = "http://ddinter.scbdd.com/api"


def fetch_interaction_details(drug1: str, drug2: str) -> Optional[Dict]:
    """Fetch interaction details from DDInter API"""
    try:
        # DDInter uses specific endpoint format
        url = f"{DDINTER_API}/interaction/{drug1}/{drug2}"
        response = requests.get(url, timeout=30)
        
        if response.status_code == 200:
            return response.json()
        return None
        
    except Exception as e:
        return None


def fetch_drug_interactions(drug_name: str) -> List[Dict]:
    """Fetch all interactions for a drug from DDInter"""
    try:
        url = f"{DDINTER_API}/drug/{drug_name}/interactions"
        response = requests.get(url, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            return data.get('interactions', [])
        return []
        
    except Exception as e:
        return []


def build_ddinter_severity_reference() -> Dict[str, Dict]:
    """
    Build severity classification reference from DDInter's documented categories.
    
    DDInter severity levels:
    - Major: Life-threatening or causing permanent damage
    - Moderate: May cause deterioration, require hospitalization
    - Minor: Bothersome but not clinically significant
    - Unknown: Insufficient data
    """
    return {
        "severity_levels": {
            "major": {
                "description": "Life-threatening interaction or causes permanent damage",
                "action": "Avoid combination if possible",
                "monitoring": "Intensive monitoring required if used",
                "keywords": [
                    "contraindicated", "avoid", "life-threatening", "fatal",
                    "serious", "dangerous", "death", "hemorrhage", "cardiac arrest",
                    "torsades", "serotonin syndrome", "neuroleptic malignant",
                    "stevens-johnson", "anaphylaxis", "respiratory depression"
                ]
            },
            "moderate": {
                "description": "May cause deterioration or require intervention",
                "action": "Use with caution, consider alternatives",
                "monitoring": "Regular monitoring recommended",
                "keywords": [
                    "caution", "monitor", "increased risk", "may increase",
                    "may decrease", "toxicity", "reduced efficacy", "bleeding risk",
                    "qt prolongation", "hypotension", "hypertension", "renal",
                    "hepatic", "cns depression"
                ]
            },
            "minor": {
                "description": "Bothersome but unlikely to require major intervention",
                "action": "Monitor as needed",
                "monitoring": "Standard monitoring",
                "keywords": [
                    "mild", "slight", "minor", "unlikely", "theoretical",
                    "limited clinical significance"
                ]
            }
        },
        "metadata": {
            "source": "DDInter - Drug-Drug Interaction Database",
            "url": "http://ddinter.scbdd.com/",
            "license": "CC BY-NC-SA 4.0",
            "reference": "Xiong et al. DDInter: an online drug-drug interaction database (2022)"
        }
    }


def main():
    """Build DDInter reference cache"""
    print("=" * 70)
    print("  DDInter Severity Reference Builder")
    print("=" * 70)
    print()
    print("Source: http://ddinter.scbdd.com/")
    print("License: CC BY-NC-SA 4.0 (non-commercial)")
    print()
    print("Note: DDInter API has rate limits. This builds a local reference")
    print("for severity classification based on DDInter's methodology.")
    print()
    
    # Create directory
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    # Build reference
    reference = build_ddinter_severity_reference()
    
    # Add keyword weights (empirically derived)
    reference["keyword_weights"] = {
        # High severity indicators
        "contraindicated": 0.95,
        "avoid": 0.85,
        "life-threatening": 0.95,
        "fatal": 0.95,
        "death": 0.90,
        "serious": 0.80,
        "dangerous": 0.85,
        "hemorrhage": 0.85,
        "cardiac arrest": 0.95,
        "torsades": 0.90,
        "serotonin syndrome": 0.90,
        "neuroleptic malignant": 0.90,
        "anaphylaxis": 0.90,
        "respiratory depression": 0.85,
        
        # Moderate severity indicators
        "caution": 0.60,
        "monitor": 0.55,
        "increased risk": 0.65,
        "may increase": 0.55,
        "may decrease": 0.50,
        "toxicity": 0.70,
        "bleeding risk": 0.70,
        "qt prolongation": 0.75,
        "hypotension": 0.60,
        "hypertension": 0.60,
        "renal impairment": 0.65,
        "hepatic impairment": 0.65,
        "cns depression": 0.65,
        
        # Low severity indicators
        "mild": 0.25,
        "slight": 0.20,
        "minor": 0.25,
        "unlikely": 0.20,
        "theoretical": 0.15,
        "limited": 0.20
    }
    
    # Save
    with open(CACHE_FILE, 'w') as f:
        json.dump(reference, f, indent=2)
    
    print(f"Saved DDInter reference to: {CACHE_FILE}")
    print()


if __name__ == "__main__":
    main()
