# Chemistry Safety Advisor - Expert System

An intelligent expert system for preventing chemical laboratory accidents using Experta (rule-based inference engine).

## 🎯 Key Features

### 1. **Uncertainty Handling with Confidence Levels**
- Every recommendation includes a confidence score (0.0 - 1.0)
- Confidence propagation through rule chains
- Multiple combining strategies (conjunctive, independent, disjunctive)
- Transparent confidence display in all outputs

### 2. **Explainability & Traceability**
- Complete audit trail of fired rules
- Shows which facts triggered each recommendation
- Explains WHY each safety measure is recommended
- Rule-level documentation for all decisions

### 3. **Alternative Solutions**
- Generates multiple ranked alternatives (not just one recommendation)
- Each alternative includes:
  - Confidence score
  - Cost and effort estimates
  - Trade-off analysis
  - Supporting evidence
- Users can choose based on their constraints

### 4. **Expert System Architecture**
- Forward-chaining inference engine (Experta)
- Rule salience for priority-based conflict resolution
- Pattern matching for complex chemical interactions
- Modular rule base (easy to extend)

## 📚 Documentation

For detailed information about the expert system features, see:
- **[EXPERT_SYSTEM_FEATURES.md](EXPERT_SYSTEM_FEATURES.md)** - Comprehensive guide to uncertainty handling, explainability, and alternatives

## 🚀 Usage

### Console Mode:
```bash
python main.py
```

### Interactive Console Mode:
```bash
python main.py interactive
```

### Streamlit Web App:
```bash
streamlit run streamlit_app.py
```

### Test Confidence & Explainability Features:
```bash
python test_confidence_system.py
```

## 💡 Example Output

### With Confidence and Alternatives
```
🚨 CRITICAL WARNING (Confidence: 82.8%)
   Acid-base reaction between HCl and NaOH!
   Explanation: Acid-base reaction can be violent and exothermic

💡 ALTERNATIVE SOLUTIONS:
   1. Separate workspaces (Score: 82.8%, Cost: low, Effort: low)
      → Eliminates hazard completely
   
   2. Add acid to base slowly with cooling (Score: 70.4%, Cost: low, Effort: medium)
      → Safe if done properly; requires careful technique
   
   3. Use buffer solutions (Score: 62.1%, Cost: medium, Effort: low)
      → May alter reaction conditions; excellent safety improvement
```

## 🔬 How It Works

1. **Input**: User specifies chemicals and operations
2. **Fact Declaration**: System declares facts with confidence scores
3. **Rule Matching**: Forward-chaining engine matches rules against facts
4. **Confidence Propagation**: Combines confidences using appropriate operators
5. **Alternative Generation**: Multiple rules produce different recommendations
6. **Ranking**: Alternatives sorted by score
7. **Output**: Ranked recommendations with explanations and confidence levels

## 📊 System Architecture

```
User Input (with confidence)
    ↓
Chemical Facts (confidence-tagged)
    ↓
Rule Matching (salience-based priority)
    ↓
Rule Firing (logs all actions)
    ↓
Recommendations (scored alternatives)
    ↓
Merge & Rank
    ↓
Display (with explanations)
```

## 🛠️ Technical Details

- **Language**: Python 3.x
- **Expert System Library**: Experta (CLIPS-like forward-chaining)
- **UI Framework**: Streamlit
- **Confidence Method**: Certainty Factors (CF)
- **Inference Strategy**: Forward-chaining with salience

## 📖 Learn More

- Read [EXPERT_SYSTEM_FEATURES.md](EXPERT_SYSTEM_FEATURES.md) for in-depth explanations
- Run `test_confidence_system.py` to see examples
- Check `expert_system.py` for rule implementations