#!/usr/bin/env python3
"""
Build comprehensive high-risk drug classes reference from public sources.

This creates a reference file containing drugs with known high-risk profiles:
- QT-prolonging drugs (risk of cardiac arrhythmia)
- Narrow therapeutic index drugs (small margin between therapeutic and toxic)
- Drugs with serious drug-drug interactions
- CYP450 enzyme inhibitors and inducers
- P-glycoprotein substrates/inhibitors
- Drugs requiring monitoring
- Bleeding risk drugs
- Nephrotoxic drugs
- Hepatotoxic drugs

Sources: 
- Arizona CERT QT Drug Lists (CredibleMeds)
- ISMP High-Alert Medications
- Clinical pharmacology literature

Usage:
    python scripts/build_high_risk_reference.py

Output:
    external_data/high_risk_drug_classes_reference.json
"""

import json
import os
import sys
from pathlib import Path

OUTPUT_FILE = Path(__file__).parent.parent / "external_data" / "high_risk_drug_classes_reference.json"


def build_high_risk_reference():
    """Build comprehensive high-risk drug reference from public clinical data"""
    
    reference = {
        "metadata": {
            "description": "High-risk drug classes reference for DDI analysis",
            "sources": [
                "Arizona CERT CredibleMeds QT Drug Lists",
                "ISMP High-Alert Medications",
                "Clinical pharmacology literature",
                "FDA Drug Safety Communications"
            ],
            "license": "Public Domain - compiled from public clinical sources",
            "last_updated": "2024-01"
        },
        
        # QT-Prolonging Drugs - Risk of Torsades de Pointes
        "qt_prolonging_drugs": {
            "description": "Drugs that prolong the QT interval, risk of cardiac arrhythmia",
            "risk_level": "high",
            "known_risk": [
                "amiodarone", "arsenic trioxide", "astemizole", "bepridil", 
                "chloroquine", "chlorpromazine", "cilostazol", "cisapride",
                "citalopram", "clarithromycin", "cocaine", "disopyramide",
                "dofetilide", "domperidone", "donepezil", "dronedarone",
                "droperidol", "erythromycin", "escitalopram", "flecainide",
                "fluconazole", "fluorouracil", "halofantrine", "haloperidol",
                "hydroxychloroquine", "ibutilide", "ivosidenib", "levofloxacin",
                "levomepromazine", "levomethadyl", "lofexidine", "methadone",
                "moxifloxacin", "ondansetron", "oxaliplatin", "papaverine",
                "pentamidine", "pimozide", "probucol", "procainamide",
                "propofol", "quinidine", "sevoflurane", "sotalol", "sparfloxacin",
                "sulpiride", "terfenadine", "thioridazine", "vandetanib",
                "ziprasidone"
            ],
            "possible_risk": [
                "alfuzosin", "anagrelide", "apomorphine", "aripiprazole",
                "asenapine", "atomoxetine", "azithromycin", "bedaquiline",
                "bosutinib", "capecitabine", "ceritinib", "ciprofloxacin",
                "clomipramine", "clozapine", "crizotinib", "dabrafenib",
                "dasatinib", "degarelix", "delamanid", "eribulin",
                "famotidine", "felbamate", "fingolimod", "flupentixol",
                "galantamine", "ganetespib", "gemifloxacin", "granisetron",
                "iloperidone", "imipramine", "isradipine", "itraconazole",
                "ivabradine", "ketoconazole", "lapatinib", "lenvatinib",
                "lithium", "maprotiline", "metoclopramide", "mifepristone",
                "mirtazapine", "nelfinavir", "nicardipine", "nilotinib",
                "norfloxacin", "nortriptyline", "octreotide", "ofloxacin",
                "olanzapine", "omeprazole", "osimertinib", "paliperidone",
                "panobinostat", "pasireotide", "pazopanib", "perflutren",
                "perphenazine", "pilsicainide", "posaconazole", "primaquine",
                "promethazine", "propafenone", "quetiapine", "ranolazine",
                "rilpivirine", "risperidone", "ritonavir", "romidepsin",
                "roxithromycin", "saquinavir", "sertindole", "sertraline",
                "solifenacin", "sorafenib", "sunitinib", "tacrolimus",
                "tamoxifen", "telaprevir", "telavancin", "telithromycin",
                "tizanidine", "toremifene", "trazodone", "trimipramine",
                "tropisetron", "vardenafil", "vemurafenib", "venlafaxine",
                "voriconazole", "vorinostat"
            ],
            "conditional_risk": [
                "amantadine", "amisulpride", "dexmedetomidine", "diphenhydramine",
                "dolasetron", "doxepin", "efavirenz", "eliglustat",
                "encorafenib", "epirubicin", "etoposide", "famotidine",
                "glasdegib", "hydrocodone", "hydroxyzine", "loperamide",
                "mefloquine", "metronidazole", "midostaurin", "mirabegron",
                "oxycodone", "palonosetron", "pefloxacin", "ribociclib",
                "roxithromycin", "sulfamethoxazole", "tramadol", "trimethoprim",
                "vemurafenib", "vorinostat"
            ]
        },
        
        # Narrow Therapeutic Index Drugs
        "narrow_therapeutic_index": {
            "description": "Drugs with small margin between therapeutic and toxic doses",
            "risk_level": "high",
            "drugs": [
                "aminophylline", "carbamazepine", "ciclosporin", "cyclosporine",
                "digoxin", "levothyroxine", "lithium", "methotrexate",
                "phenobarbital", "phenytoin", "primidone", "sirolimus",
                "tacrolimus", "theophylline", "valproic acid", "vancomycin",
                "warfarin", "aminoglycosides", "gentamicin", "tobramycin",
                "amikacin", "everolimus", "procainamide", "quinidine"
            ],
            "monitoring_required": True,
            "notes": "Require therapeutic drug monitoring. Small changes in dose or drug interactions can lead to toxicity or loss of efficacy."
        },
        
        # CYP450 Strong Inhibitors
        "cyp450_inhibitors": {
            "description": "Strong CYP450 enzyme inhibitors - increase levels of substrates",
            "cyp3a4_inhibitors": [
                "ketoconazole", "itraconazole", "clarithromycin", "ritonavir",
                "nelfinavir", "indinavir", "saquinavir", "lopinavir",
                "cobicistat", "voriconazole", "posaconazole", "telithromycin",
                "nefazodone", "grapefruit juice", "erythromycin", "diltiazem",
                "verapamil", "cimetidine", "fluconazole"
            ],
            "cyp2d6_inhibitors": [
                "quinidine", "fluoxetine", "paroxetine", "bupropion",
                "cinacalcet", "duloxetine", "terbinafine", "ritonavir",
                "sertraline", "amiodarone", "cimetidine", "diphenhydramine"
            ],
            "cyp2c9_inhibitors": [
                "fluconazole", "amiodarone", "fluoxetine", "fluvastatin",
                "miconazole", "sulfaphenazole", "voriconazole", "metronidazole"
            ],
            "cyp2c19_inhibitors": [
                "omeprazole", "esomeprazole", "lansoprazole", "fluvoxamine",
                "fluoxetine", "fluconazole", "voriconazole", "cimetidine",
                "felbamate", "ticlopidine"
            ],
            "cyp1a2_inhibitors": [
                "fluvoxamine", "ciprofloxacin", "enoxacin", "cimetidine",
                "amiodarone", "fluoroquinolones", "mexiletine", "oral contraceptives"
            ]
        },
        
        # CYP450 Strong Inducers
        "cyp450_inducers": {
            "description": "Strong CYP450 enzyme inducers - decrease levels of substrates",
            "cyp3a4_inducers": [
                "rifampin", "rifampicin", "rifabutin", "phenytoin", "phenobarbital",
                "carbamazepine", "st. john's wort", "efavirenz", "nevirapine",
                "modafinil", "oxcarbazepine", "pioglitazone", "primidone"
            ],
            "cyp2c9_inducers": [
                "rifampin", "carbamazepine", "phenobarbital", "phenytoin",
                "st. john's wort", "aprepitant"
            ],
            "cyp1a2_inducers": [
                "rifampin", "carbamazepine", "phenobarbital", "phenytoin",
                "smoking", "charbroiled food", "cruciferous vegetables",
                "omeprazole"
            ]
        },
        
        # P-glycoprotein interactions
        "pgp_interactions": {
            "description": "P-glycoprotein substrates and inhibitors",
            "substrates": [
                "digoxin", "dabigatran", "fexofenadine", "colchicine",
                "cyclosporine", "tacrolimus", "sirolimus", "imatinib",
                "lapatinib", "paclitaxel", "vincristine", "etoposide",
                "doxorubicin", "loperamide", "ondansetron"
            ],
            "inhibitors": [
                "amiodarone", "azithromycin", "carvedilol", "clarithromycin",
                "cyclosporine", "diltiazem", "dronedarone", "erythromycin",
                "felodipine", "itraconazole", "ketoconazole", "lopinavir",
                "nelfinavir", "nicardipine", "propafenone", "quinidine",
                "ranolazine", "ritonavir", "saquinavir", "tacrolimus",
                "tamoxifen", "verapamil"
            ],
            "inducers": [
                "rifampin", "carbamazepine", "phenytoin", "st. john's wort",
                "tipranavir"
            ]
        },
        
        # Bleeding Risk Drugs
        "bleeding_risk": {
            "description": "Drugs that increase bleeding risk",
            "risk_level": "high",
            "anticoagulants": [
                "warfarin", "enoxaparin", "heparin", "fondaparinux",
                "dalteparin", "tinzaparin", "rivaroxaban", "apixaban",
                "dabigatran", "edoxaban", "argatroban", "bivalirudin"
            ],
            "antiplatelets": [
                "aspirin", "clopidogrel", "prasugrel", "ticagrelor",
                "ticlopidine", "dipyridamole", "cilostazol", "vorapaxar"
            ],
            "nsaids": [
                "ibuprofen", "naproxen", "diclofenac", "indomethacin",
                "ketorolac", "meloxicam", "piroxicam", "celecoxib",
                "sulindac", "ketoprofen", "flurbiprofen", "mefenamic acid"
            ],
            "ssris_snris": [
                "fluoxetine", "sertraline", "paroxetine", "citalopram",
                "escitalopram", "fluvoxamine", "venlafaxine", "desvenlafaxine",
                "duloxetine"
            ],
            "others": [
                "fish oil", "vitamin e", "ginkgo biloba", "garlic",
                "ginger", "glucosamine", "dextran"
            ],
            "notes": "Concurrent use increases bleeding risk. Monitor for signs of bleeding."
        },
        
        # Nephrotoxic Drugs
        "nephrotoxic_drugs": {
            "description": "Drugs that can cause kidney damage",
            "risk_level": "high",
            "drugs": [
                "aminoglycosides", "gentamicin", "tobramycin", "amikacin",
                "amphotericin b", "cisplatin", "carboplatin", "cyclosporine",
                "tacrolimus", "nsaids", "ibuprofen", "naproxen", "indomethacin",
                "contrast media", "lithium", "methotrexate", "tenofovir",
                "adefovir", "cidofovir", "foscarnet", "pentamidine",
                "vancomycin", "colistin", "acyclovir", "valacyclovir",
                "indinavir", "sulfadiazine"
            ],
            "ace_inhibitors": [
                "lisinopril", "enalapril", "ramipril", "captopril",
                "benazepril", "fosinopril", "quinapril", "perindopril"
            ],
            "arbs": [
                "losartan", "valsartan", "irbesartan", "candesartan",
                "telmisartan", "olmesartan", "azilsartan"
            ],
            "notes": "Monitor renal function. Dose adjustment may be needed."
        },
        
        # Hepatotoxic Drugs
        "hepatotoxic_drugs": {
            "description": "Drugs that can cause liver damage",
            "risk_level": "high",
            "drugs": [
                "acetaminophen", "paracetamol", "isoniazid", "rifampin",
                "pyrazinamide", "methotrexate", "azathioprine", "6-mercaptopurine",
                "valproic acid", "carbamazepine", "phenytoin", "amiodarone",
                "ketoconazole", "itraconazole", "fluconazole", "erythromycin",
                "nitrofurantoin", "sulfonamides", "tetracyclines", "minocycline",
                "amoxicillin-clavulanate", "statins", "atorvastatin", "simvastatin",
                "niacin", "fenofibrate", "methyldopa", "hydralazine",
                "propylthiouracil", "tamoxifen", "flutamide", "bicalutamide"
            ],
            "black_box_warning": [
                "acetaminophen", "isoniazid", "valproic acid", "ketoconazole",
                "trovafloxacin", "pemoline", "troglitazone", "bromfenac"
            ],
            "notes": "Monitor liver function tests. Avoid in severe hepatic impairment."
        },
        
        # Drugs causing Serotonin Syndrome
        "serotonin_syndrome_risk": {
            "description": "Drugs that increase serotonin - risk of serotonin syndrome when combined",
            "risk_level": "high",
            "ssris": [
                "fluoxetine", "sertraline", "paroxetine", "citalopram",
                "escitalopram", "fluvoxamine"
            ],
            "snris": [
                "venlafaxine", "desvenlafaxine", "duloxetine", "milnacipran",
                "levomilnacipran"
            ],
            "maois": [
                "phenelzine", "tranylcypromine", "isocarboxazid", "selegiline",
                "rasagiline", "safinamide", "linezolid", "methylene blue"
            ],
            "triptans": [
                "sumatriptan", "rizatriptan", "zolmitriptan", "naratriptan",
                "almotriptan", "eletriptan", "frovatriptan"
            ],
            "opioids": [
                "tramadol", "fentanyl", "meperidine", "methadone", "tapentadol"
            ],
            "others": [
                "lithium", "tryptophan", "st. john's wort", "dextromethorphan",
                "buspirone", "amphetamines", "mdma", "cocaine"
            ],
            "notes": "Avoid combining serotonergic drugs. If necessary, start low and monitor closely."
        },
        
        # Drugs with CNS Depression
        "cns_depressants": {
            "description": "Drugs causing CNS depression - additive effects when combined",
            "risk_level": "moderate",
            "benzodiazepines": [
                "diazepam", "lorazepam", "alprazolam", "clonazepam",
                "midazolam", "temazepam", "triazolam", "oxazepam",
                "chlordiazepoxide", "flurazepam"
            ],
            "opioids": [
                "morphine", "oxycodone", "hydrocodone", "fentanyl",
                "methadone", "hydromorphone", "codeine", "tramadol",
                "buprenorphine", "meperidine", "tapentadol"
            ],
            "z_drugs": [
                "zolpidem", "zaleplon", "eszopiclone", "zopiclone"
            ],
            "muscle_relaxants": [
                "carisoprodol", "cyclobenzaprine", "methocarbamol",
                "tizanidine", "baclofen", "orphenadrine"
            ],
            "antihistamines": [
                "diphenhydramine", "hydroxyzine", "promethazine",
                "chlorpheniramine", "doxylamine"
            ],
            "antipsychotics": [
                "quetiapine", "olanzapine", "clozapine", "chlorpromazine",
                "thioridazine", "haloperidol"
            ],
            "others": [
                "gabapentin", "pregabalin", "alcohol"
            ],
            "notes": "Additive CNS depression. Increased risk of respiratory depression with opioids + benzodiazepines."
        },
        
        # Drugs with Anticholinergic Effects
        "anticholinergic_burden": {
            "description": "Drugs with anticholinergic effects - additive when combined",
            "risk_level": "moderate",
            "high_burden": [
                "amitriptyline", "clomipramine", "doxepin", "imipramine",
                "chlorpromazine", "clozapine", "olanzapine", "quetiapine",
                "hydroxyzine", "diphenhydramine", "promethazine",
                "benztropine", "trihexyphenidyl", "oxybutynin", "tolterodine",
                "solifenacin", "fesoterodine", "darifenacin", "atropine",
                "scopolamine", "hyoscyamine", "dicyclomine", "orphenadrine"
            ],
            "moderate_burden": [
                "nortriptyline", "desipramine", "paroxetine", "cetirizine",
                "loratadine", "ranitidine", "prochlorperazine",
                "loperamide", "cyclobenzaprine", "carbamazepine",
                "disopyramide"
            ],
            "effects": [
                "confusion", "delirium", "dry mouth", "blurred vision",
                "urinary retention", "constipation", "tachycardia",
                "cognitive impairment"
            ],
            "notes": "Cumulative anticholinergic burden increases risk of adverse effects, especially in elderly."
        },
        
        # Drugs requiring renal dose adjustment
        "renal_dose_adjustment": {
            "description": "Drugs requiring dose adjustment in renal impairment",
            "drugs": [
                "metformin", "gabapentin", "pregabalin", "aminoglycosides",
                "vancomycin", "lithium", "digoxin", "dabigatran",
                "rivaroxaban", "apixaban", "edoxaban", "enoxaparin",
                "fondaparinux", "allopurinol", "colchicine", "methotrexate",
                "levetiracetam", "acyclovir", "valacyclovir", "ganciclovir",
                "tenofovir", "emtricitabine", "lamivudine", "amantadine",
                "memantine", "ranitidine", "famotidine", "cimetidine",
                "spironolactone", "amiloride", "triamterene", "hydrochlorothiazide"
            ],
            "contraindicated_in_severe_ri": [
                "metformin", "lithium", "nsaids", "meperidine", "nitrofurantoin"
            ]
        }
    }
    
    return reference


def main():
    """Build and save the high-risk drug reference"""
    print("=" * 70)
    print("  High-Risk Drug Classes Reference Builder")
    print("=" * 70)
    print()
    print("Building comprehensive high-risk drug classes reference...")
    print()
    
    reference = build_high_risk_reference()
    
    # Create output directory if needed
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    # Save reference
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(reference, f, indent=2)
    
    # Print summary
    print("Reference categories:")
    for key, value in reference.items():
        if key == "metadata":
            continue
        if isinstance(value, dict):
            drug_count = 0
            for k, v in value.items():
                if isinstance(v, list):
                    drug_count += len(v)
            print(f"  - {key}: ~{drug_count} entries")
    
    print()
    print(f"Output: {OUTPUT_FILE}")
    print()
    print("Sources:")
    for source in reference['metadata']['sources']:
        print(f"  - {source}")
    print()


if __name__ == "__main__":
    main()
