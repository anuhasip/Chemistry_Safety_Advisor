import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import json
import re

class NioshScraper:
    def __init__(self):
        self.base_url = "https://www.cdc.gov"
        self.chemical_data = []
    
    def get_chemical_list(self):
        """Get the list of chemicals from the NIOSH index"""
        # The actual index page has a different structure
        index_url = f"{self.base_url}/niosh/npg/default.html"
        try:
            response = requests.get(index_url)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            chemicals = []
            
            # Look for chemical links in the main content
            # Chemical links typically point to npgdXXXX.html
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                # Match patterns like /niosh/npg/npgd0001.html
                if re.match(r'/niosh/npg/npgd\d+\.html', href):
                    chemical_name = link.get_text(strip=True)
                    if chemical_name and len(chemical_name) > 1:
                        chemical_url = f"{self.base_url}{href}"
                        chemicals.append({
                            'name': chemical_name,
                            'url': chemical_url
                        })
            
            print(f"Found {len(chemicals)} chemicals")
            return chemicals
            
        except Exception as e:
            print(f"Error getting chemical list: {e}")
            return []
    
    def scrape_chemical_data(self, chemical_url, chemical_name):
        """Scrape data for a single chemical"""
        try:
            print(f"  Accessing: {chemical_url}")
            response = requests.get(chemical_url)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            data = {
                'name': chemical_name,
                'url': chemical_url,
                'cas_number': '',
                'osha_pel': '',
                'niosh_rel': '',
                'idlh': '',
                'physical_description': '',
                'health_effects': '',
                'target_organs': '',
                'first_aid': '',
                'respiratory_protection': '',
                'skin_protection': ''
            }
            
            # NIOSH pages use specific div structures with headings
            # Look for the main content container
            content = soup.find('div', {'id': 'contentArea'}) or soup.find('main') or soup
            
            # Extract CAS number - usually near the beginning
            cas_pattern = r'CAS No\.?:?\s*([0-9-]+)'
            cas_match = re.search(cas_pattern, content.get_text(), re.IGNORECASE)
            if cas_match:
                data['cas_number'] = cas_match.group(1)
            
            # Extract key data using common NIOSH headings
            headings = content.find_all(['h2', 'h3', 'strong', 'b'])
            
            current_section = ''
            for heading in headings:
                text = heading.get_text(strip=True).lower()
                
                # Check if this is a section heading
                if 'exposure limits' in text:
                    current_section = 'exposure'
                elif 'physical description' in text:
                    current_section = 'physical'
                elif 'health effects' in text:
                    current_section = 'health'
                elif 'first aid' in text:
                    current_section = 'first_aid'
                elif 'respiratory protection' in text:
                    current_section = 'respiratory'
                elif 'skin protection' in text:
                    current_section = 'skin'
                elif 'target organs' in text:
                    current_section = 'target_organs'
                
                # Extract data based on current section
                if current_section:
                    next_elem = heading.find_next()
                    if next_elem:
                        section_text = next_elem.get_text(strip=True)
                        
                        if current_section == 'exposure':
                            # Extract OSHA PEL, NIOSH REL, IDLH
                            if 'osha pel' in text or 'pel' in text.lower():
                                data['osha_pel'] = self.extract_value(section_text)
                            elif 'niosh rel' in text or 'rel' in text.lower():
                                data['niosh_rel'] = self.extract_value(section_text)
                            elif 'idlh' in text:
                                data['idlh'] = self.extract_value(section_text)
                        
                        elif current_section in data:
                            if not data[current_section]:  # Only set if empty
                                data[current_section] = section_text[:500]  # Limit length
            
            # Alternative approach: look for tables
            tables = content.find_all('table')
            for table in tables:
                self.extract_from_table(table, data)
            
            # If we still don't have key data, try a broader text search
            if not data['osha_pel'] or not data['niosh_rel']:
                self.extract_from_text(content.get_text(), data)
            
            return data
            
        except Exception as e:
            print(f"Error scraping {chemical_url}: {e}")
            return None
    
    def extract_from_table(self, table, data):
        """Extract data from HTML tables"""
        rows = table.find_all('tr')
        for row in rows:
            cells = row.find_all(['td', 'th'])
            if len(cells) >= 2:
                key = cells[0].get_text(strip=True).lower()
                value = cells[1].get_text(strip=True)
                
                if 'cas' in key:
                    data['cas_number'] = value
                elif 'osha' in key and 'pel' in key:
                    data['osha_pel'] = value
                elif 'niosh' in key and 'rel' in key:
                    data['niosh_rel'] = value
                elif 'idlh' in key:
                    data['idlh'] = value
    
    def extract_from_text(self, text, data):
        """Extract data from plain text using patterns"""
        # OSHA PEL patterns
        pel_patterns = [
            r'OSHA PEL[:\\s]*([^\\n\\r]+)',
            r'PEL[:\\s]*([^\\n\\r]+)',
            r'OSHA[:\\s]*([0-9].*?)(?:\\n|$|NIOSH|IDLH)'
        ]
        
        for pattern in pel_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match and not data['osha_pel']:
                data['osha_pel'] = match.group(1).strip()
        
        # NIOSH REL patterns
        rel_patterns = [
            r'NIOSH REL[:\\s]*([^\\n\\r]+)',
            r'REL[:\\s]*([^\\n\\r]+)',
            r'NIOSH[:\\s]*([0-9].*?)(?:\\n|$|OSHA|IDLH)'
        ]
        
        for pattern in rel_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match and not data['niosh_rel']:
                data['niosh_rel'] = match.group(1).strip()
    
    def extract_value(self, text):
        """Extract the value part from text"""
        # Remove labels and get the actual value
        patterns_to_remove = [
            r'^OSHA\\s*PEL\\s*:?\\s*',
            r'^NIOSH\\s*REL\\s*:?\\s*', 
            r'^IDLH\\s*:?\\s*',
            r'^.*?:\\s*'
        ]
        
        for pattern in patterns_to_remove:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        
        return text.strip()
    
    def scrape_all_chemicals(self, limit=10):
        """Scrape data for all chemicals (with limit to be respectful)"""
        print("Getting chemical list...")
        chemicals = self.get_chemical_list()
        
        if not chemicals:
            print("No chemicals found. The website structure may have changed.")
            return
        
        chemicals = chemicals[:limit]
        print(f"Scraping {len(chemicals)} chemicals...")
        
        for i, chem in enumerate(chemicals):
            print(f"Scraping {i+1}/{len(chemicals)}: {chem['name']}")
            data = self.scrape_chemical_data(chem['url'], chem['name'])
            if data:
                self.chemical_data.append(data)
                print(f"    CAS: {data['cas_number']}, OSHA PEL: {data['osha_pel']}")
            else:
                print(f"    Failed to scrape {chem['name']}")
            
            time.sleep(2)  # Be respectful to the server
    
    def save_to_csv(self, filename="niosh_data.csv"):
        """Save scraped data to CSV"""
        if self.chemical_data:
            df = pd.DataFrame(self.chemical_data)
            df.to_csv(filename, index=False)
            print(f"Saved {len(self.chemical_data)} chemicals to {filename}")
        else:
            print("No data to save")
    
    def save_to_json(self, filename="niosh_data.json"):
        """Save scraped data to JSON"""
        if self.chemical_data:
            with open(filename, 'w') as f:
                json.dump(self.chemical_data, f, indent=2)
            print(f"Saved {len(self.chemical_data)} chemicals to {filename}")
        else:
            print("No data to save")

# Test with a smaller number first
if __name__ == "__main__":
    scraper = NioshScraper()
    scraper.scrape_all_chemicals(limit=5)  # Start with just 5 to test
    scraper.save_to_csv("niosh_test_data.csv")
    scraper.save_to_json("niosh_test_data.json")