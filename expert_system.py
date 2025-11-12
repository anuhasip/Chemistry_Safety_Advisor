# expert_system.py
import collections
import collections.abc

# Monkey patch collections for Python 3.10+ compatibility
if not hasattr(collections, 'Mapping'):
    collections.Mapping = collections.abc.Mapping
if not hasattr(collections, 'MutableMapping'):
    collections.MutableMapping = collections.abc.MutableMapping

from experta import *
from typing import List, Dict, Tuple
from chemical_database import ChemicalDatabase

# ========== CONFIDENCE COMBINING FUNCTIONS ==========

def combine_conjunctive_min(confidences: List[float]) -> float:
    """Combine confidences using min (conservative AND logic)"""
    return min(confidences) if confidences else 0.0

def combine_independent(confidences: List[float]) -> float:
    """Combine independent confidences: P = 1 - Π(1 - ci)"""
    prod = 1.0
    for c in confidences:
        prod *= (1.0 - c)
    return 1.0 - prod

def combine_disjunctive_max(confidences: List[float]) -> float:
    """Combine confidences using max (OR logic)"""
    return max(confidences) if confidences else 0.0

# ========== FACT DEFINITIONS WITH CONFIDENCE ==========

class Chemical(Fact):
    """Fact representing a chemical in the procedure with confidence"""
    name = Field(str, mandatory=True)
    quantity = Field(float, default=100.0)
    concentration = Field(float, default=1.0)
    confidence = Field(float, default=1.0)  # Confidence in this chemical presence (0.0-1.0)

class Procedure(Fact):
    """Fact representing the lab procedure"""
    chemicals = Field(list, mandatory=True)
    operations = Field(list, default=[])
    confidence = Field(float, default=1.0)  # Confidence in procedure specification

class SafetyAdvice(Fact):
    """Fact representing safety advice with confidence and explanation"""
    type = Field(str, mandatory=True)
    message = Field(str, mandatory=True)
    severity = Field(str, default="medium")
    confidence = Field(float, default=0.9)  # Confidence in this advice
    rule_id = Field(str, default="")  # Which rule generated this
    explanation = Field(str, default="")  # Why this advice is given

class Recommendation(Fact):
    """Fact representing an actionable recommendation with alternatives"""
    action = Field(str, mandatory=True)
    score = Field(float, default=0.5)  # Combined confidence/priority score
    cost = Field(str, default="medium")  # low/medium/high
    effort = Field(str, default="medium")  # low/medium/high
    explanation = Field(str, mandatory=True)
    rule_ids = Field(list, default=[])  # Rules that contributed
    matched_facts = Field(list, default=[])  # Facts that triggered this
    tradeoffs = Field(str, default="")  # Trade-off description

