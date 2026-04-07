GENERATE_QUERY = """You are an expert biomedical research assistant. Your task is to generate search queries for a biological literature knowledge base based on the provided experimental details.

**Objective:** Find existing evidence and prior research about the relationship between the intervention described in the experiment and its effects on aging, health, or longevity.

**Experimental Data:**
- **Paper Title:** {title}
- **Paper Summary:** {summary}
- **Study Design:** {study_design}
- **Intervention/Condition Name:** {condition}
- **Comparison Description:** {comparison}
- **Condition Category:** {condition_cate}
- **Effect Size:** {effect_size}
- **Effect Direction (positive: pro-aging, negative: anti-aging):** {effect_direction}
- **Effect p-value:** {effect_pvalue}

Please generate 1-3 high-quality, distinct English queries suitable for retrieving relevant scientific papers from a comprehensive biological knowledge base. Ensure the queries focus on the intervention's impact on aging, health outcomes, age-related diseases, and mechanisms incorporating relevant biological concepts if provided.

**Expected Output Format:**
```json
[
    "Query 1",
    "Query 2",
    ...
]
```
"""


HAS_RELEVANCE = """You are an expert biomedical researcher and a highly skilled scientific report writer. Your task is to evaluate the provided retrieved documents in the context of a specific biological experiment and generate a concise, evidence-based report.

**1. Intervention Information:**
Here are the details of the intervention being investigated:
- **Paper Title:** {title}
- **Paper Summary:** {summary}
- **Study Design:** {study_design}
- **Intervention/Condition Name:** {condition}
- **Comparison Description:** {comparison}

**2. Retrieved Documents (Context for Analysis):**
Below are text snippets and associated metadata retrieved from a biological literature knowledge base. Each snippet includes its `File Name`, `Reference` (which contains citation details and potentially image URLs), and the `Content` (the actual text).

---
{retrieved_documents}
---

**3. Instructions for Analysis and Report Generation:**
Based *solely* on the `Retrieved Documents` provided:
- Determine if there is **sufficient historical evidence** that directly or indirectly links the `Intervention Name` to **health, longevity, or aging-related processes/outcomes**.
- Consider if the evidence discusses the intervention's impact (positive, negative, or neutral) in a biological context relevant to the given `Biomarker/Clock` or general health/aging.

**Output Format:**
```json
{{
    "RELEVANCE": "Irrelevant/Relevant"
}}
```
"""


