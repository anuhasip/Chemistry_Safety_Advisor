import requests
import json
import time
from typing import Dict, List, Optional

class ChemicalDataExtractor:
    def __init__(self):
        self.base_url = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
        self.extracted_data = {}
    
    def get_compound_id(self, chemical_name: str) -> Optional[str]:
        """Get CID (Compound ID) from chemical name"""
        try:
            url = f"{self.base_url}/compound/name/{chemical_name}/cids/JSON"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                cids = data.get('IdentifierList', {}).get('CID', [])
                return str(cids[0]) if cids else None
        except Exception as e:
            print(f"Error getting CID for {chemical_name}: {e}")
        return None
    
    def get_ghs_classification(self, cid: str) -> Dict:
        """Get GHS hazard classifications"""
        try:
            url = f"{self.base_url}/compound/cid/{cid}/JSON"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                return self.parse_ghs_data(response.json())
        except Exception as e:
            print(f"Error getting GHS data for CID {cid}: {e}")
        return {}
    
    def parse_ghs_data(self, data: Dict) -> Dict:
        """Parse GHS hazard information from PubChem response"""
        hazards = []
        hazard_statements = []
        
        try:
            # Extract from various possible locations in the response
            props = data.get('PC_Compounds', [{}])[0].get('props', [])
            
            for prop in props:
                urn = prop.get('urn', {})
                label = urn.get('label', '').lower()
                
                if 'ghs' in label or 'hazard' in label:
                    value = prop.get('value', {})
                    if value.get('sval'):
                        hazard_info = value['sval']
                        if 'hazard' in hazard_info.lower():
                            hazards.append(hazard_info)
                    
        except Exception as e:
            print(f"Error parsing GHS data: {e}")
        
        return {
            'hazards': hazards,
            'hazard_statements': hazard_statements
        }
    
    def get_safety_data(self, cid: str) -> Dict:
        """Get safety and handling information"""
        try:
            url = f"{self.base_url}/compound/cid/{cid}/safety/JSON"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                return self.parse_safety_data(response.json())
        except Exception as e:
            print(f"Error getting safety data for CID {cid}: {e}")
        return {}
    
    def parse_safety_data(self, data: Dict) -> Dict:
        """Parse safety information"""
        safety_info = {
            'handling_notes': [],
            'storage_notes': [],
            'exposure_controls': []
        }
        
        try:
            # This structure may vary - we'll extract what we can find
            records = data.get('SafetyAndHazards', {}).get('SafetyAndHazardProperties', [])
            
            for record in records:
                if 'Value' in record and 'String' in record['Value']:
                    text = record['Value']['String']
                    if any(keyword in text.lower() for keyword in ['handle', 'use', 'caution']):
                        safety_info['handling_notes'].append(text)
                    elif any(keyword in text.lower() for keyword in ['store', 'storage']):
                        safety_info['storage_notes'].append(text)
                    
        except Exception as e:
            print(f"Error parsing safety data: {e}")
        
        return safety_info
    
    def extract_chemical_data(self, chemical_name: str) -> Dict:
        """Main function to extract all data for a chemical"""
        print(f"Extracting data for: {chemical_name}")
        
        cid = self.get_compound_id(chemical_name)
        if not cid:
            print(f"  Could not find CID for {chemical_name}")
            return None
        
        print(f"  Found CID: {cid}")
        
        # Get data from different endpoints
        ghs_data = self.get_ghs_classification(cid)
        safety_data = self.get_safety_data(cid)
        
        # Map to our standardized format
        standardized_data = self.standardize_data(chemical_name, ghs_data, safety_data)
        
        return standardized_data
    
    def standardize_data(self, chemical_name: str, ghs_data: Dict, safety_data: Dict) -> Dict:
        """Convert extracted data to our standardized format"""
        
        # Map GHS phrases to our hazard categories
        hazard_map = {
            'flammable': ['flammable', 'combustible', 'catches fire'],
            'corrosive': ['corrosive', 'causes burn', 'skin damage'],
            'oxidizer': ['oxidizing', 'oxidiser', 'oxidizer'],
            'toxic': ['toxic', 'fatal', 'poison', 'lethal'],
            'health_hazard': ['health hazard', 'carcinogen', 'mutagen'],
            'irritant': ['irritant', 'skin irritation', 'eye irritation'],
            'environmental': ['environmental hazard', 'aquatic toxic']
        }
        
        # Determine hazards from GHS data
        detected_hazards = []
        all_text = ' '.join(ghs_data.get('hazards', [])).lower()
        
        for hazard_type, keywords in hazard_map.items():
            if any(keyword in all_text for keyword in keywords):
                detected_hazards.append(hazard_type)
        
        # If no hazards detected but we have data, mark for manual review
        if not detected_hazards and ghs_data.get('hazards'):
            detected_hazards = ['manual_review_needed']
        
        # Determine incompatibilities based on chemical properties
        incompatibilities = self.determine_incompatibilities(detected_hazards, chemical_name)
        
        # Determine PPE based on hazards
        required_ppe = self.determine_ppe(detected_hazards)
        
        return {
            'name': chemical_name,
            'pubchem_cid': self.get_compound_id(chemical_name),
            'hazards': detected_hazards,
            'incompatibilities': incompatibilities,
            'required_ppe': required_ppe,
            'handling_notes': safety_data.get('handling_notes', []),
            'storage_notes': safety_data.get('storage_notes', []),
            'raw_ghs_data': ghs_data.get('hazards', []),
            'data_source': 'pubchem'
        }
    
    def determine_incompatibilities(self, hazards: List[str], chemical_name: str) -> List[str]:
        """Determine incompatibilities based on hazard types"""
        incompatibilities = []
        
        incompatibility_rules = {
            'acid': ['bases', 'cyanides', 'active_metals'],
            'base': ['acids', 'metals', 'ammonium_salts'],
            'oxidizer': ['flammables', 'reducibles', 'organic_materials'],
            'water_reactive': ['water', 'aqueous_solutions'],
            'flammable': ['oxidizers', 'strong_acids', 'strong_bases']
        }
        
        # Chemical-specific rules
        chemical_specific = {
            'sulfuric_acid': ['water', 'bases', 'chlorates', 'organic_materials'],
            'sodium_hydroxide': ['acids', 'metals', 'ammonium_salts'],
            'acetone': ['strong_oxidizers'],
            'sodium_metal': ['water', 'halogenated_compounds']
        }
        
        # Add chemical-specific incompatibilities first
        chem_key = chemical_name.lower().replace(' ', '_')
        if chem_key in chemical_specific:
            incompatibilities.extend(chemical_specific[chem_key])
        
        # Add hazard-based incompatibilities
        for hazard in hazards:
            if hazard in incompatibility_rules:
                incompatibilities.extend(incompatibility_rules[hazard])
        
        return list(set(incompatibilities))  # Remove duplicates
    
    def determine_ppe(self, hazards: List[str]) -> List[str]:
        """Determine basic PPE requirements based on hazards"""
        ppe_rules = {
            'corrosive': ['chemical_goggles', 'lab_coat', 'gloves'],
            'toxic': ['fume_hood', 'gloves', 'lab_coat'],
            'flammable': ['safety_glasses', 'lab_coat', 'no_synthetic_clothing'],
            'oxidizer': ['safety_glasses', 'lab_coat', 'gloves'],
            'health_hazard': ['gloves', 'lab_coat', 'adequate_ventilation']
        }
        
        required_ppe = []
        for hazard in hazards:
            if hazard in ppe_rules:
                required_ppe.extend(ppe_rules[hazard])
        
        return list(set(required_ppe))
    
    def extract_multiple_chemicals(self, chemical_list: List[str], output_file: str = "chemical_data.json"):
        """Extract data for multiple chemicals and save to file"""
        results = {}
        
        for chemical in chemical_list:
            data = self.extract_chemical_data(chemical)
            if data:
                results[chemical] = data
            time.sleep(1)  # Be nice to the API
        
        # Save results
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        print(f"Extracted data for {len(results)} chemicals. Saved to {output_file}")
        return results

# Let's extract data for some common lab chemicals
if __name__ == "__main__":
    extractor = ChemicalDataExtractor()
    
    # Common laboratory chemicals
    common_chemicals = [
        "sulfuric acid",
        "hydrochloric acid", 
        "sodium hydroxide",
        "nitric acid",
        "acetone",
        "methanol",
        "ethanol",
        "sodium chloride",
        "potassium hydroxide",
        "ammonia",
        "hydrogen peroxide",
        "acetic acid",
        "toluene",
        "hexane",
        "diethyl ether"
    ]
    
    print("Starting chemical data extraction...")
    results = extractor.extract_multiple_chemicals(common_chemicals)
    
    # Print summary
    print("\n=== EXTRACTION SUMMARY ===")
    for chem, data in results.items():
        print(f"{chem}:")
        print(f"  Hazards: {data['hazards']}")
        print(f"  Incompatibilities: {data['incompatibilities'][:3]}...")  # First 3 only
        print(f"  PPE: {data['required_ppe']}")
        print()