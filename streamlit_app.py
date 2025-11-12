# streamlit_app.py
import streamlit as st
import pandas as pd
from chemical_database import ChemicalDatabase
from expert_system import ChemistrySafetyAdvisor
from agent import ChemistrySafetyAgent
import os
from dotenv import load_dotenv
# Load environment variables from .env file
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Chemistry Safety Advisor",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'advisor' not in st.session_state:
    st.session_state.advisor = None
if 'database' not in st.session_state:
    st.session_state.database = None

def initialize_system():
    """Initialize the expert system and database"""
    try:
        st.session_state.database = ChemicalDatabase('chemical_database.json')
        st.session_state.advisor = ChemistrySafetyAdvisor(st.session_state.database)
        return True
    except Exception as e:
        st.error(f"Error initializing system: {e}")
        return False
    
def initialize_agent():
    """Initialize the chemistry safety agent"""
    if 'agent' not in st.session_state:
        google_api_key = os.getenv("GOOGLE_API_KEY")
        if not google_api_key:
            st.error("Please set GOOGLE_API_KEY environment variable")
            return None
        
        try:
            st.session_state.agent = ChemistrySafetyAgent(
                google_api_key=google_api_key,
                database_path='chemical_database.json'
            )
        except Exception as e:
            st.error(f"Failed to initialize agent: {e}")
            return None
    
    return st.session_state.agent

def main():
    st.title("🧪 Chemistry Safety Advisor")
    st.markdown("### AI-Powered Laboratory Safety Expert System")
    
    # Initialize system
    if not st.session_state.database:
        if not initialize_system():
            return
    
    # Sidebar
    st.sidebar.title("Navigation")
    app_mode = st.sidebar.selectbox(
        "Choose Mode",
        ["Safety Analysis", "ChatBot", "Chemical Database", "About"]
    )
    
    if app_mode == "Safety Analysis":
        show_safety_analysis()
    elif app_mode == "ChatBot":
        show_chatbot()
    elif app_mode == "Chemical Database":
        show_chemical_database()
    else:
        show_about()

def show_safety_analysis():
    st.header("🔬 Procedure Safety Analysis")
    
    # Chemical selection
    st.subheader("1. Select Chemicals")
    
    all_chemicals = st.session_state.database.get_all_chemical_names()
    chemical_categories = st.session_state.database.get_chemical_categories()
    print(all_chemicals)
    
    # Chemical selection options
    col1, col2 = st.columns([2, 1])
    
    with col1:
        selected_chemicals = st.multiselect(
            "Choose chemicals for your procedure:",
            options=all_chemicals,
            help="Select all chemicals you plan to use"
        )
    
    with col2:
        # Quick selection by category
        category = st.selectbox(
            "Quick add by category:",
            ["Select category"] + list(chemical_categories.keys())
        )
        if category != "Select category":
            chemicals_in_category = chemical_categories[category]
            for chem in chemicals_in_category:
                if chem not in selected_chemicals:
                    if st.button(f"Add {chem}", key=f"add_{chem}"):
                        selected_chemicals.append(chem)
                        st.rerun()
    
    # Operations selection
    st.subheader("2. Select Operations")
    
    operations = st.multiselect(
        "Choose laboratory operations:",
        [
            "mixing", "heating", "stirring", "distillation", "reflux", 
            "filtration", "extraction", "centrifugation", "grinding", 
            "weighing", "dilution", "evaporation", "crystallization"
        ],
        help="Select all operations you plan to perform"
    )
        
    # Analyze button
    if st.button("🔍 Analyze Safety", type="primary", use_container_width=True):
        if not selected_chemicals:
            st.warning("⚠️ Please select at least one chemical")
            return
        
        # Show loading
        with st.spinner("Analyzing safety risks..."):
            # Run expert system analysis
            advice = st.session_state.advisor.analyze_procedure(
                chemical_names=selected_chemicals,
                operations=operations,
                total_volume=100.0
            )
        
        # Display results
        display_safety_results(advice, selected_chemicals, operations)