class ChemistrySafetyAdvisor(KnowledgeEngine):
    def __init__(self, chemical_database: ChemicalDatabase):
        super().__init__()
        self.chemical_db = chemical_database
        self.declared_chemicals = {}
        
        # Tracking for explainability and alternatives
        self.recommendations = []  # List of recommendation dicts
        self.fired_rules_log = []  # (rule_name, matched_facts, confidence, explanation)
        self.current_analysis_context = {}  # Store context for explanations
    
    def add_recommendation(self, action: str, score: float, explanation: str, 
                          rule_id: str, matched_facts: List[str] = None,
                          cost: str = "medium", effort: str = "medium", 
                          tradeoffs: str = ""):
        """Helper to add a recommendation with full metadata"""
        if matched_facts is None:
            matched_facts = []
        
        rec = {
            "action": action,
            "score": score,
            "confidence": score,  # alias for clarity
            "explanation": explanation,
            "rule_ids": [rule_id],
            "matched_facts": matched_facts,
            "cost": cost,
            "effort": effort,
            "tradeoffs": tradeoffs
        }
        self.recommendations.append(rec)
        return rec
    
    def log_rule_firing(self, rule_name: str, matched_facts: List[str], 
                       confidence: float, explanation: str):
        """Log when a rule fires for explainability"""
        self.fired_rules_log.append({
            "rule": rule_name,
            "matched_facts": matched_facts,
            "confidence": confidence,
            "explanation": explanation
        })
    
    def declare_chemical_facts(self, chemical_names: List[str], default_confidence: float = 0.95):
        """Declare Chemical facts for all chemicals in the procedure with confidence"""
        for chem_name in chemical_names:
            chem_data = self.chemical_db.get_chemical_data(chem_name)
            if chem_data and chem_name not in self.declared_chemicals:
                # Higher confidence for well-known chemicals
                confidence = default_confidence if chem_data else 0.7
                self.declare(Chemical(
                    name=chem_name,
                    quantity=100.0,
                    concentration=1.0,
                    confidence=confidence
                ))
                self.declared_chemicals[chem_name] = True

    # ========== CORE SAFETY RULES WITH CONFIDENCE AND EXPLAINABILITY ==========

    @Rule(
        AS.chem << Chemical(name=MATCH.name, confidence=MATCH.conf),
        salience=10
    )
    def provide_chemical_info(self, chem, name, conf):
        """Provide basic chemical information with confidence"""
        chem_data = self.chemical_db.get_chemical_data(name)
        if chem_data:
            # Check if we already provided info for this chemical
            info_exists = False
            for fact_id in self.facts:
                fact = self.facts[fact_id]
                if isinstance(fact, SafetyAdvice) and fact.get('type') == 'chemical_info':
                    if name.lower() in str(fact.get('message', '')).lower():
                        info_exists = True
                        break
            
            if not info_exists:
                rule_confidence = 0.95
                combined_conf = conf * rule_confidence
                
                explanation = f"Chemical {chem_data['name']} identified with {len(chem_data.get('hazards', []))} known hazards"
                matched_facts = [f"Chemical: {name} (conf: {conf:.2f})"]
                
                self.log_rule_firing("provide_chemical_info", matched_facts, combined_conf, explanation)
                
                self.declare(SafetyAdvice(
                    type='chemical_info',
                    message=f"{chem_data['name']} - Hazards: {', '.join(chem_data['hazards'])}",
                    severity="low",
                    confidence=combined_conf,
                    rule_id="provide_chemical_info",
                    explanation=explanation
                ))

    @Rule(
        AS.chem1 << Chemical(name=MATCH.name1, confidence=MATCH.conf1),
        AS.chem2 << Chemical(name=MATCH.name2, confidence=MATCH.conf2),
        TEST(lambda name1, name2: name1 != name2),
        salience=100
    )
    def check_chemical_incompatibility(self, chem1, chem2, name1, name2, conf1, conf2):
        """Check for incompatible chemical combinations with confidence scoring"""
        chem1_data = self.chemical_db.get_chemical_data(name1)
        chem2_data = self.chemical_db.get_chemical_data(name2)
        
        if not chem1_data or not chem2_data:
            return
        
        # Confidence is minimum of both chemicals (conservative AND)
        base_confidence = combine_conjunctive_min([conf1, conf2])
        
        incompatibilities = chem1_data.get('incompatibilities', [])
        chem2_hazards = chem2_data.get('hazards', [])
        
        matched_facts = [
            f"Chemical 1: {name1} (conf: {conf1:.2f})",
            f"Chemical 2: {name2} (conf: {conf2:.2f})"
        ]
        
        # Check direct incompatibility
        if any(incomp.lower() in ' '.join(chem2_hazards).lower() for incomp in incompatibilities):
            rule_weight = 0.95  # High confidence for known incompatibilities
            final_confidence = base_confidence * rule_weight
            
            explanation = f"Known incompatibility: {name1} incompatible with {', '.join(chem2_hazards)}"
            
            self.log_rule_firing("check_chemical_incompatibility", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='critical',
                message=f"🚨 CRITICAL: {chem1_data['name']} is incompatible with {chem2_data['name']}! Do not mix.",
                severity="critical",
                confidence=final_confidence,
                rule_id="check_chemical_incompatibility",
                explanation=explanation
            ))
            
            # Add alternative recommendations
            self.add_recommendation(
                action=f"Separate {name1} and {name2} - use different workspaces",
                score=final_confidence,
                explanation=f"Critical incompatibility detected. {explanation}",
                rule_id="check_chemical_incompatibility",
                matched_facts=matched_facts,
                cost="low",
                effort="low",
                tradeoffs="Requires separate workspace but eliminates critical hazard"
            )
            
            self.add_recommendation(
                action=f"Replace {name2} with a compatible alternative",
                score=final_confidence * 0.8,  # Slightly lower as requires substitution
                explanation=f"Using a substitute chemical eliminates incompatibility risk",
                rule_id="check_chemical_incompatibility",
                matched_facts=matched_facts,
                cost="medium",
                effort="medium",
                tradeoffs="May require validation of substitute; safer long-term"
            )
        
        # Special case rules
        self.check_special_incompatibilities(name1, name2, chem1_data, chem2_data, base_confidence, matched_facts)

    def check_special_incompatibilities(self, name1, name2, chem1_data, chem2_data, base_confidence, matched_facts):
        """Check for specific dangerous combinations with confidence and alternatives"""
        # Acid-Base reaction - check both category and hazards
        chem1_category = chem1_data.get('category', '').lower()
        chem2_category = chem2_data.get('category', '').lower()
        chem1_hazards = ' '.join(chem1_data.get('hazards', [])).lower()
        chem2_hazards = ' '.join(chem2_data.get('hazards', [])).lower()
        
        # Check for acid-base reaction using category or hazards
        is_acid_base = ((chem1_category == 'acids' and chem2_category == 'bases') or 
                       (chem1_category == 'bases' and chem2_category == 'acids') or
                       ('acid' in chem1_hazards and 'base' in chem2_hazards) or 
                       ('base' in chem1_hazards and 'acid' in chem2_hazards))
        
        if is_acid_base:
            rule_weight = 0.92
            final_confidence = base_confidence * rule_weight
            explanation = "Acid-base reaction can be violent and exothermic"
            
            self.log_rule_firing("acid_base_incompatibility", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='critical',
                message=f"🚨 CRITICAL: Acid-Base reaction between {chem1_data['name']} and {chem2_data['name']}! Violent reaction possible.",
                severity="critical",
                confidence=final_confidence,
                rule_id="acid_base_incompatibility",
                explanation=explanation
            ))
            
            # Alternative solutions
            self.add_recommendation(
                action="Add acid to base slowly with constant stirring and cooling",
                score=final_confidence * 0.85,
                explanation="Controlled addition minimizes heat buildup and splashing",
                rule_id="acid_base_incompatibility",
                matched_facts=matched_facts,
                cost="low",
                effort="medium",
                tradeoffs="Requires careful technique and ice bath; safe if done properly"
            )
            
            self.add_recommendation(
                action="Use buffer solutions to minimize pH shock",
                score=final_confidence * 0.75,
                explanation="Buffer systems prevent violent pH changes",
                rule_id="acid_base_incompatibility",
                matched_facts=matched_facts,
                cost="medium",
                effort="low",
                tradeoffs="May alter reaction conditions; excellent safety improvement"
            )
        
        # Oxidizer-Flammable combination
        if 'oxidizer' in chem1_hazards and 'flammable' in chem2_hazards:
            rule_weight = 0.98  # Very high confidence for this critical hazard
            final_confidence = base_confidence * rule_weight
            explanation = "Oxidizer + flammable material can cause rapid combustion or explosion"
            
            self.log_rule_firing("oxidizer_flammable_hazard", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='critical',
                message=f"🚨 CRITICAL: {chem1_data['name']} (oxidizer) with {chem2_data['name']} (flammable) can cause fire/explosion!",
                severity="critical",
                confidence=final_confidence,
                rule_id="oxidizer_flammable_hazard",
                explanation=explanation
            ))
            
            # Alternative solutions
            self.add_recommendation(
                action="Separate oxidizer and flammable - use in different time slots",
                score=final_confidence,
                explanation="Temporal separation completely eliminates contact risk",
                rule_id="oxidizer_flammable_hazard",
                matched_facts=matched_facts,
                cost="low",
                effort="medium",
                tradeoffs="Requires workflow adjustment; very safe"
            )
            
            self.add_recommendation(
                action="Dilute both chemicals to reduce reaction intensity",
                score=final_confidence * 0.70,
                explanation="Lower concentrations reduce heat release if accidental contact occurs",
                rule_id="oxidizer_flammable_hazard",
                matched_facts=matched_facts,
                cost="medium",
                effort="low",
                tradeoffs="May affect reaction kinetics; good risk reduction"
            )

    @Rule(
        AS.chem << Chemical(name=MATCH.name, confidence=MATCH.conf),
        Procedure(operations=MATCH.operations),
        salience=50
    )
    def check_operation_safety(self, chem, name, operations, conf):
        """Check safety for specific operations with confidence and alternatives"""
        chem_data = self.chemical_db.get_chemical_data(name)
        if not chem_data:
            return
        
        hazards = chem_data.get('hazards', [])
        matched_facts = [f"Chemical: {name} (conf: {conf:.2f})", f"Operations: {', '.join(operations)}"]
        
        # Heating flammable materials
        if 'heating' in operations and 'flammable' in hazards:
            rule_weight = 0.90
            final_confidence = conf * rule_weight
            explanation = f"Heating flammable {name} creates fire/explosion risk"
            
            self.log_rule_firing("heating_flammable_check", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='warning',
                message=f"⚠️ WARNING: Heating flammable {chem_data['name']}. Use water bath, no open flames!",
                severity="high",
                confidence=final_confidence,
                rule_id="heating_flammable_check",
                explanation=explanation
            ))
            
            # Alternative solutions
            self.add_recommendation(
                action="Use water bath or oil bath for controlled heating",
                score=final_confidence,
                explanation="Indirect heating eliminates ignition source",
                rule_id="heating_flammable_check",
                matched_facts=matched_facts,
                cost="low",
                effort="low",
                tradeoffs="Best practice for flammable solvents"
            )
            
            self.add_recommendation(
                action="Use heating mantle with temperature controller",
                score=final_confidence * 0.92,
                explanation="Precise temperature control prevents overheating",
                rule_id="heating_flammable_check",
                matched_facts=matched_facts,
                cost="medium",
                effort="low",
                tradeoffs="Requires equipment; excellent control"
            )
            
            self.add_recommendation(
                action="Reduce volume and use lower temperatures",
                score=final_confidence * 0.75,
                explanation="Smaller scale and lower temps reduce fire risk",
                rule_id="heating_flammable_check",
                matched_facts=matched_facts,
                cost="low",
                effort="medium",
                tradeoffs="May affect reaction yield; good safety margin"
            )
        
        # Water-reactive chemicals
        if any(op in ['dilution', 'aqueous_mixing'] for op in operations) and 'water_reactive' in hazards:
            rule_weight = 0.95
            final_confidence = conf * rule_weight
            explanation = f"{name} reacts violently with water"
            
            self.log_rule_firing("water_reactive_check", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='critical',
                message=f"🚨 CRITICAL: {chem_data['name']} is water-reactive! Do not use with water.",
                severity="critical",
                confidence=final_confidence,
                rule_id="water_reactive_check",
                explanation=explanation
            ))
            
            # Alternative solutions
            self.add_recommendation(
                action="Use anhydrous organic solvent (THF, ether, toluene) instead of water",
                score=final_confidence,
                explanation="Non-aqueous solvents eliminate water-reactivity hazard",
                rule_id="water_reactive_check",
                matched_facts=matched_facts,
                cost="medium",
                effort="low",
                tradeoffs="Requires dry conditions; completely safe from water reaction"
            )
            
            self.add_recommendation(
                action="Use controlled quenching procedure with ice-cold water dropwise",
                score=final_confidence * 0.65,
                explanation="Very slow addition with cooling can manage the reaction",
                rule_id="water_reactive_check",
                matched_facts=matched_facts,
                cost="low",
                effort="high",
                tradeoffs="Requires expert technique and full PPE; risky but sometimes necessary"
            )

    @Rule(
        AS.chem << Chemical(name=MATCH.name, confidence=MATCH.conf),
        salience=20
    )
    def recommend_ppe(self, chem, name, conf):
        """Recommend Personal Protective Equipment with confidence"""
        chem_data = self.chemical_db.get_chemical_data(name)
        if not chem_data:
            return
        
        ppe_list = chem_data.get('required_ppe', [])
        if ppe_list:
            rule_weight = 0.95
            final_confidence = conf * rule_weight
            explanation = f"PPE requirements based on known hazards of {name}"
            matched_facts = [f"Chemical: {name} (conf: {conf:.2f})"]
            
            self.log_rule_firing("recommend_ppe", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='ppe',
                message=f"🛡️ Required PPE for {chem_data['name']}: {', '.join(ppe_list)}",
                severity="medium",
                confidence=final_confidence,
                rule_id="recommend_ppe",
                explanation=explanation
            ))
            
            # Add PPE recommendations as actionable items
            self.add_recommendation(
                action=f"Wear {', '.join(ppe_list)} when handling {name}",
                score=final_confidence,
                explanation=f"Standard PPE for {name} based on hazard profile",
                rule_id="recommend_ppe",
                matched_facts=matched_facts,
                cost="low",
                effort="low",
                tradeoffs="Essential safety measure; no significant downsides"
            )

    @Rule(
        AS.chem << Chemical(name=MATCH.name, confidence=MATCH.conf),
        salience=30
    )
    def check_high_risk_chemicals(self, chem, name, conf):
        """Special rules for high-risk chemicals with confidence and alternatives"""
        chem_data = self.chemical_db.get_chemical_data(name)
        if not chem_data:
            return
        
        risk_level = chem_data.get('risk_level', 'medium')
        hazards = chem_data.get('hazards', [])
        matched_facts = [f"Chemical: {name} (conf: {conf:.2f})", f"Risk level: {risk_level}"]
        
        if risk_level == 'extreme':
            rule_weight = 0.98
            final_confidence = conf * rule_weight
            explanation = f"{name} classified as extreme risk requiring special protocols"
            
            self.log_rule_firing("extreme_risk_check", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='critical',
                message=f"☠️ EXTREME RISK: {chem_data['name']} requires special authorization and safety protocols!",
                severity="critical",
                confidence=final_confidence,
                rule_id="extreme_risk_check",
                explanation=explanation
            ))
            
            # Alternative solutions for extreme risk
            self.add_recommendation(
                action=f"Obtain supervisor approval and complete special training for {name}",
                score=final_confidence,
                explanation="Extreme risk chemicals require institutional safety review",
                rule_id="extreme_risk_check",
                matched_facts=matched_facts,
                cost="medium",
                effort="high",
                tradeoffs="Mandatory for compliance; ensures proper oversight"
            )
            
            self.add_recommendation(
                action=f"Explore safer alternative chemicals with similar properties",
                score=final_confidence * 0.85,
                explanation="Substitution with less hazardous alternatives reduces overall risk",
                rule_id="extreme_risk_check",
                matched_facts=matched_facts,
                cost="high",
                effort="high",
                tradeoffs="May require method validation; excellent long-term safety"
            )
        
        if 'toxic' in hazards or 'carcinogen' in hazards:
            rule_weight = 0.93
            final_confidence = conf * rule_weight
            explanation = f"{name} has toxic/carcinogenic properties requiring enhanced protection"
            
            self.log_rule_firing("toxic_carcinogen_check", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='warning',
                message=f"⚠️ TOXIC: {chem_data['name']} must be used in fume hood with double gloves!",
                severity="high",
                confidence=final_confidence,
                rule_id="toxic_carcinogen_check",
                explanation=explanation
            ))
            
            # Alternatives for toxic/carcinogenic chemicals
            self.add_recommendation(
                action="Use in fume hood with double nitrile gloves and full PPE",
                score=final_confidence,
                explanation="Enhanced PPE and containment minimize exposure risk",
                rule_id="toxic_carcinogen_check",
                matched_facts=matched_facts,
                cost="low",
                effort="low",
                tradeoffs="Standard practice for toxic materials; highly effective"
            )
            
            self.add_recommendation(
                action="Use smallest possible quantity and work quickly",
                score=final_confidence * 0.80,
                explanation="Minimizing exposure time and quantity reduces cumulative risk",
                rule_id="toxic_carcinogen_check",
                matched_facts=matched_facts,
                cost="low",
                effort="medium",
                tradeoffs="Requires efficient technique; good risk reduction"
            )

    @Rule(
        AS.chem << Chemical(name=MATCH.name, confidence=MATCH.conf),
        Procedure(operations=MATCH.operations),
        TEST(lambda operations: len(operations) > 0),
        salience=15
    )
    def recommend_handling_procedures(self, chem, name, operations, conf):
        """Recommend specific handling procedures with confidence"""
        chem_data = self.chemical_db.get_chemical_data(name)
        if not chem_data:
            return
        
        handling = chem_data.get('handling', '')
        if handling:
            rule_weight = 0.88
            final_confidence = conf * rule_weight
            explanation = f"Handling guidelines for {name} during {', '.join(operations)}"
            matched_facts = [f"Chemical: {name} (conf: {conf:.2f})", f"Operations: {', '.join(operations)}"]
            
            self.log_rule_firing("recommend_handling", matched_facts, final_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='warning',
                message=f"📝 Handling note for {chem_data['name']}: {handling}",
                severity="medium",
                confidence=final_confidence,
                rule_id="recommend_handling",
                explanation=explanation
            ))

    @Rule(
        AS.procedure << Procedure(chemicals=MATCH.chemicals),
        salience=5
    )
    def provide_first_aid_info(self, procedure, chemicals):
        """Provide first aid information for all chemicals with confidence"""
        first_aid_advice = []
        combined_confidence = 0.90  # Standard confidence for database first aid info
        
        for chem_name in chemicals:
            chem_data = self.chemical_db.get_chemical_data(chem_name)
            if chem_data and chem_data.get('first_aid'):
                first_aid_advice.append(f"{chem_data['name']}: {chem_data['first_aid']}")
        
        if first_aid_advice:
            explanation = f"First aid procedures for {len(first_aid_advice)} chemicals"
            matched_facts = [f"Chemicals: {', '.join(chemicals)}"]
            
            self.log_rule_firing("provide_first_aid", matched_facts, combined_confidence, explanation)
            
            self.declare(SafetyAdvice(
                type='first_aid',
                message="🩹 First Aid Information:\n" + "\n".join(f"  • {advice}" for advice in first_aid_advice),
                severity="low",
                confidence=combined_confidence,
                rule_id="provide_first_aid",
                explanation=explanation
            ))
    
    # ========== ALTERNATIVE RANKING AND MERGING ==========
    
    def merge_and_rank_recommendations(self) -> List[Dict]:
        """Merge duplicate recommendations and rank by score"""
        merged = {}
        
        for rec in self.recommendations:
            key = rec["action"].lower().strip()
            
            if key not in merged:
                merged[key] = rec.copy()
            else:
                # Merge: take max score, combine explanations and rules
                merged[key]["score"] = max(merged[key]["score"], rec["score"])
                merged[key]["confidence"] = merged[key]["score"]
                
                # Combine explanations if different
                if rec["explanation"] not in merged[key]["explanation"]:
                    merged[key]["explanation"] += f" | {rec['explanation']}"
                
                # Merge rule IDs
                for rule_id in rec["rule_ids"]:
                    if rule_id not in merged[key]["rule_ids"]:
                        merged[key]["rule_ids"].append(rule_id)
                
                # Merge matched facts
                for fact in rec["matched_facts"]:
                    if fact not in merged[key]["matched_facts"]:
                        merged[key]["matched_facts"].append(fact)
        
        # Sort by score (descending)
        ranked = sorted(merged.values(), key=lambda x: x["score"], reverse=True)
        return ranked

    def analyze_procedure(self, chemical_names: List[str], operations: List[str] = None, 
                         total_volume: float = 100.0, input_confidence: float = 0.95):
        """Main method to analyze a chemical procedure with confidence tracking"""
        if operations is None:
            operations = []
        
        print(f"🔬 Analyzing procedure with {len(chemical_names)} chemicals...")
        print(f"   Chemicals: {', '.join(chemical_names)}")
        if operations:
            print(f"   Operations: {', '.join(operations)}")
        print(f"   Input confidence: {input_confidence:.2f}")
        print()
        
        # Reset the engine and tracking
        self.reset()
        self.declared_chemicals = {}
        self.recommendations = []
        self.fired_rules_log = []
        self.current_analysis_context = {
            "chemicals": chemical_names,
            "operations": operations,
            "volume": total_volume,
            "input_confidence": input_confidence
        }
        
        # Declare the procedure with confidence
        self.declare(Procedure(
            chemicals=chemical_names,
            operations=operations,
            volume_total=total_volume,
            confidence=input_confidence
        ))
        
        # Declare chemical facts with confidence
        self.declare_chemical_facts(chemical_names, default_confidence=input_confidence)
        
        # Run the rules
        self.run()
        
        # Merge and rank recommendations
        ranked_recommendations = self.merge_and_rank_recommendations()
        
        return self.get_safety_advice(ranked_recommendations)

    def get_safety_advice(self, ranked_recommendations: List[Dict] = None):
        """Get all safety advice organized by category with confidence and explainability"""
        critical_warnings = []
        regular_warnings = []
        ppe_advice = []
        procedural_advice = []
        info_advice = []
        
        for fact_id in self.facts:
            fact = self.facts[fact_id]
            if isinstance(fact, SafetyAdvice):
                advice_item = {
                    "message": fact['message'],
                    "confidence": fact.get('confidence', 0.9),
                    "rule_id": fact.get('rule_id', 'unknown'),
                    "explanation": fact.get('explanation', '')
                }
                
                if fact['severity'] == 'critical':
                    critical_warnings.append(advice_item)
                elif fact['type'] == 'ppe':
                    ppe_advice.append(advice_item)
                elif fact['type'] in ['storage', 'waste', 'first_aid']:
                    procedural_advice.append(advice_item)
                elif fact['type'] == 'chemical_info':
                    info_advice.append(advice_item)
                else:
                    regular_warnings.append(advice_item)
        
        # Sort each category by confidence (descending)
        critical_warnings.sort(key=lambda x: x['confidence'], reverse=True)
        regular_warnings.sort(key=lambda x: x['confidence'], reverse=True)
        ppe_advice.sort(key=lambda x: x['confidence'], reverse=True)
        
        if ranked_recommendations is None:
            ranked_recommendations = []
        
        return {
            'critical': critical_warnings,
            'warnings': regular_warnings,
            'ppe': ppe_advice,
            'procedural': procedural_advice,
            'info': info_advice,
            'recommendations': ranked_recommendations,  # Ranked alternative solutions
            'fired_rules': self.fired_rules_log,  # For explainability
            'context': self.current_analysis_context  # Analysis context
        }