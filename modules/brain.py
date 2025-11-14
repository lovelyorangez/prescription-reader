import pandas as pd
from fuzzywuzzy import process, fuzz
import os
import numpy as np
import json
import re

# --- 1. CONFIGURATION ---
KNOWLEDGE_BASE_FILE = "medicines.csv"
FUZZY_MATCH_THRESHOLD = 50
TOP_N_CANDIDATES = 5

# --- 2. LOAD THE "BRAIN" (KNOWLEDGE BASE) ---
print("🤖 [Brain] Loading medical knowledge base (medicines.csv)...")
try:
    use_cols = [
        "name", 
        "short_composition1", 
        "short_composition2", 
        "use0", "use1", "use2", "use3", "use4"
    ]
    df_medicines = pd.read_csv(KNOWLEDGE_BASE_FILE, usecols=use_cols)
    
    df_medicines = df_medicines.fillna('')
    
    df_medicines["generic_name"] = df_medicines["short_composition1"] + " " + df_medicines["short_composition2"]
    
    use_columns = ["use0", "use1", "use2", "use3", "use4"]
    df_medicines["uses"] = df_medicines[use_columns].apply(
        lambda row: ' '.join(row.values.astype(str)).lower(), axis=1
    )
    
    medicine_names_list = df_medicines["name"].dropna().unique().tolist()
    
    print("🤖 [Brain] Creating product-to-generic lookup...")
    df_medicines.set_index('name', inplace=True)
    
    print(f"🤖 [Brain] Knowledge base loaded. {len(medicine_names_list)} unique medicines indexed.")

except FileNotFoundError:
    print(f"❌ [Brain] CRITICAL ERROR: '{KNOWLEDGE_BASE_FILE}' not found!")
    df_medicines = None
    medicine_names_list = []
except ValueError as e:
    print(f"❌ [Brain] CRITICAL ERROR: Your CSV is missing a required column.")
    print(f"Details: {e}")
    df_medicines = None
    medicine_names_list = []
except Exception as e:
    print(f"❌ [Brain] Error loading CSV: {e}")
    df_medicines = None
    medicine_names_list = []

# --- 3. THE "SPELLCHECKER" & "ASSISTANT" FUNCTION ---

def get_drug_candidates(messy_names: list) -> dict:
    """
    Finds the top product matches and then finds their generic salt composition.
    """
    if df_medicines is None or not medicine_names_list:
        print("❌ [Brain] Cannot get candidates, knowledge base not loaded.")
        return {}
        
    candidate_dict = {}
    
    for messy_name in messy_names:
        product_matches = process.extract(
            messy_name, 
            medicine_names_list, 
            limit=TOP_N_CANDIDATES, 
            scorer=fuzz.WRatio
        )
        
        generic_candidates = set()
        
        for product_name, score in product_matches:
            if score >= FUZZY_MATCH_THRESHOLD:
                try:
                    # --- THIS IS THE FIX ---
                    # 1. Get the data (which could be a string OR a Series)
                    generic_name_data = df_medicines.loc[product_name, "generic_name"]
                    
                    generic_name = ""
                    if isinstance(generic_name_data, str):
                        # Case 1: Single match, it's a string
                        generic_name = generic_name_data
                    elif not generic_name_data.empty:
                        # Case 2: Multiple matches, it's a Series.
                        # We just take the first one (they're all the same)
                        generic_name = generic_name_data.iloc[0] 
                    
                    # 2. Now we can safely check the single string
                    if generic_name:
                        generic_name = re.sub(r'[\(\[].*?[\)\]]', '', generic_name).strip()
                        if generic_name:
                            generic_candidates.add(generic_name)
                    # --- END OF FIX ---

                except KeyError:
                    pass
        
        final_list = list(generic_candidates)
        if not final_list:
            final_list = ["UNKNOWN"]

        candidate_dict[messy_name] = final_list
        print(f"🤖 [Brain] Candidates for '{messy_name}': {final_list}")
            
    return candidate_dict

# --- 4. Placeholder functions (not used by main.py) ---
def run_reasoning_engine(candidates: list, diagnosis_list: list) -> tuple[str, str]:
    pass

def decipher_prescription(entities: dict) -> list:
    pass