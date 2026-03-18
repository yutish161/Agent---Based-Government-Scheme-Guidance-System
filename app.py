import streamlit as st
import requests
import json

API_URL = "http://127.0.0.1:8000/chat"

st.set_page_config(page_title="Scheme Guidance Chatbot", page_icon="🏛️")

st.title("🏛️ Government Scheme Guidance Chatbot")

# Chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User input
user_input = st.chat_input("Describe your situation (e.g., farmer in Rajasthan)...")

if user_input:
    # Show user
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Call API
    try:
        resp = requests.post(API_URL, json={"message": user_input}, timeout=60)
        data = resp.json()
    except Exception as e:
        data = {"type": "error", "message": "API not reachable"}

    # Handle responses
    if data["type"] == "clarification":
        reply = data["message"]

    elif data["type"] == "no_result":
        reply = data["message"]

    elif data["type"] == "result":

        def format_scheme(s):
            return f"""
### {s['scheme_name']}

**About:**  
{s['about_scheme']}

**Eligibility:**  
{s['eligibility_criteria']}

**Benefits:**  
{s['benefits_of_scheme']}

**How to Apply:**  
{s['steps_to_avail']}

🔗 [Official Link]({s['source_url']})
"""

        text = ""

        if data["primary"]:
            text += "## 🎯 Best Matching Schemes\n"
            for s in data["primary"]:
                text += format_scheme(s)

        if data["secondary"]:
            text += "\n## 👍 Other Eligible Schemes\n"
            for s in data["secondary"]:
                text += format_scheme(s)

        reply = text

    else:
        reply = "Something went wrong."

    # Show agent
    st.session_state.messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)