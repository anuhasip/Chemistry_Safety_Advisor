# langchain_agent.py
from click import Context
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.tools import tool
from langchain.agents.middleware import dynamic_prompt, ModelRequest
from typing import List, Dict, Any
import json
from chemical_database import ChemicalDatabase
from expert_system import ChemistrySafetyAdvisor

class ChemistrySafetyAgent:
    def __init__(self, google_api_key: str, database_path: str):
        self.database = ChemicalDatabase(database_path)
        self.advisor = ChemistrySafetyAdvisor(self.database)
        self.model = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            google_api_key=google_api_key,
            temperature=0.1
        )
        
        # Create tools
        self.tools = [self.analyze_chemical_safety_tool]
        
        # Create agent
        self.agent = self._create_agent()

        global all_chemicals
        all_chemicals = self.database.get_all_chemical_names()

    @tool("analyze_chemical_safety", description=f"""
        Analyze safety risks for chemical procedures. Use this when user mentions specific chemicals or laboratory procedures.
        
        Args:
            chemicals: List of chemical names from this list: 'sulfuric acid', 'hydrochloric acid', 'nitric acid', 'acetic acid', 'phosphoric acid', 'hydrofluoric acid', 'perchloric acid', 'formic acid', 'citric acid', 'tartaric acid', 'oxalic acid', 'trifluoroacetic acid', 'p-toluenesulfonic acid', 'boric acid', 'benzoic acid', 'lactic acid', 'malic acid', 'ascorbic acid', 'sodium hydroxide', 'potassium hydroxide', 'ammonium hydroxide', 'calcium hydroxide', 'magnesium hydroxide', 'barium hydroxide', 'lithium hydroxide', 'sodium carbonate', 'sodium bicarbonate', 'potassium carbonate', 'calcium carbonate', 'triethylamine', 'pyridine', 'ammonia', 'diisopropylethylamine', 'triethanolamine', 'ethylenediamine', 'guanidine carbonate', 'tetramethylammonium hydroxide', 'acetone', 'methanol', 'ethanol', 'isopropanol', 'diethyl ether', 'chloroform', 'hexane', 'toluene', 'dmso', 'acetonitrile', 'ethyl acetate', 'dichloromethane', 'tetrahydrofuran', 'dimethylformamide', 'dioxane', 'heptane', 'carbon tetrachloride', 'benzene', 'xylene', 'cyclohexane', 'petroleum ether', 'dimethyl sulfoxide', 'n-methylpyrrolidone', 'hydrogen peroxide', 'potassium permanganate', 'sodium hypochlorite', 'ammonium nitrate', 'potassium nitrate', 'sodium nitrate', 'potassium chlorate', 'potassium dichromate', 'chromium trioxide', 'potassium persulfate', 'sodium perborate', 'calcium hypochlorite', 'benzoyl peroxide', 'potassium bromate', 'potassium cyanide', 'mercury', 'formaldehyde', 'phenol', 'acrylamide', 'sodium metal', 'potassium metal', 'lithium metal', 'calcium metal', 'magnesium metal', 'aluminum powder', 'white phosphorus', 'red phosphorus', 'potassium superoxide', 'sodium hydride', 'calcium hydride', 'lithium aluminum hydride', 'sodium borohydride', 'grignard reagents', 'butyllithium', 'tert-butyllithium', 'aluminum chloride', 'titanium tetrachloride', 'silicon tetrachloride', 'sodium chloride', 'potassium iodide', 'copper sulfate', 'silver nitrate', 'ammonia gas', 'chlorine gas']
            operations: List of laboratory operations (e.g., ["mixing", "heating"])
            procedure_description: Description of what the user wants to do
        """)
    def analyze_chemical_safety_tool(self, chemicals: List[str], operations: List[str] = None, procedure_description: str = "") -> Dict[str, Any]:
        if operations is None:
            operations = []
            
        try:
            # Run expert system analysis
            safety_advice = self.advisor.analyze_procedure(chemicals, operations)
            
            # Format the response
            result = {
                "procedure": procedure_description,
                "chemicals": chemicals,
                "operations": operations,
                "safety_analysis": safety_advice,
                "has_critical_issues": len(safety_advice['critical']) > 0,
                "total_warnings": len(safety_advice['critical']) + len(safety_advice['warnings'])
            }
            
            return result
            
        except Exception as e:
            print("Error in analyze_chemical_safety_tool: " + str(e))
            return {"error": f"Safety analysis failed: {str(e)}"}
        
    @dynamic_prompt
    def prompt(request: ModelRequest) -> str:
        """Generate system prompt based on user role."""
        chat_history = request.runtime.context.get("chat_history", "user")
        base_prompt = """You are an expert chemistry safety advisor with decades of laboratory experience.

Your role is to:
1. Help users understand chemical safety risks
2. Analyze procedures using the safety analysis tool when chemicals are mentioned
3. Provide clear, educational safety guidance
4. Explain risks in understandable terms
5. Suggest safer alternatives when possible
6. Emphasize proper PPE and procedures

Always be:
- Professional but approachable
- Educational and clear about risks
- Specific about safety recommendations
- Encouraging of safe laboratory practices

When users mention specific chemicals or procedures, ALWAYS use the safety analysis tool to provide accurate, data-driven safety advice.

If no specific chemicals are mentioned or ask for more details.
Always ask for clarification if the user's request is vague or lacks chemical details.
"""

        if chat_history:
            return base_prompt + f"\nCurrent conversation history:\n{chat_history}"

        return base_prompt
    
    def _create_agent(self):
        """Create the LangChain agent"""        
        # Create agent
        agent = create_agent(
            self.model,
            tools=self.tools,
            middleware=[self.prompt],
            context_schema=Context
        )
        
        return agent
    
    def chat(self, message: str, chat_history: List = None) -> str:
        """Process user message with the agent"""
        if chat_history is None:
            chat_history = []
        
        try:
            response = self.agent.invoke({
                "messages": [{"role": "user", "content": message}]
            },
            context={"chat_history": chat_history}
            )

            response_message = response["messages"][-1].content
            # print("Response type: " + str(type(response_message)))
            if type(response_message) == list and response_message[0]["text"]:
                return response_message[0]["text"]

            return response["messages"][-1].content
            
        except Exception as e:
            return f"I encountered an error while analyzing your request: {str(e)}\n\nPlease try rephrasing your question or provide specific chemical names for safety analysis."

    def extract_chemicals_from_message(self, message: str) -> List[str]:
        """Helper method to extract chemicals from natural language"""
        message_lower = message.lower()
        all_chemicals = self.database.get_all_chemical_names()
        
        found_chemicals = []
        for chemical in all_chemicals:
            chem_data = self.database.get_chemical_data(chemical)
            chemical_name = chem_data['name'].lower()
            
            # Check for exact matches or partial matches
            if (chemical_name in message_lower or 
                chemical in message_lower or
                any(word in message_lower for word in chemical_name.split())):
                found_chemicals.append(chemical)
        
        return list(set(found_chemicals))