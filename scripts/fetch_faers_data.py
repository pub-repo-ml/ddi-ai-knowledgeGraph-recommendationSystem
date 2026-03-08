#!/usr/bin/env python3
"""
Fetch FAERS (FDA Adverse Event Reporting System) data from openFDA API.

This script fetches adverse event reports for drugs in the knowledge graph
from the publicly available openFDA API.

Usage:
    python scripts/fetch_faers_data.py

Output:
    external_data/faers_comprehensive_reports.json
"""

import json
import os
import sys
import time
import requests
from pathlib import Path
from typing import Dict, List, Optional
from collections import defaultdict

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

OPENFDA_BASE = "https://api.fda.gov/drug/event.json"
OUTPUT_FILE = Path(__file__).parent.parent / "external_data" / "faers_comprehensive_reports.json"
DRUGS_FILE = Path(__file__).parent.parent / "knowledge_graph_fact_based" / "neo4j_export" / "drugs.csv"

# Rate limiting: openFDA allows 240 requests per minute without API key
REQUESTS_PER_MINUTE = 200
DELAY_BETWEEN_REQUESTS = 60.0 / REQUESTS_PER_MINUTE


def get_drug_names_from_kg() -> List[str]:
    """Get all drug names from the knowledge graph"""
    if not DRUGS_FILE.exists():
        print(f"[ERROR] drugs.csv not found at {DRUGS_FILE}")
        print("Run the app first to build the knowledge graph")
        sys.exit(1)
    
    drug_names = []
    with open(DRUGS_FILE, 'r', encoding='utf-8') as f:
        next(f)  # Skip header
        for line in f:
            parts = line.split(',')
            if len(parts) >= 2:
                name = parts[1].strip('"').strip()
                if name and len(name) > 2:
                    drug_names.append(name)
    
    return drug_names


def fetch_faers_for_drug(drug_name: str, limit: int = 100) -> Optional[Dict]:
    """
    Fetch FAERS adverse event data for a single drug from openFDA.
    
    Returns dict with adverse events and report counts, or None if no data.
    """
    # Clean drug name for API query
    clean_name = drug_name.replace('"', '').replace("'", "").strip()
    if not clean_name or len(clean_name) < 2:
        return None
    
    # Query openFDA for adverse events
    params = {
        "search": f'patient.drug.medicinalproduct:"{clean_name}"',
        "count": "patient.reaction.reactionmeddrapt.exact",
        "limit": limit
    }
    
    try:
        response = requests.get(OPENFDA_BASE, params=params, timeout=30)
        
        if response.status_code == 404:
            # No data found for this drug
            return None
        
        if response.status_code == 429:
            # Rate limited - wait and retry
            print(f"  Rate limited, waiting 60s...")
            time.sleep(60)
            return fetch_faers_for_drug(drug_name, limit)
        
        response.raise_for_status()
        data = response.json()
        
        if 'results' not in data:
            return None
        
        # Extract adverse events with counts
        adverse_events = []
        for result in data['results']:
            adverse_events.append({
                "term": result.get('term', ''),
                "count": result.get('count', 0)
            })
        
        if not adverse_events:
            return None
        
        # Get total report count
        total_reports = sum(ae['count'] for ae in adverse_events)
        
        return {
            "drug_name": drug_name,
            "total_reports": total_reports,
            "adverse_events": adverse_events,
            "source": "FDA FAERS via openFDA API",
            "license": "Public Domain"
        }
        
    except requests.exceptions.RequestException as e:
        # Network error - skip this drug
        return None
    except json.JSONDecodeError:
        return None


def fetch_serious_outcomes(drug_name: str) -> Optional[Dict]:
    """Fetch serious outcome statistics for a drug"""
    clean_name = drug_name.replace('"', '').replace("'", "").strip()
    
    params = {
        "search": f'patient.drug.medicinalproduct:"{clean_name}"',
        "count": "serious"
    }
    
    try:
        response = requests.get(OPENFDA_BASE, params=params, timeout=30)
        if response.status_code != 200:
            return None
        
        data = response.json()
        if 'results' not in data:
            return None
        
        outcomes = {}
        for result in data['results']:
            outcomes[str(result.get('term', ''))] = result.get('count', 0)
        
        return outcomes
    except:
        return None


def main():
    """Main function to fetch FAERS data for all KG drugs"""
    print("=" * 70)
    print("  FAERS Data Fetcher - openFDA API")
    print("=" * 70)
    print()
    print("This script fetches adverse event data from FDA's public FAERS database")
    print("via the openFDA API (https://open.fda.gov/)")
    print()
    
    # Get drug names
    print("Loading drug names from knowledge graph...")
    drug_names = get_drug_names_from_kg()
    print(f"  Found {len(drug_names)} drugs")
    print()
    
    # Load existing data if any
    existing_data = {}
    if OUTPUT_FILE.exists():
        try:
            with open(OUTPUT_FILE, 'r') as f:
                existing_data = json.load(f)
            print(f"  Loaded {len(existing_data)} existing drug profiles")
        except:
            pass
    
    # Fetch FAERS data for each drug
    print()
    print("Fetching FAERS data from openFDA API...")
    print(f"  Rate: ~{REQUESTS_PER_MINUTE} requests/minute")
    print()
    
    faers_data = dict(existing_data)  # Start with existing
    processed = 0
    found = len(existing_data)
    errors = 0
    
    for i, drug_name in enumerate(drug_names):
        drug_key = drug_name.lower()
        
        # Skip if already have data
        if drug_key in faers_data:
            continue
        
        # Fetch from openFDA
        result = fetch_faers_for_drug(drug_name)
        
        if result:
            faers_data[drug_key] = result
            found += 1
            print(f"  [{i+1}/{len(drug_names)}] {drug_name}: {len(result['adverse_events'])} adverse events")
        
        processed += 1
        
        # Progress update every 100 drugs
        if processed % 100 == 0:
            print(f"  Progress: {processed} processed, {found} with data")
            # Save intermediate results
            with open(OUTPUT_FILE, 'w') as f:
                json.dump(faers_data, f, indent=2)
        
        # Rate limiting
        time.sleep(DELAY_BETWEEN_REQUESTS)
    
    # Save final results
    print()
    print("Saving results...")
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(faers_data, f, indent=2)
    
    print()
    print("=" * 70)
    print("  FAERS Data Fetch Complete")
    print("=" * 70)
    print(f"  Drugs processed: {processed}")
    print(f"  Drugs with FAERS data: {found}")
    print(f"  Output: {OUTPUT_FILE}")
    print()


if __name__ == "__main__":
    main()