def display_safety_results(advice, chemicals, operations):
    st.header("📊 Safety Analysis Results")
    
    # Summary with confidence
    total_warnings = len(advice.get('critical', [])) + len(advice.get('warnings', []))
    total_recommendations = len(advice.get('recommendations', []))
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Safety Concerns", total_warnings)
    with col2:
        st.metric("Alternative Solutions", total_recommendations)
    with col3:
        avg_confidence = 0.0
        if advice.get('critical') or advice.get('warnings'):
            all_advices = advice.get('critical', []) + advice.get('warnings', [])
            if all_advices:
                avg_confidence = sum(a.get('confidence', 0.9) for a in all_advices) / len(all_advices)
        st.metric("Avg Confidence", f"{avg_confidence:.1%}")
    
    st.markdown("---")
    
    # Critical warnings with confidence and explanations
    if advice.get('critical'):
        st.error("## 🚨 CRITICAL WARNINGS")
        for i, warning in enumerate(advice['critical']):
            with st.expander(f"⚠️ Critical Warning {i+1} (Confidence: {warning.get('confidence', 0.9):.1%})", expanded=True):
                st.error(warning.get('message', warning))
                st.caption(f"**Explanation:** {warning.get('explanation', 'Based on chemical hazard data')}")
                st.caption(f"**Rule ID:** `{warning.get('rule_id', 'unknown')}`")
        st.markdown("---")
    
    # Alternative Recommendations (NEW)
    if advice.get('recommendations'):
        st.success("## 💡 RECOMMENDED ALTERNATIVE SOLUTIONS")
        st.markdown("These are ranked alternative approaches to mitigate the identified hazards:")
        
        for i, rec in enumerate(advice['recommendations'][:10]):  # Show top 10
            score = rec.get('score', 0.5)
            
            # Color code by score
            if score >= 0.85:
                badge_color = "🟢"
            elif score >= 0.70:
                badge_color = "🟡"
            else:
                badge_color = "🟠"
            
            with st.expander(f"{badge_color} Solution {i+1}: {rec['action']} (Score: {score:.1%})", expanded=(i < 3)):
                col_a, col_b, col_c = st.columns([2, 1, 1])
                with col_a:
                    st.write(f"**Action:** {rec['action']}")
                with col_b:
                    st.write(f"**Cost:** {rec.get('cost', 'medium').title()}")
                with col_c:
                    st.write(f"**Effort:** {rec.get('effort', 'medium').title()}")
                
                st.write(f"**Explanation:** {rec.get('explanation', 'No explanation available')}")
                
                if rec.get('tradeoffs'):
                    st.info(f"**Trade-offs:** {rec['tradeoffs']}")
                
                # Explainability: Show which rules contributed
                if rec.get('rule_ids'):
                    st.caption(f"**Generated by rules:** {', '.join(f'`{r}`' for r in rec['rule_ids'])}")
                
                # Show matched facts
                if rec.get('matched_facts'):
                    with st.expander("🔍 Show evidence (matched facts)"):
                        for fact in rec['matched_facts']:
                            st.code(fact, language="text")
        
        st.markdown("---")
    
    # Regular warnings with confidence
    if advice.get('warnings'):
        st.warning("## ⚠️ WARNINGS")
        for i, warning in enumerate(advice['warnings']):
            with st.expander(f"Warning {i+1} (Confidence: {warning.get('confidence', 0.9):.1%})"):
                st.warning(warning.get('message', warning))
                st.caption(f"**Explanation:** {warning.get('explanation', 'Based on safety protocols')}")
                st.caption(f"**Rule ID:** `{warning.get('rule_id', 'unknown')}`")
        st.markdown("---")
    
    # PPE recommendations with confidence
    if advice.get('ppe'):
        st.info("## 🛡️ PERSONAL PROTECTIVE EQUIPMENT")
        for i, ppe in enumerate(advice['ppe']):
            with st.expander(f"PPE Requirement {i+1} (Confidence: {ppe.get('confidence', 0.9):.1%})"):
                st.info(ppe.get('message', ppe))
                st.caption(f"**Explanation:** {ppe.get('explanation', 'Standard PPE for this chemical')}")
        st.markdown("---")
    
    # Procedural advice
    if advice.get('procedural'):
        st.info("## 📋 PROCEDURAL ADVICE")
        for i, proc in enumerate(advice['procedural']):
            msg = proc.get('message', proc) if isinstance(proc, dict) else proc
            st.info(f"• {msg}")
        st.markdown("---")
    
    # Explainability Section (NEW)
    if advice.get('fired_rules'):
        with st.expander("🔍 Explainability: View Fired Rules Log"):
            st.markdown("**This shows which rules were triggered during the analysis:**")
            for i, log_entry in enumerate(advice['fired_rules']):
                st.markdown(f"**{i+1}. Rule:** `{log_entry.get('rule', 'unknown')}`")
                st.markdown(f"   - **Confidence:** {log_entry.get('confidence', 0.0):.2%}")
                st.markdown(f"   - **Explanation:** {log_entry.get('explanation', 'N/A')}")
                if log_entry.get('matched_facts'):
                    st.markdown(f"   - **Matched Facts:**")
                    for fact in log_entry['matched_facts']:
                        st.code(fact, language="text")
                st.markdown("---")
    
    # Chemical information
    if advice.get('info'):
        with st.expander("ℹ️ CHEMICAL INFORMATION"):
            for info in advice['info']:
                msg = info.get('message', info) if isinstance(info, dict) else info
                st.info(f"• {msg}")
    
    # Show overall context
    if advice.get('context'):
        with st.expander("📋 Analysis Context"):
            ctx = advice['context']
            st.json(ctx)

    
