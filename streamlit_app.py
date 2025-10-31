import streamlit as st
import requests
import time

API_URL = "http://localhost:8010"

st.set_page_config(page_title="🔎 Deep Research Agent", layout="wide")
st.title("🔎 Deep Research Agent")

# --- Session state initialization ---
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "awaiting_clarification" not in st.session_state:
    st.session_state.awaiting_clarification = False
if "logs_text" not in st.session_state:
    st.session_state.logs_text = ""
if "clarification_question" not in st.session_state:
    st.session_state.clarification_question = ""
if "original_query" not in st.session_state:
    st.session_state.original_query = ""

# --- User query input ---
query_input = st.text_input("Enter your research question:", "")

# --- Start Research ---
if st.button("Start Research") and query_input:
    try:
        response = requests.post(f"{API_URL}/research", params={"query": query_input})
        response.raise_for_status()
        data = response.json()

        st.session_state.session_id = data["session_id"]
        st.session_state.original_query = query_input
        st.session_state.logs_text = ""

        if data.get("clarification_needed"):
            st.session_state.awaiting_clarification = True
            st.session_state.clarification_question = data.get("clarification_question")
        else:
            st.session_state.awaiting_clarification = False

    except Exception as e:
        st.error(f"Failed to start research: {e}")
        st.stop()

# --- Clarification Handling ---
if st.session_state.awaiting_clarification:
    st.warning("The agent needs more information, Can you add more context to the question:")
    st.markdown(f"**{st.session_state.clarification_question}**")
    user_answer = st.text_input("Your answer to clarify the query:", key="clarification_input")

    if st.button("Submit Clarification") and user_answer:
        try:
            resp = requests.post(
                f"{API_URL}/research",
                params={
                    "query": st.session_state.original_query,
                    "session_id": st.session_state.session_id,
                    "clarification_answer": user_answer
                },
            )
            resp.raise_for_status()
            st.session_state.awaiting_clarification = False
            st.success("Clarification submitted. Continuing research...")

        except Exception as e:
            st.error(f"Failed to submit clarification: {e}")

# --- Display logs and results (if session active and no clarification pending) ---
if st.session_state.session_id and not st.session_state.awaiting_clarification:
    logs_placeholder = st.empty()

    try:
        stream_resp = requests.get(f"{API_URL}/stream/{st.session_state.session_id}", stream=True)
        for line in stream_resp.iter_lines():
            if line:
                decoded = line.decode("utf-8")
                if decoded.strip() == "[END_OF_STREAM]":
                    break
                st.session_state.logs_text += decoded + "\n"
                logs_placeholder.markdown(st.session_state.logs_text)
        stream_resp.close()

        # ✅ Fetch and display final results
        result_resp = requests.get(f"{API_URL}/result/{st.session_state.session_id}")
        result_resp.raise_for_status()
        result_data = result_resp.json()

        st.markdown("---")
        st.subheader("🧾 Final Summary")
        st.markdown(result_data.get("final_summary", "_No summary available._"))

        if result_data.get("verification_notes"):
            st.subheader("✅ Verification Notes")
            st.markdown(result_data["verification_notes"])

        if result_data.get("risk_assessment"):
            st.subheader("⚖️ Source Credibility Assessment")
            st.markdown(result_data["risk_assessment"])

        if result_data.get("extracted_answers"):
            st.subheader("📌 Extracted Answers")
            for subq, ans in zip(result_data["subquestions"], result_data["extracted_answers"]):
                st.markdown(f"**Q:** {subq}\n\n> {ans}")

    except Exception as e:
        st.error(f"Error streaming or final result fetch failed: {e}")