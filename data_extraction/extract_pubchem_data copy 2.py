import requests
import json
import time
from urllib.parse import quote

PUGREST_BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"

def get_cid(chemical_name: str) -> int | None:
    """Get PubChem CID for a given chemical name."""
    name_enc = quote(chemical_name)
    url = f"{PUGREST_BASE}/compound/name/{name_enc}/cids/JSON"
    resp = requests.get(url)
    if resp.status_code != 200:
        print(f"[WARN] Unable to get CID for {chemical_name} — HTTP {resp.status_code}")
        return None
    data = resp.json()
    cid_list = data.get("IdentifierList", {}).get("CID", [])
    if cid_list:
        return cid_list[0]
    print(f"[WARN] No CID found for {chemical_name}")
    return None

def get_properties(cid: int, properties: list[str]) -> dict:
    """Get specified molecular properties for a given CID."""
    props = ",".join(properties)
    url = f"{PUGREST_BASE}/compound/cid/{cid}/property/{props}/JSON"
    resp = requests.get(url)
    resp.raise_for_status()
    data = resp.json()
    props_data = data.get("PropertyTable", {}).get("Properties", [])
    if props_data:
        return props_data[0]
    return {}

def get_ghs_classification(cid: int) -> dict:
    """Retrieve only the GHS Classification block."""
    url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{cid}/JSON?heading=GHS+Classification"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        try:
            return resp.json()
        except json.JSONDecodeError:
            clean = ''.join(ch for ch in resp.text if ch.isprintable())
            return json.loads(clean)
    except Exception as e:
        print(f"[WARN] GHS section not found for CID {cid}: {e}")
        return {}

def extract_chemical_record(name: str) -> dict | None:
    """Fetch and assemble chemical record info for the given name."""
    cid = get_cid(name)
    if cid is None:
        return None
    
    # slow down to respect usage policy
    time.sleep(0.2)
    
    props = get_properties(cid, ["IUPACName", "MolecularFormula", "MolecularWeight", "CanonicalSMILES"])
    classification = get_ghs_classification(cid)
    
    record = {
        "name": name,
        "cid": cid,
        "iupac_name": props.get("IUPACName"),
        "formula": props.get("MolecularFormula"),
        "molecular_weight": props.get("MolecularWeight"),
        "smiles": props.get("CanonicalSMILES"),
        "ghs_classification": classification,
        "pubchem_url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}"
    }
    return record

def batch_extract(names: list[str], output_file: str = "chemicals.json"):
    results = []
    for nm in names:
        rec = extract_chemical_record(nm)
        if rec:
            results.append(rec)
        else:
            print(f"[ERROR] Skipping {nm}")
        # further throttling
        time.sleep(0.5)
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)
    print(f"[INFO] Saved {len(results)} records to {output_file}")

if __name__ == "__main__":
    chemicals = [
        "sodium hypochlorite",
        "ammonia",
        "hydrochloric acid",
        "acetone"
    ]
    batch_extract(chemicals, "chemical_data.json")
