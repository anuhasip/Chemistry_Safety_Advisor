# main.py
from chemical_database import ChemicalDatabase
from expert_system import ChemistrySafetyAdvisor

def main():
    """Main function to run the expert system in console mode"""
    print("🧪 Chemistry Safety Advisor Expert System")
    print("=" * 50)
    
    # Initialize system
    database = ChemicalDatabase('comprehensive_chemical_database.json')
    advisor = ChemistrySafetyAdvisor(database)
    
    # Example analyses
    test_cases = [
        (["sulfuric acid", "sodium hydroxide"], ["mixing"]),
        (["acetone"], ["heating"]),
        (["sodium metal"], ["cutting", "weighing"]),
        (["sulfuric acid", "methanol", "acetic acid"], ["mixing", "heating"]),
        (["potassium cyanide"], ["weighing", "dissolving"])
    ]
    
    for i, (chemicals, operations) in enumerate(test_cases, 1):
        print(f"\nExample {i}: {', '.join(chemicals)}")
        print("-" * 40)
        
        advice = advisor.analyze_procedure(chemicals, operations)
        display_console_results(advice)

def display_console_results(advice):
    """Display safety advice in console"""
    if advice['critical']:
        print("🚨 CRITICAL WARNINGS:")
        for warning in advice['critical']:
            print(f"   • {warning}")
        print()
    
    if advice['warnings']:
        print("⚠️  WARNINGS:")
        for warning in advice['warnings']:
            print(f"   • {warning}")
        print()
    
    if advice['ppe']:
        print("🛡️  PERSONAL PROTECTIVE EQUIPMENT:")
        for ppe in advice['ppe']:
            print(f"   • {ppe}")
        print()
    
    if advice['procedural']:
        print("📋 PROCEDURAL ADVICE:")
        for proc in advice['procedural']:
            print(f"   • {proc}")
        print()
    
    if advice['info']:
        print("ℹ️  CHEMICAL INFORMATION:")
        for info in advice['info']:
            print(f"   • {info}")
        print()

def interactive_mode():
    """Interactive console mode"""
    database = ChemicalDatabase('comprehensive_chemical_database.json')
    advisor = ChemistrySafetyAdvisor(database)
    
    print("🧪 Interactive Chemistry Safety Advisor")
    print("Type 'quit' to exit\n")
    
    available_chemicals = database.get_all_chemical_names()
    print(f"Available chemicals ({len(available_chemicals)}): {', '.join(available_chemicals[:10])}...")
    
    while True:
        # Get chemical input
        chem_input = input("\nEnter chemical names (comma-separated): ").strip()
        if chem_input.lower() == 'quit':
            break
        
        chemical_names = [name.strip().lower() for name in chem_input.split(',')]
        
        # Validate chemicals
        valid_chemicals = []
        for chem in chemical_names:
            if chem in available_chemicals:
                valid_chemicals.append(chem)
            else:
                print(f"⚠️  Warning: '{chem}' not found in database")
        
        if not valid_chemicals:
            print("❌ No valid chemicals entered. Try again.")
            continue
        
        # Get operations
        operations_input = input("Enter operations (comma-separated, or press Enter for none): ").strip()
        operations = [op.strip().lower() for op in operations_input.split(',')] if operations_input else []
        
        # Analyze
        advice = advisor.analyze_procedure(valid_chemicals, operations)
        display_console_results(advice)

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "interactive":
        interactive_mode()
    else:
        main()