# chemical_database.py
import json
from typing import Dict, List

class ChemicalDatabase:
    def __init__(self, database_path: str):
        self.database_path = database_path
        self.chemical_db = self.load_database()
    
    def load_database(self) -> Dict:
        """Load the chemical database from JSON file"""
        try:
            with open(self.database_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Error: Database file {self.database_path} not found")
            return {}
    
    def get_chemical_data(self, chemical_name: str) -> Dict:
        """Get chemical data from database with case-insensitive lookup"""
        chemical_name_lower = chemical_name.lower()
        return self.chemical_db.get(chemical_name_lower, {})
    
    def get_all_chemical_names(self) -> List[str]:
        """Get list of all chemical names in the database"""
        return list(self.chemical_db.keys())
    
    def search_chemicals(self, query: str) -> List[str]:
        """Search for chemicals by name"""
        query = query.lower()
        return [name for name in self.chemical_db.keys() if query in name]
    
    def get_chemical_categories(self) -> Dict[str, List[str]]:
        """Categorize chemicals by their primary hazard"""
        categories = {
            'acids': [],
            'bases': [],
            'solvents': [],
            'oxidizers': [],
            'toxic': [],
            'other': []
        }
        
        for chem_name, chem_data in self.chemical_db.items():
            hazards = chem_data.get('hazards', [])
            hazards_lower = [h.lower() for h in hazards]
            category = chem_data.get('category', '').lower()
            hazards_lower.append(category)
            
            if any(acid in hazards_lower for acid in ['acid', 'acids']):
                categories['acids'].append(chem_name)
            elif any(base in hazards_lower for base in ['bases', 'base']):
                categories['bases'].append(chem_name)
            elif any(solvent in hazards_lower for solvent in ['solvents', 'organic']):
                categories['solvents'].append(chem_name)
            elif any(solvent in hazards_lower for solvent in ['oxidizer', 'oxidizing']):
                categories['oxidizers'].append(chem_name)
            elif any(toxic in hazards_lower for toxic in ['toxic', 'carcinogen', 'poison']):
                categories['toxic'].append(chem_name)
            else:
                categories['other'].append(chem_name)
        
        return categories