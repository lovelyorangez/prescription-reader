import os
from google.cloud import vision
from dotenv import load_dotenv

# Load environment variables (like the path to our key file)
load_dotenv()

def detect_handwritten_text(image_bytes: bytes) -> str:
    """
    Uses the Google Cloud Vision API to perform handwriting
    detection (OCR) on an image.
    
    Args:
        image_bytes: The raw bytes of the image file.
        
    Returns:
        A string containing all the detected text.
    """
    print("🤖 [OCR] Initializing Google Cloud Vision client...")
    
    # This automatically finds your "gcp_key.json" file
    # because we set the environment variable in our .env file.
    client = vision.ImageAnnotatorClient()

    image = vision.Image(content=image_bytes)

    print("🤖 [OCR] Calling API... Detecting handwritten text...")
    
    # This tells the API to use the "Document Text Detection"
    # feature, which is best for dense, handwritten text.
    response = client.document_text_detection(image=image)
    
    if response.error.message:
        print(f"❌ [OCR] API Error: {response.error.message}")
        return f"Error: {response.error.message}"

    if response.full_text_annotation:
        print("🤖 [OCR] Success! Text detected.")
        return response.full_text_annotation.text
    else:
        print("🤖 [OCR] No text found in image.")
        return "Error: No text found."

# --- This part is just for testing the file ---
if __name__ == "__main__":
    # To test this, add a test image to your project
    # and change "my_test_image.jpg" to its name.
    try:
        with open("my_test_image.jpg", "rb") as f:
            test_bytes = f.read()
        
        detected_text = detect_handwritten_text(test_bytes)
        print("\n--- DETECTED TEXT ---")
        print(detected_text)
        
    except FileNotFoundError:
        print("\nTo test this file, add an image named 'my_test_image.jpg' to your project.")