import streamlit as st
import requests
import time

API_URL = "http://localhost:8000"  # Base URL for the FastAPI service

st.set_page_config(page_title="Deep Research Agent", layout="wide")
st.title("🔎 Deep Research Agent")

# Input for the user's query
query_input = st.text_input("Enter your research question:", "")
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "awaiting_clarification" not in st.session_state:
    st.session_state.awaiting_clarification = False

if st.button("Start Research") and query_input:
    # Start a new research session
    try:
        resp = requests.post(f"{API_URL}/research", params={"query": query_input})
        resp.raise_for_status()
        data = resp.json()
        st.session_state.session_id = data["session_id"]
        st.session_state.awaiting_clarification = False
    except Exception as e:
        st.error(f"Failed to start research: {e}")
        st.stop()
    # Clear any previous logs display
    st.session_state.logs = ""

# If we have an active session, stream the logs
if st.session_state.session_id:
    session_id = st.session_state.session_id
    logs_placeholder = st.empty()  # placeholder for logs text
    logs_text = ""

    # Stream logs from the API
    try:
        stream_resp = requests.get(f"{API_URL}/stream/{session_id}", stream=True)
        for line in stream_resp.iter_lines():
            if line:
                decoded = line.decode("utf-8")
                # Check for end-of-stream marker
                if decoded.strip() == "[END_OF_STREAM]":
                    break
                # If a clarification question is found in logs:
                if decoded.strip().startswith("🤔 **Clarification needed:**"):
                    st.session_state.awaiting_clarification = True
                    clarification_q = decoded.split("**Clarification needed:**")[-1].strip()
                    st.session_state.clarification_question = clarification_q
                logs_text += decoded + "\n"
                logs_placeholder.markdown(logs_text)
        stream_resp.close()
    except Exception as e:
        st.error(f"Error streaming logs: {e}")

    # If the agent asked for clarification and is waiting for user input:
    if st.session_state.awaiting_clarification:
        st.warning("The agent needs more information:")
        st.write(f"**{st.session_state.clarification_question}**")
        user_answer = st.text_input("Your answer to clarify the query:")
        if st.button("Submit Clarification") and user_answer:
            # Resume the research with user's clarification
            try:
                resp = requests.post(
                    f"{API_URL}/research", 
                    params={
                        "query": query_input, 
                        "clarification_answer": user_answer, 
                        "session_id": session_id
                    }
                )
                resp.raise_for_status()
                st.session_state.awaiting_clarification = False
                # Stream the remaining logs after clarification
                logs_text += f"➡️ *User clarified:* {user_answer}\n"
                logs_placeholder.markdown(logs_text)
                # Re-open the stream to get further logs
                stream_resp = requests.get(f"{API_URL}/stream/{session_id}", stream=True)
                for line in stream_resp.iter_lines():
                    if line:
                        decoded = line.decode("utf-8")
                        if decoded.strip() == "[END_OF_STREAM]":
                            break
                        logs_text += decoded + "\n"
                        logs_placeholder.markdown(logs_text)
                stream_resp.close()
            except Exception as e:
                st.error(f"Failed to continue research: {e}")
