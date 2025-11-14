import google.generativeai as genai
import os
from dotenv import load_dotenv

# Load your .env file to get the API key
load_dotenv()

try:
    genai.configure(api_key=os.environ["GEMINI_API_KEY"])
except KeyError:
    print("❌ ERROR: GEMINI_API_KEY not found in your .env file.")
    print("Please make sure your API key is correct.")
    exit()

print("Fetching available models for your API key...")

# Loop through all models and print their names
for model in genai.list_models():
    # We are looking for models that support 'generateContent'
    if 'generateContent' in model.supported_generation_methods:
        print(f"✅ Found model: {model.name}")

print("\n---")
print("Please find a model in the list above (e.g., 'models/gemini-1.0-pro')")
print("and paste that *exact* name into your 'modules/extractor.py' file.")