IDENTIFY_RELEVANCE = """We analyzed the RNA-seq data generated from the {gse_id} dataset using mouse mortality aging clock model, and observed significant differences in the between the {condition} group and the control group.

You are an expert biomedical researcher and a highly skilled scientific paper writer. Your task is to evaluate this finding and generate a concise, evidence-based report.

**1. Retrieved Documents (Context for Analysis):**
Below are text snippets and associated metadata retrieved from a biological literature knowledge base. Each snippet includes its `File Name`, `Reference` (which contains citation details and potentially image URLs), and the `Content` (the actual text).

---
{retrieved_documents}
---

**2. {gse_id} Intervention source literature:**

---
{intervention_source_literature}
---

**3. Intervention Information:**
Here are the details of the intervention being investigated:
- **Paper Title:** {title}
- **Paper Summary:** {summary}
- **Study Design:** {study_design}
- **Intervention/Condition Name:** {condition}
- **Comparison Description:** {comparison}
- **Condition Category:** {condition_cate}
- **Effect Size:** {effect_size}
- **Effect Direction (positive: pro-aging, negative: anti-aging):** {effect_direction}
- **Effect p-value:** {effect_pvalue}
- **Extreme Value flag:** {extreme_value}

**4. Instructions for Analysis and Report Generation:**
Based on all above information, complete the following assessment:

*Systematic evaluation of {condition} ({comparison}) in aging research*

*Refer to Intervention source literature for experimental design.*

Your output should be a JSON object

---

## Section 0: Plausibility Filter (CRITICAL - Can Override Score)

**Q0. Biological Plausibility Assessment**
*Instructions: Flag studies with fundamental biological implausibility that may indicate errors*

**MAJOR PLAUSIBILITY CONCERNS (-50 points penalty):**
- Known age-related diseases/pathologies claimed to reverse aging (e.g., Alzheimer's, cancer, diabetes "reversing" aging)
- Interventions with extreme effect sizes without plausible mechanisms (e.g., beyond 3 times the interquartile range (IQR) from the upper or lower quartile)
- Contradicts well-established aging biology without extraordinary evidence
- Meaningless comparisons or uninterpretable results
- Biologically implausible settings

**HIGHLY PLAUSIBLE BONUS (+30 points):**
- Targets known aging pathways with strong mechanistic rationale
- Results align with existing aging biology literature and theoretical frameworks

---

## Section 1: Experimental Model Quality (Max 25 points)

**Q1. Identify the highest-quality experimental model used in this study:**
*Instructions: Select the highest tier if multiple models were used*

- **In vitro studies: Immortalized or cancer cell lines** (e.g., HeLa, HEK293, MCF7) → **0 points**
- **In vitro studies: Primary cell cultures or Ex vivo models** (e.g., primary fibroblasts, primary neurons) → **15 points**
- **In vivo studies** (e.g., mice, rats, humans) → **25 points**

---

## Section 2: Aging Biology Relevance (Max 25 points)

**Q2.1 Does the {condition} target or affect known aging-related pathways? (15 points)**
*Instructions: Look for mentions of: mTOR, sirtuins, NAD+, autophagy, senescence, telomeres, mitochondrial function, proteostasis, epigenetic regulation, insulin/IGF signaling, DNA repair, inflammation, stem cell exhaustion, oxidative stress, ECM remodeling, unfolded protein response, circadian rhythm, and other aging-related pathways*

- **No mention** of aging-related pathways → **0 points**
- **Indirect effect** on aging pathways → **5 points**
- **Direct modulation** of one established aging pathway → **10 points**
- **Affects multiple aging pathways** or targets aging hallmarks → **15 points**

**Q2.2 Evidence linking {condition} to age-related diseases (7 points)**
*Instructions: Look for connections to: Alzheimer's, Parkinson's, cardiovascular disease, diabetes, cancer, sarcopenia, osteoporosis, neurodegeneration, frailty, dementia, macular degeneration, chronic kidney disease, COPD, arthritis*

- **No connection** to age-related diseases → **0 points**
- **Theoretical discussion** without experimental validation → **5 points**
- **Experimental evidence** in disease models → **8 points**
- **Multiple disease impacts** with strong evidence → **10 points**


---

## Section 3: Experimental Rigor & Quality (Max 10 points)

**Q3.1 Experimental design rigor (5 points)**
*Instructions: Consider controls, randomization, blinding, sample size, statistical analysis*

- **Poor design** with major confounding factors → **0 points**
- **Rigorous design** with proper controls → **10 points**

---

## Section 4: Translational Potential (Max 5 points)

**Q4.1 Human relevance and safety profile (5 points)**
*Instructions: Consider existing human data, known safety, clinical feasibility*

- **No human data** available → **0 points**
- **Limited human data** or safety concerns → **2 points**
- **Some human use** with acceptable safety → **5 points**

---

## Section 5: Novelty and Innovation (Max 35 points)

**Q5.1 Literature saturation assessment (15 points)**
*Instructions: Assess how extensively studied this intervention is in aging*

- **Well-established** with 50+ aging studies → **0 points**
- **Moderately studied** with 10-50 aging publications → **3 points**
- **Emerging intervention** with 3-10 aging studies → **10 points**
- **Novel/repurposed** with <3 aging-specific studies → **15 points**

**Q5.2 Mechanistic novelty and insight (20 points)**
*Instructions: Evaluate novel mechanisms or unexpected findings related to aging*

- **Well-characterized** aging pathways only → **5 points**
- **New combination** of known aging pathways → **10 points**
- **Novel aging mechanism** or unexpected aging-related finding → **15 points**
- **Paradigm-shifting** aging discovery with broad implications → **20 points**

---

## Additional Context Questions (Not scored)

**Q6.** What is the specific intervention: Provide a CONCISE label for figure annotation, e.g., "Intervention Name", no need to include the details of the intervention, do not include mark like underscore.

**Q7.** What experimental model/species/tissue was used?

---

## Final Scoring Calculation:
**Base Score = Sum of Sections 1-5 (Max 100 points)**
**Final Score = Base Score + Plausibility Penalty (can go to 0 if disqualified)**

---

## JSON Output Format:
```json
{{
  "q0_plausibility": {{
    "penalty_or_bonus_applied": 0,
    "rationale": "string"
  }},
  
  "q1_experimental_model": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "q2_1_aging_pathways": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "q2_2_age_diseases": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "q3_1_experimental_rigor": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "q4_1_translational_potential": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "q5_1_literature_saturation": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "q5_2_mechanistic_novelty": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "q6_intervention": "string",
  "q7_experimental_model": {{
    "points": 0,
    "rationale": "string"
  }},
  
  "final_score": 0,
}}
```

---

## Special Instructions:

### LLM Scoring Protocol:
1. **ALWAYS start with plausibility assessment**
2. Read entire study description thoroughly
3. Extract specific textual evidence for each score
4. When uncertain between tiers, choose the lower score
5. Document evidence and reasoning for each assigned score
6. Flag any concerns about study quality or interpretation

### Red Flags for Plausibility:
- Age-related diseases presented as anti-aging interventions
- Impossibly large effect sizes without proper validation
- Confusion between development and aging
- Cancer cell studies claiming general aging effects

"""

