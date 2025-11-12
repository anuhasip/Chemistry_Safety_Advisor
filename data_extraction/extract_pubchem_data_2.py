import requests
import json

def get_pubchem_safety(cid):
    url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{cid}/JSON/?heading=Safety+and+Hazards"
    response = requests.get(url)
    if response.status_code != 200:
        return None

    data = response.json()
    sections = data.get("Record", {}).get("Section", [])
    
    # Helper to find section by TOCHeading
    def find_section(sections, heading):
        for sec in sections:
            if sec.get("TOCHeading") == heading:
                return sec
        return None

    safety = find_section(sections, "Safety and Hazards")
    if not safety:
        return {}

    # Extract GHS, NFPA, Reactivity
    ghs = find_section(safety.get("Section", []), "GHS Classification")
    nfpa = find_section(safety.get("Section", []), "NFPA Hazard Classification")
    reactivity = find_section(safety.get("Section", []), "Reactivity Profile")

    result = {
        "cid": cid,
        "ghs": extract_info(ghs),
        "nfpa": extract_info(nfpa),
        "reactivity": extract_info(reactivity)
    }
    return result

def extract_info(section):
    if not section:
        return ""
    # Simplified: get first text block
    for info in section.get("Information", []):
        if "Value" in info and "StringWithMarkup" in info["Value"]:
            return info["Value"]["StringWithMarkup"][0]["String"]
    return ""

# Example usage
cid = 23668728  # Sodium hypochlorite
safety_data = get_pubchem_safety(cid)
print(json.dumps(safety_data, indent=2))