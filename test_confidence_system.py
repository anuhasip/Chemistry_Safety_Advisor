# test_confidence_system.py
"""
Test script to demonstrate confidence handling, explainability, and alternative solutions
in the Chemistry Safety Advisor Expert System
"""

from expert_system import ChemistrySafetyAdvisor
from chemical_database import ChemicalDatabase
import json

def print_separator(title=""):
    """Print a formatted separator"""
    if title:
        print(f"\n{'='*80}")
        print(f"  {title}")
        print(f"{'='*80}\n")
    else:
        print(f"\n{'-'*80}\n")

def display_advice(advice):
    """Display advice with confidence and explanations"""
    
    print_separator("ANALYSIS RESULTS")
    
    # Display context
    if advice.get('context'):
        print("📋 Analysis Context:")
        print(f"   Chemicals: {', '.join(advice['context']['chemicals'])}")
        print(f"   Operations: {', '.join(advice['context'].get('operations', []))}")
        print(f"   Input Confidence: {advice['context']['input_confidence']:.1%}")
        print_separator()
    
    # Critical warnings with confidence
    if advice.get('critical'):
        print("🚨 CRITICAL WARNINGS:")
        for i, warning in enumerate(advice['critical'], 1):
            print(f"\n{i}. {warning.get('message', warning)}")
            print(f"   Confidence: {warning.get('confidence', 0.9):.1%}")
            print(f"   Explanation: {warning.get('explanation', 'N/A')}")
            print(f"   Rule ID: {warning.get('rule_id', 'unknown')}")
        print_separator()
    
    # Alternative Recommendations (NEW FEATURE)
    if advice.get('recommendations'):
        print("💡 RECOMMENDED ALTERNATIVE SOLUTIONS (Ranked by Score):")
        for i, rec in enumerate(advice['recommendations'], 1):
            print(f"\n{i}. {rec['action']}")
            print(f"   Score: {rec['score']:.1%} | Cost: {rec['cost']} | Effort: {rec['effort']}")
            print(f"   Explanation: {rec['explanation']}")
            if rec.get('tradeoffs'):
                print(f"   Trade-offs: {rec['tradeoffs']}")
            print(f"   Rules: {', '.join(rec['rule_ids'])}")
            if i >= 5:  # Show top 5
                remaining = len(advice['recommendations']) - 5
                if remaining > 0:
                    print(f"\n   ... and {remaining} more alternatives")
                break
        print_separator()
    
    # Regular warnings
    if advice.get('warnings'):
        print("⚠️ WARNINGS:")
        for i, warning in enumerate(advice['warnings'], 1):
            print(f"\n{i}. {warning.get('message', warning)}")
            print(f"   Confidence: {warning.get('confidence', 0.9):.1%}")
        print_separator()
    
    # PPE recommendations
    if advice.get('ppe'):
        print("🛡️ PPE REQUIREMENTS:")
        for i, ppe in enumerate(advice['ppe'], 1):
            print(f"{i}. {ppe.get('message', ppe)} (Confidence: {ppe.get('confidence', 0.9):.1%})")
        print_separator()
    
    # Explainability: Fired Rules Log (NEW FEATURE)
    if advice.get('fired_rules'):
        print("🔍 EXPLAINABILITY - FIRED RULES LOG:")
        for i, log_entry in enumerate(advice['fired_rules'], 1):
            print(f"\n{i}. Rule: {log_entry.get('rule', 'unknown')}")
            print(f"   Confidence: {log_entry.get('confidence', 0.0):.2%}")
            print(f"   Explanation: {log_entry.get('explanation', 'N/A')}")
            if log_entry.get('matched_facts'):
                print(f"   Matched Facts:")
                for fact in log_entry['matched_facts']:
                    print(f"      - {fact}")
        print_separator()

def test_scenario_1():
    """Test incompatible chemicals scenario"""
    print_separator("TEST SCENARIO 1: INCOMPATIBLE CHEMICALS")
    
    db = ChemicalDatabase("chemical_database.json")
    advisor = ChemistrySafetyAdvisor(db)
    
    # Analyze procedure with incompatible chemicals
    advice = advisor.analyze_procedure(
        chemical_names=["hydrochloric acid", "sodium hydroxide"],
        operations=["mixing"],
        input_confidence=0.95
    )
    
    display_advice(advice)

def test_scenario_2():
    """Test heating flammable materials"""
    print_separator("TEST SCENARIO 2: HEATING FLAMMABLE MATERIALS")
    
    db = ChemicalDatabase("chemical_database.json")
    advisor = ChemistrySafetyAdvisor(db)
    
    # Analyze procedure with flammable chemical and heating
    advice = advisor.analyze_procedure(
        chemical_names=["acetone", "ethanol"],
        operations=["heating", "distillation"],
        input_confidence=0.90
    )
    
    display_advice(advice)

def test_scenario_3():
    """Test toxic chemicals"""
    print_separator("TEST SCENARIO 3: TOXIC/CARCINOGENIC CHEMICALS")
    
    db = ChemicalDatabase("chemical_database.json")
    advisor = ChemistrySafetyAdvisor(db)
    
    # Analyze procedure with toxic chemicals
    advice = advisor.analyze_procedure(
        chemical_names=["benzene", "formaldehyde"],
        operations=["mixing", "stirring"],
        input_confidence=0.88
    )
    
    display_advice(advice)

def test_scenario_4():
    """Test oxidizer with flammable"""
    print_separator("TEST SCENARIO 4: OXIDIZER + FLAMMABLE")
    
    db = ChemicalDatabase("chemical_database.json")
    advisor = ChemistrySafetyAdvisor(db)
    
    # Analyze procedure with oxidizer and flammable
    advice = advisor.analyze_procedure(
        chemical_names=["hydrogen peroxide", "acetone"],
        operations=["mixing"],
        input_confidence=0.92
    )
    
    display_advice(advice)

def main():
    """Run all test scenarios"""
    print("\n" + "="*80)
    print("  CHEMISTRY SAFETY ADVISOR - CONFIDENCE & EXPLAINABILITY TEST")
    print("="*80)
    
    try:
        # Run test scenarios
        test_scenario_1()
        test_scenario_2()
        test_scenario_3()
        test_scenario_4()
        
        print("\n" + "="*80)
        print("  ALL TESTS COMPLETED")
        print("="*80 + "\n")
        
        print("✅ Key Features Demonstrated:")
        print("   1. Confidence levels for all advice (0.0 - 1.0)")
        print("   2. Explainability through fired rules log")
        print("   3. Alternative solutions ranked by score")
        print("   4. Trade-off analysis for each recommendation")
        print("   5. Rule traceability (which rules generated each advice)")
        print("   6. Matched facts showing evidence for each recommendation")
        
    except Exception as e:
        print(f"\n❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