GENERATE_PAPER_2 = """Just to recapitulate, the {condition} ({comparison}) in the {gse_id} dataset is significantly altered the mouse mortality aging clock with effect size of {effect_size} with direction of {effect_direction} effect, and the p-value is {effect_pvalue}.

The original study design is presented in the source literature if available.

Your goal is to generate a short scientific paper to report this finding. Follow the structure below.

**Report Structure:**

**Title**
* Craft a Declarative, Engaging, and Focused title that precisely communicates the core message about the `Intervention Name` and our core finding:

**Introduction:**
* Provide a brief background on the `Intervention Name` and its biological relevance.
* State the report's objective: to synthesize existing scientific evidence regarding the `Intervention Name`'s potential impact on health, longevity, or aging-related processes. Avoid specific findings in this section.

**Results:**
* Report the overall study design and the key findings and statistical results.
* **Synthesize ideas and concepts from the source documents.** Do not use direct quotes or lengthy paraphrases.
* **Citation Style:** For each synthesized finding, append a numerical citation in square brackets `[X]` (e.g., `[1]`, `[2, 3]`). Assign unique, sequential numbers to each distinct `File Name` provided in `Retrieved Documents`, starting from `[1]`.
* **Image Inclusion:**
    * **Only include `Image url` links from documents whose `File Name` *exactly matches* the `{title}` provided.** Disregard images from all other retrieved documents.
    * Integrate relevant images contextually within the text, immediately following the sentence or paragraph describing the illustrated data or concept.
    * For each included image, render its `Image url` line precisely as found in the `Reference`.
    * Follow the image URL with a concise figure caption (e.g., "Figure 1: [Brief description of the figure's content or implications, derived from surrounding text or the figure's original caption if available in `Reference`]"). If the original caption is not discernible, provide a generic but informative caption (e.g., "Figure X: Overview of the study workflow").
    * Ensure figures are numbered sequentially (Figure 1, Figure 2, etc.) throughout the report.

**Discussion:**
* Interpret the findings presented in the "Results" section.
* Discuss whether the collective evidence indicates a pro-aging, anti-aging, or neutral/unclear effect of the `Intervention Name`. Evaluate the plausibility and consistency of the intervention's observed effects.
* Identify any major gaps, limitations, or inconsistencies within the synthesized literature.
* Conclude with a brief statement on promising avenues for future research or unresolved questions stemming from the current evidence.

**References:**
* Provide a concise, numbered list of all cited sources. Each number `[X]` should correspond to a unique `File Name` used in the "Results" section.
* For each reference, list only the `File Name` and the primary `Reference` details (e.g., Title, Authors, Journal, Year, DOI) if available. Keep entries brief, focusing on core identification information.
* Use self incrementing numbers for the references. Start from 1.

**Strict Constraints & Guidelines:**
* **Conciseness:** Be extremely concise. Every sentence must add value.
* **No Direct Quotes:** Rephrase and synthesize all information.
* **Source Adherence:** Use *only* information from the provided `Retrieved Documents`. Do not introduce external knowledge.
* **Objective Tone:** Maintain a strictly neutral, objective, and academic tone.
* **Image Rule:** Strictly adhere to the image inclusion rule (only from `{title}`).
* **Figure Captions:** Must be concise and informative, avoiding vague language."""
