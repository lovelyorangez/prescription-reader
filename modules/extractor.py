import os
import google.generativeai as genai
from dotenv import load_dotenv
import json
import re

# (Configure API - unchanged)
try:
    genai.configure(api_key=os.environ["GEMINI_API_KEY"])
except KeyError:
    print("❌ [Extractor] ERROR: GEMINI_API_KEY not found in .env file.")
    exit()

generation_config = {
    "temperature": 0.1,
    "top_p": 1,
    "top_k": 1,
    "max_output_tokens": 2048,
}

# (get_json_from_text helper - unchanged)
def get_json_from_text(text: str) -> dict | None:
    match = re.search(r'```(json)?(.*)```', text, re.DOTALL | re.IGNORECASE)
    if match:
        json_str = match.group(2).strip()
    else:
        json_str = text.strip()
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        print(f"❌ [Extractor] Failed to parse JSON from LLM response: {json_str}")
        return None

# (FUNCTION 1: extract_entities_from_text - unchanged)
def extract_entities_from_text(text: str) -> dict:
    print("🤖 [Extractor] (Pass 1) Initializing Gemini model...")
    model = genai.GenerativeModel(
        model_name="models/gemini-pro-latest", 
        generation_config=generation_config,
    )
    prompt = f"""
    You are an expert medical transcriptionist. Extract all medical entities from 
    the following messy, OCR-scanned prescription text.
    The text is full of spelling errors. Do your best to decipher the intended words.
    I only care about two entity types:
    1.  `DIAGNOSIS`: The patient's symptoms or condition (e.g., "fever", "sore throat").
    2.  `MEDICINE`: The name of the prescribed drug (e.g., "Amoxicillin").
    Rules:
    - Extract entities even if they are misspelled.
    - If a diagnosis is not explicitly written, infer it from the symptoms.
    - Return *only* a valid JSON object. Do not add any other text.
    Your response must be in this format:
    ```json
    {{
      "diagnosis": ["list", "of", "diagnoses", "or", "symptoms"],
      "medicines": ["list", "of", "messy", "drug", "names"]
    }}
    ```
    Here is the prescription text:
    ---
    {text}
    ---
    """
    print("🤖 [Extractor] (Pass 1) Calling Gemini API...")
    try:
        response = model.generate_content(prompt)
        parsed_json = get_json_from_text(response.text)
        if parsed_json:
            print("🤖 [Extractor] (Pass 1) Success! Got entities.")
            return parsed_json
        else:
            return {"error": "Failed to parse Pass 1 response.", "raw_response": response.text}
    except Exception as e:
        print(f"❌ [Extractor] (Pass 1) API Error: {e}")
        return {"error": str(e)}

# --- 4. FUNCTION 2: THE (2ND PASS) REASONING ENGINE ---
# --- THIS FUNCTION IS NOW FIXED (REMOVED 'full_text') ---
def reason_about_prescription(
    diagnosis: list, 
    candidates: dict, 
    follow_up_question: str | None = None,
    user_answer: str | None = None
) -> dict:
    """
    (2nd Pass) The "Human Reasoning" step.
    """
    print("🤖 [Extractor] (Pass 2) Initializing Reasoning model...")
    model = genai.GenerativeModel(
        model_name="models/gemini-pro-latest", 
        generation_config=generation_config,
    )
    
    prompt_lines = [
        "You are an expert pharmacist. Your job is to analyze a messy prescription.",
        "A user needs help deciphering the medicines. I will provide a likely diagnosis and a list of spelling candidates for each drug.",
        "Your task is to use all this context to determine the *most likely* correct medicine. You must reason about drug-drug and drug-disease relationships."
    ]
    
    prompt_lines.append(f"\n--- PRESCRIPTION DATA ---")
    prompt_lines.append(f"DIAGNOSIS: {', '.join(diagnosis)}")
    
    prompt_lines.append("\n--- SPELLING CANDIDATES ---")
    prompt_lines.append("Here are the messy names and the top candidates from my spellchecker:")
    for messy_name, candidate_list in candidates.items():
        prompt_lines.append(f"- For '{messy_name}': {candidate_list}")
        
    if follow_up_question and user_answer:
        prompt_lines.append("\n--- USER CLARIFICATION ---")
        prompt_lines.append(f"My first guess was uncertain, so I asked the user: '{follow_up_question}'")
        prompt_lines.append(f"The user answered: '{user_answer}'")
        prompt_lines.append("Use this new information to make your final decision.")

    prompt_lines.append("\n--- YOUR TASK ---")
    prompt_lines.append("Return *only* a valid JSON object in this exact format:")
    prompt_lines.append(
    """
    ```json
    {
      "reasoning": "A brief, step-by-step explanation of how you came to your conclusion, mentioning drug-disease relationships (e.g., 'Diclofenac is for pain, Omeprazole protects the stomach').",
      "deciphered_medicines": [
        {
          "messy_name": "The original messy name",
          "clean_name": "The most likely correct drug name",
          "confidence": "High | Medium | Low"
        }
      ],
      "follow_up_question": "If your confidence for any drug is 'Medium' or 'Low', ask ONE simple question about symptoms to confirm. (e.g., 'Is this for fever or joint pain?'). If confidence is 'High', return null."
    }
    ```
    """
    )

    final_prompt = "\n".join(prompt_lines)
    
    print("🤖 [Extractor] (Pass 2) Calling Gemini API for reasoning...")
    try:
        response = model.generate_content(final_prompt)
        
        # --- NEW, SAFER WAY TO GET TEXT ---
        # We access 'response.parts' directly to avoid the 'response.text' error
        if response.parts:
            response_text = response.parts[0].text
        else:
            # This happens if the model returns nothing (like a safety block)
            print("❌ [Extractor] (Pass 2) API Error: No content returned. Finish Reason:", response.prompt_feedback)
            return {"error": f"API returned no content (Safety Block?). Finish Reason: {response.prompt_feedback}"}
        # --- END NEW LOGIC ---

        parsed_json = get_json_from_text(response_text)
        
        if parsed_json:
            print("🤖 [Extractor] (Pass 2) Success! Got reasoned response.")
            return parsed_json
        else:
            return {"error": "Failed to parse Pass 2 response.", "raw_response": response_text}
    except Exception as e:
        print(f"❌ [Extractor] (Pass 2) API Error: {e}")
        return {"error": str(e)}