def show_chatbot():
    agent = initialize_agent()
    if not agent:
        return
    
    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "Hello! I'm your chemistry safety advisor. Tell me what chemicals you're working with or what procedure you're planning, and I'll help you stay safe! 🧪🔬"}
        ]
    
    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Describe your chemical procedure..."):
        # Add user message to chat history
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Generate response
        with st.chat_message("assistant"):
            with st.spinner("Analyzing safety..."):
                response = agent.chat(prompt, st.session_state.messages)
                st.markdown(response)
        
        # Add assistant response to chat history
        st.session_state.messages.append({"role": "assistant", "content": response})

def show_chemical_database():
    st.header("📚 Chemical Database")
    
    # Search and filter
    col1, col2 = st.columns([2, 1])
    
    with col1:
        search_query = st.text_input("🔍 Search chemicals:")
    
    with col2:
        category_filter = st.selectbox(
            "Filter by category:",
            ["All categories"] + list(st.session_state.database.get_chemical_categories().keys())
        )
    
    # Display chemicals
    if search_query:
        chemicals = st.session_state.database.search_chemicals(search_query)
    elif category_filter != "All categories":
        chemicals = st.session_state.database.get_chemical_categories()[category_filter]
    else:
        chemicals = st.session_state.database.get_all_chemical_names()
    
    st.subheader(f"Found {len(chemicals)} chemicals")
    
    # Display in a nice format
    for chem_name in chemicals:
        chem_data = st.session_state.database.get_chemical_data(chem_name)
        if chem_data:
            with st.expander(f"🧪 {chem_data['name']} ({chem_data.get('cas', 'No CAS')})"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write("**Hazards:**")
                    hazards = chem_data.get('hazards', [])
                    for hazard in hazards:
                        st.write(f"• {hazard}")
                    
                    st.write("**Incompatibilities:**")
                    incompatibilities = chem_data.get('incompatibilities', [])
                    for inc in incompatibilities[:5]:  # Show first 5
                        st.write(f"• {inc}")
                
                with col2:
                    st.write("**Required PPE:**")
                    ppe = chem_data.get('required_ppe', [])
                    for item in ppe:
                        st.write(f"• {item}")
                    
                    st.write("**Risk Level:**")
                    risk_level = chem_data.get('risk_level', 'unknown')
                    risk_color = {
                        'low': 'green',
                        'medium': 'orange', 
                        'high': 'red',
                        'extreme': 'darkred'
                    }.get(risk_level, 'gray')
                    
                    st.markdown(f"<span style='color: {risk_color}; font-weight: bold'>{risk_level.upper()}</span>", 
                               unsafe_allow_html=True)

def show_about():
    st.header("About Chemistry Safety Advisor")
    
    st.markdown("""
    ## 🧪 Chemistry Safety Advisor
    
    An AI-powered expert system designed to help laboratory personnel 
    identify chemical hazards and ensure safe laboratory practices.
    
    ### Features:
    - **Chemical Compatibility Analysis**: Detects dangerous chemical combinations
    - **PPE Recommendations**: Suggests appropriate personal protective equipment
    - **Procedure Safety**: Analyzes safety risks for specific laboratory operations
    - **Comprehensive Database**: Contains safety data for 35+ common laboratory chemicals
    
    ### How it works:
    1. Select chemicals from the database
    2. Choose laboratory operations
    3. Get instant safety analysis and recommendations
    
    ### Technology:
    - Built with **Experta** rule engine
    - **Streamlit** web interface
    - Comprehensive chemical safety database
    
    ### Safety Note:
    This tool provides guidance but does not replace professional safety training 
    or institutional safety protocols. Always follow your laboratory's specific 
    safety guidelines.
    """)

if __name__ == "__main__":
    main()