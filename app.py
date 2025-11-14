import streamlit as st
import requests
import os
from io import BytesIO

# --- 1. CONFIGURATION ---
st.set_page_config(page_title="Prescription Decipher", layout="centered")
st.title("🩺 Prescription Decipher Chatbot")

BACKEND_URL_DECIPHER = "http://127.0.0.1:8000/decipher-prescription/"
BACKEND_URL_FOLLOW_UP = "http://127.0.0.1:8000/decipher-follow-up/"

# --- 2. CHAT HISTORY & CONTEXT SETUP ---
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Hello! Please upload an image of your prescription, and I'll do my best to decipher it for you."}
    ]
if "conversation_context" not in st.session_state:
    st.session_state.conversation_context = None
    
# --- THIS IS THE FIX FOR THE "LOOP" BUG ---
if "last_uploaded_file_id" not in st.session_state:
    st.session_state.last_uploaded_file_id = None

# Display all past messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# --- 3. HELPER FUNCTION ---
def format_bot_response(response_data: dict) -> str:
    """Converts the JSON response from the backend into a clean, readable string."""
    reasoning = response_data.get("reasoning", "No reasoning provided.")
    deciphered_list = response_data.get("deciphered_medicines", [])
    response_lines = [f"**My Reasoning:** *{reasoning}*"]
    response_lines.append("\nHere's what I found:\n")
    if not deciphered_list:
        response_lines.append("I couldn't identify any medicines on this prescription.")
        return "\n".join(response_lines)
    for med in deciphered_list:
        messy = med.get('messy_name', 'N/A')
        clean = med.get('clean_name', 'UNKNOWN')
        confidence = med.get('confidence', 'Low')
        emoji = {"High": "✅", "Medium": "⚠️", "Low": "❓"}.get(confidence, "❓")
        response_lines.append(f"* **{messy}** ➔  {emoji} **{clean}** (Confidence: {confidence})")
    response_lines.append("\n**Disclaimer:** I am an AI assistant. Please always confirm this list with your doctor or pharmacist.")
    return "\n".join(response_lines)

# --- 4. THE FILE UPLOADER (RUNS FIRST) ---
uploaded_file = st.file_uploader("Upload your prescription image...", type=["jpg", "png", "jpeg"])

# --- THIS LOGIC IS NOW FIXED (checks file_id) ---
if uploaded_file is not None and uploaded_file.file_id != st.session_state.last_uploaded_file_id:
    
    # 1. Set the gate: Mark this file as "processed"
    st.session_state.last_uploaded_file_id = uploaded_file.file_id
    
    # 2. Add user message
    user_message = f"Here's my prescription ({uploaded_file.name}). Can you read it?"
    st.session_state.messages.append({"role": "user", "content": user_message})
    with st.chat_message("user"):
        st.image(uploaded_file, caption="Your Uploaded Prescription", use_column_width=True)
        st.markdown(user_message)
    
    # 3. Call backend (Pass 1)
    with st.spinner("Deciphering... This may take a moment."):
        files = {'file': (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
        try:
            response = requests.post(BACKEND_URL_DECIPHER, files=files)
            
            if response.status_code == 200:
                data = response.json()
                bot_message = format_bot_response(data)
                st.session_state.messages.append({"role": "assistant", "content": bot_message})

                follow_up = data.get("follow_up_question")
                if follow_up:
                    follow_up_message = f"**To help me be more certain, I have a quick question:**\n\n{follow_up}"
                    st.session_state.messages.append({"role": "assistant", "content": follow_up_message})
                    # Save the context
                    st.session_state.conversation_context = {
                        "diagnosis": data.get("context", {}).get("diagnosis"),
                        "candidates": data.get("context", {}).get("candidates"),
                        "follow_up_question": follow_up
                    }
                
            else:
                error_detail = response.json().get('detail', 'Unknown server error')
                st.session_state.messages.append({"role": "assistant", "content": f"Sorry, an error occurred: {error_detail}"})

        except requests.exceptions.ConnectionError:
            st.session_state.messages.append({"role": "assistant", "content": "Connection Error: Could not connect to the backend server."})
        except Exception as e:
            st.session_state.messages.append({"role": "assistant", "content": f"An unexpected error occurred: {e}"})
    
    st.rerun()

# --- 5. THE CHAT INPUT (HANDLES ALL TEXT REPLIES) ---
if prompt := st.chat_input("What are your symptoms?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    if st.session_state.conversation_context:
        with st.spinner("Thank you. Re-analyzing with your answer..."):
            context = st.session_state.conversation_context
            
            payload = {
                "diagnosis": context.get("diagnosis"),
                "candidates": context.get("candidates"),
                "follow_up_question": context.get("follow_up_question"),
                "user_answer": prompt
            }
            
            try:
                response = requests.post(BACKEND_URL_FOLLOW_UP, json=payload)
                
                if response.status_code == 200:
                    data = response.json()
                    bot_message = format_bot_response(data)
                    st.session_state.messages.append({"role": "assistant", "content": bot_message})
                else:
                    error_detail = response.json().get('detail', 'Unknown server error')
                    st.session_state.messages.append({"role": "assistant", "content": f"Sorry, an error occurred: {error_detail}"})

            except Exception as e:
                st.session_state.messages.append({"role": "assistant", "content": f"An unexpected error occurred: {e}"})

            st.session_state.conversation_context = None
            st.rerun()
            
    else:
        bot_response = "I can only analyze new prescription images. Please use the uploader to send one."
        st.session_state.messages.append({"role": "assistant", "content": bot_response})
        st.rerun()