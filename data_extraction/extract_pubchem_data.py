import pubchempy as pcp
import requests
import json
import time

def find_recursive(data_blob, key_to_find, value_to_find):
    """
    Recursively search a nested data structure (lists/dicts) for a
    dictionary that has a specific key/value pair.
    
    Returns: The dictionary (a 'block') that matches, or None
    """
    if isinstance(data_blob, dict):
        # Check if the current dictionary is the one we want
        if data_blob.get(key_to_find) == value_to_find:
            return data_blob
        
        # If not, recurse into its values
        for value in data_blob.values():
            found = find_recursive(value, key_to_find, value_to_find)
            if found:
                return found
                
    elif isinstance(data_blob, list):
        # If it's a list, recurse into its items
        for item in data_blob:
            found = find_recursive(item, key_to_find, value_to_find)
            if found:
                return found
                
    # If we've searched all paths and found nothing
    return None

def get_ghs_codes_from_cid(cid):
    """
    Fetches the full PubChem record and extracts GHS hazard codes (H-Codes)
    using a robust recursive search.
    """
    print(f"Fetching data for CID {cid}...")
    url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{cid}/JSON/"
    
    h_codes = []
    
    try:
        response = requests.get(url)
        response.raise_for_status() # Raise an error for bad responses (404, 500)
        data = response.json()
        
        # 1. Start the recursive search from the top 'Record'
        record = data.get('Record')
        if not record:
            print(f"  No 'Record' found in JSON for CID {cid}.")
            return []

        # 2. Find the "GHS Hazard Statements" block, wherever it is
        #    This is much more reliable than trying to guess the path.
        info_block = find_recursive(record, 'Name', 'GHS Hazard Statements')
        
        if info_block:
            # 3. Found it! Extract the codes from the 'StringWithMarkup' list
            for statement in info_block['Value'].get('StringWithMarkup', []):
                code = statement['String'].split(':')[0]
                if code.startswith('H'):
                    h_codes.append(code)
        else:
            print(f"  No 'GHS Hazard Statements' block found for CID {cid}.")

    except requests.RequestException as e:
        print(f"  Error fetching HTTP data for CID {cid}: {e}")
    except json.JSONDecodeError:
        print(f"  Error decoding JSON response for CID {cid}.")
    except Exception as e:
        print(f"  An unknown error occurred during parsing for CID {cid}: {e}")
        
    return list(set(h_codes)) # Return unique codes

# --- Main Script ---

chemical_list = [
    'Acetone', 
    'Nitric Acid', 
    'Sodium Hypochlorite', # Bleach
    'Ammonia',
    'Sulfuric Acid',
    'Sodium Hydroxide'
]

chemical_database = {}

print("--- Starting Chemical Database Builder ---")

for name in chemical_list:
    cid = None
    try:
        # 1. Get the Compound ID (CID) from the name
        compounds = pcp.get_compounds(name, 'name')
        if not compounds:
            print(f"Could not find compound '{name}' on PubChem.")
            continue
            
        cid = compounds[0].cid
        
        # 2. Get the GHS codes from the CID using our robust function
        h_codes = get_ghs_codes_from_cid(cid)
        
        # 3. Store in our database
        chemical_database[name] = {
            'cid': cid,
            'h_codes': h_codes
        }
        
        if h_codes:
            print(f"  Successfully processed {name} (CID {cid}) with {len(h_codes)} codes.")
        else:
            # This is OK, some simple chemicals might not have GHS codes
            print(f"  Successfully processed {name} (CID {cid}), no GHS codes listed.")
        
        # Be nice to the API - don't send requests too fast
        time.sleep(1) 

    except Exception as e:
        print(f"Could not process {name} (CID {cid}): {e}")

# 4. Save the database to a local file
try:
    with open('knowledge_base.json', 'w') as f:
        json.dump(chemical_database, f, indent=2)
    
    print("\n--- knowledge_base.json created successfully! ---")
    print(json.dumps(chemical_database, indent=2))
except IOError as e:
    print(f"\n--- CRITICAL ERROR: Could not write to knowledge_base.json ---")
    print(e)