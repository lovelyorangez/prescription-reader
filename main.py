import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import time

from modules.ocr import detect_handwritten_text
from modules.extractor import extract_entities_from_text, reason_about_prescription
from modules.brain import get_drug_candidates

# --- 2. Define Request Models ---
# --- THIS IS NOW FIXED (REMOVED 'full_text') ---
class FollowUpRequest(BaseModel):
    diagnosis: list
    candidates: dict
    follow_up_question: str
    user_answer: str

# --- 3. Initialize the FastAPI App ---
app = FastAPI(
    title="Prescription Decipher API",
    description="An API to read, extract, and reason about handwritten prescriptions."
)

# --- 4. Add CORS Middleware (unchanged) ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"],
)

# --- 5. ENDPOINT 1: The Main Image Upload ---
@app.post("/decipher-prescription/")
async def decipher_prescription_endpoint(file: UploadFile = File(...)):
    try:
        start_time = time.time()
        
        image_bytes = await file.read()
        
        # --- STAGE 1: "EYES" ---
        print("--- STAGE 1: Running OCR ---")
        messy_text = detect_handwritten_text(image_bytes)
        if "Error:" in messy_text:
            raise HTTPException(status_code=400, detail=f"OCR Error: {messy_text}")
        
        # --- STAGE 2: "EXTRACTOR" (Pass 1) ---
        print("--- STAGE 2: Running Extractor (LLM Pass 1) ---")
        entities = extract_entities_from_text(messy_text)
        if "error" in entities:
            raise HTTPException(status_code=500, detail=f"Extractor Error: {entities['error']}")
        
        messy_medicines = entities.get("medicines", [])
        diagnosis = entities.get("diagnosis", [])
        
        # --- STAGE 3: "BRAIN" (Spellchecker) ---
        print("--- STAGE 3: Running Brain (Spellchecker) ---")
        candidates_dict = get_drug_candidates(messy_medicines)
        
        # --- STAGE 4: "REASONING ENGINE" (LLM Pass 2) ---
        print("--- STAGE 4: Running Reasoning (LLM Pass 2) ---")
        
        # --- THIS IS NOW FIXED (REMOVED 'full_text') ---
        final_decision = reason_about_prescription(
            diagnosis=diagnosis,
            candidates=candidates_dict
        )
        
        # Check if the reasoning engine itself had an error
        if "error" in final_decision:
             raise HTTPException(status_code=500, detail=f"Reasoning Error: {final_decision['error']}")
        
        end_time = time.time()
        print(f"--- Pipeline Complete in {end_time - start_time:.2f} seconds ---")
        
        # Add all context to the final response for the frontend
        final_decision["context"] = {
            "messy_text": messy_text,  # Send the text for the *next* request
            "diagnosis": diagnosis,
            "candidates": candidates_dict
        }
        
        return final_decision
        
    except Exception as e:
        print(f"❌ [Main] An unhandled error occurred: {e}")
        raise HTTPException(status_code=500, detail=f"An internal server error occurred: {str(e)}")

# --- 6. ENDPOINT 2: The Conversational Follow-up ---
@app.post("/decipher-follow-up/")
async def decipher_follow_up_endpoint(request: FollowUpRequest):
    try:
        print("--- STAGE 5: Running Follow-up Reasoning ---")
        
        # --- THIS IS NOW FIXED (REMOVED 'full_text') ---
        final_decision = reason_about_prescription(
            diagnosis=request.diagnosis,
            candidates=request.candidates,
            follow_up_question=request.follow_up_question,
            user_answer=request.user_answer
        )
        
        if "error" in final_decision:
             raise HTTPException(status_code=500, detail=f"Reasoning Error: {final_decision['error']}")
        
        print("--- Follow-up Complete ---")
        return final_decision

    except Exception as e:
        print(f"❌ [Main] An unhandled error occurred in follow-up: {e}")
        raise HTTPException(status_code=500, detail=f"An internal server error occurred: {str(e)}")

# --- 7. Run the Server ---
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)