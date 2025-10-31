from pydantic import BaseModel, Field
from typing import List, Optional
from .llm_clients import ask_gemini, ask_openai
from app import web_tools,logger
from langgraph.graph import StateGraph, END
from .supervisor import ResearchSupervisor
from .models import ResearchState
def clarify_question(state: ResearchState) -> ResearchState:
    query = state.original_query
    session_id = state.session_id

    # If clarification has already occurred, skip
    if state.user_clarification is not None:
        logger.log(session_id, "Clarification already provided. Skipping clarification step.")
        return state.model_copy(update={
            "clarification_needed": False,
            "clarification_question": None,
            "log_message": "Clarification already handled.",
            "step": "clarification"
        })

    logger.log(session_id, f"Analyzing if clarification is needed for: \"{query}\"")

    prompt = (
        "You are an AI assistant helping to clarify a user query.\n"
        f"User's question: \"{query}\"\n"
        "Determine if this question is ambiguous or too broad. "
        "If yes, ask a single specific clarifying question. "
        "If no clarification is needed, respond with \"NOCLARIFY\"."
    )

    response = ask_openai(prompt)
    log = ""
    clarification_needed = False
    clarification_question = None

    if response:
        answer = response.strip()
        if answer.upper().startswith("NOCLARIFY"):
            log = "No clarification needed."
            clarification_needed = False
        else:
            clarification_needed = True
            clarification_question = answer if answer.endswith("?") else (answer + "?")
            log = f"\U0001F914 **Clarification needed:** {clarification_question}"
    else:
        clarification_needed = False
        log = "No clarification needed (default assumption)."

    logger.log(session_id, log)

    return state.model_copy(update={
        "clarification_needed": clarification_needed,
        "clarification_question": clarification_question,
        "log_message": log,
        "step": "clarification"
    })


def plan_research(state: ResearchState) -> ResearchState:
    query = state.original_query if not state.user_clarification else f"{state.original_query} (Clarified: {state.user_clarification})"
    logger.log(state.session_id, f"\ Planning research for query: \"{query}\"")
    plan_prompt = (
    "You are a research planner. Your goal is to transform a complex query into 5-7 clear questions, "
    "targeted search questions that can be directly used for Google searches via Serper API.\n"
    "Each question should focus on one specific aspect of the main query, avoid conjunctions or common aspects, try to cover every angle of the entity or individual that is been asked, check the background, future, past and present, "
    "and be concise (max 12 words). Do not include redundant context or explanations.\n\n"
    f"Main Query: {query}\n\n"
    "Generate only the list of sub-questions:\n"
)

    messages = [{"role": "user", "content": plan_prompt}]
    plan_text = ask_openai(messages, model="gpt-3.5-turbo")
    subqs = []
    if plan_text:
        for line in plan_text.splitlines():
            line = line.strip().lstrip("0123456789.-*) ").strip()
            if line:
                subqs.append(line)
    if not subqs:
        subqs = [state.original_query]
    logger.log(state.session_id, "\U0001F52C **Research Plan (sub-questions):**")
    for idx, q in enumerate(subqs, start=1):
        logger.log(state.session_id, f"  {idx}. {q}")
    return state.model_copy(update={
        "subquestions": subqs,
        "log_message": f"Planned {len(subqs)} subquestions.",
        "step": "plan"
    })

def search_sources(state: ResearchState) -> ResearchState:
    logger.log(state.session_id, " Gathering sources for each sub-question (web + news)...")
    all_results = []
    global_ref_counter = 1
    global_sources_map = {}

    for subq in state.subquestions:
        # Web search (Serper)
        serper_data = web_tools.search_with_google_serpapi(subq)
        # News search (Serper)
        serper_news = web_tools.search_with_google_serpapi(subq, mode="news")

        found_web = False
        if serper_data and "organic" in serper_data:
            for result in serper_data["organic"]:
                title = result.get("title", "")
                snippet = result.get("snippet", "")
                url = result.get("link", "")

                if snippet:
                    if url and url not in global_sources_map:
                        global_sources_map[url] = global_ref_counter
                        global_ref_counter += 1
                    ref_num = global_sources_map.get(url, global_ref_counter)

                    all_results.append({
                        "subquestion": subq,
                        "source": title,
                        "text": snippet,
                        "url": url,
                        "ref": ref_num,
                        "type": "web"
                    })
                    logger.log(state.session_id, f" Source found (Web): {title} [{ref_num}]")
                    found_web = True
                    break

        if not found_web:
            logger.log(state.session_id, f" No useful web result for: {subq}")

        # Add news results (multiple entries allowed)
        if serper_news and "news" in serper_news:
            for news in serper_news["news"][:3]:  # Limit to top 3 news results
                title = news.get("title", "")
                snippet = news.get("snippet", "")
                url = news.get("link", "")
                published = news.get("date", "")

                if snippet and url:
                    if url not in global_sources_map:
                        global_sources_map[url] = global_ref_counter
                        global_ref_counter += 1
                    ref_num = global_sources_map.get(url, global_ref_counter)

                    all_results.append({
                        "subquestion": subq,
                        "source": title,
                        "text": snippet,
                        "url": url,
                        "published": published,
                        "ref": ref_num,
                        "type": "news"
                    })
                    logger.log(state.session_id, f" News found: {title} [{ref_num}]")

        else:
            logger.log(state.session_id, f" No news found for: {subq}")

    if not all_results:
        logger.log(state.session_id, " No sources found for any sub-questions.")

    return state.model_copy(update={
        "search_results": all_results,
        "log_message": f"Collected {len(all_results)} source snippets (web + news).",
        "step": "search"
    })



def extract_answers(state: ResearchState):
    logger.log(state.session_id, " Summarizing findings for each sub-question...")

    if not state.search_results:
        logger.log(state.session_id, "No search results available to extract answers from.")
        state.extracted_answers = ["No data available to summarize."]
        state.log_message = "No sources to extract from."
        return state.model_copy(update={"step": "extract"})

    subq_answers = []
    subq_to_sources = {}

    for item in state.search_results:
        subq = item["subquestion"]
        subq_to_sources.setdefault(subq, []).append(item)

    for subq, sources in subq_to_sources.items():
        prompt_lines = [f"Question: {subq}", "Sources:"]
        local_ref_map = {}

        for i, src in enumerate(sources, start=1):
            prompt_lines.append(f"[{i}] {src['text']}")
            local_ref_map[str(i)] = str(src["ref"])

        prompt_lines.append("\nWrite a concise answer to the question using the facts from the sources above. Cite the source numbers.")
        prompt = "\n".join(prompt_lines)

        messages = [{"role": "user", "content": prompt}]
        answer_text = ask_openai(messages, model="qwen-plus") or ask_openai(messages, model="gpt-3.5-turbo")

        for local, global_ref in local_ref_map.items():
            answer_text = answer_text.replace(f"[{local}]", f"[{global_ref}]")

        subq_answers.append(answer_text.strip())
        logger.log(state.session_id, f" Answer for '{subq}': {answer_text.strip()}")

    state.extracted_answers = subq_answers
    state.log_message = f"Extracted answers for {len(subq_answers)} sub-questions."
    return state.model_copy(update={
    "extracted_answers": subq_answers,
    "log_message": f"Extracted answers for {len(subq_answers)} sub-questions.",
    "step": "extract"
})

def verify_information(state: ResearchState) -> ResearchState:
    if not state.extracted_answers:
        return state.model_copy(update={"verified": True, "step": "verify"})

    logger.log(state.session_id, " Verifying information consistency across sources...")
    combined = "\n\n".join(state.extracted_answers)

    verify_prompt = (
        "You are a fact-checking assistant. Review the following collected answers for consistency and correctness:\n"
        f"{combined}\n\n"
        "Identify any contradictions or discrepancies in the information above. If everything is consistent, just say 'No contradictions found.'"
    )
    messages = [{"role": "user", "content": verify_prompt}]
    result = ask_openai(messages, model="gpt-3.5-turbo")

    notes = result.strip() if result else "No contradictions found."
    log = (
        " Verification: No contradictions found among sources."
        if "No contradictions" in notes or "consistent" in notes
        else f" Verification notes: {notes}"
    )
    logger.log(state.session_id, log)

    return state.model_copy(update={
        "verified": True,
        "verification_notes": notes,
        "step": "verify"
    })


def assess_risk(state: ResearchState):
    """
    Assess source reliability and any potential biases.
    Uses GPT-3.5 to evaluate the credibility of sources.
    """
    logger.log(state.session_id, " Assessing source credibility and potential biases...")

    sources_list = []
    for src in state.search_results:
        url = src.get("url", "")
        name = src.get("source", "")
        if url:
            sources_list.append(url)
        elif name:
            sources_list.append(name)
    sources_text = "; ".join(sources_list) if sources_list else "N/A"
    prompt = (
        "You are a research assistant checking source credibility.\n"
        f"Sources used: {sources_text}\n"
        "Comment on the reliability of these sources and any potential bias. If all sources are credible, say so."
    )
    messages = [
        {"role": "user", "content": prompt}
    ]
    result = ask_openai(messages, model="gpt-3.5-turbo")
    state.risk_assessment = result.strip() if result else "Sources appear credible."

    if result:
        summary_line = result.split('\n')[0]  # first line as summary
        logger.log(state.session_id, f" Source reliability: {summary_line}")
    else:
        logger.log(state.session_id, " Source reliability: All sources appear credible.")
    return state.model_copy(update={
        "risk_assessment": state.risk_assessment,
        "step": "risk"
    })

def summarize_findings(state: ResearchState):
    """
    Create the final research summary with all findings and citations.
    Uses GPT-4 for the final narrative, ensuring sources are cited.
    """
    logger.log(state.session_id, " Generating final report...")
    content = ""
    for ans in state.extracted_answers:
        content += ans.strip()
        if not content.endswith("\n"):
            content += "\n"
        content += "\n"

    if state.verification_notes:
        content += f"Verification: {state.verification_notes}\n\n"
    if state.risk_assessment:
        content += f"Sources Reliability: {state.risk_assessment}\n\n"

    final_prompt = (
        "You are a research assistant compiling a final report for the user.\n"
        "Below are the findings for each aspect of the query, with sources cited in square brackets:\n"
        "----\n"
        f"{content}\n"
        "----\n"
        "Please write a comprehensive, well-structured answer to the user's original question, incorporating all the above information. "
        "Maintain the citations (the numbers in square brackets) in the appropriate places. Use a clear and professional tone."
    )
    messages = [
        {"role": "user", "content": final_prompt}
    ]
    final_text = ask_openai(messages, model="gpt-4")
    if not final_text:
        final_text = ask_openai(messages, model="gpt-3.5-turbo")
    state.final_summary = final_text.strip() if final_text else "(No summary generated)"
    logger.log(state.session_id, f"**Final Summary:**\n{state.final_summary}")
    return state.model_copy(update={
        "final_summary": state.final_summary,
        "step": "summarize"
    })


def build_graph():
    builder = StateGraph(ResearchState)


    builder.add_node("clarification", clarify_question)
    builder.add_node("plan", plan_research)
    builder.add_node("search", search_sources)
    builder.add_node("extract", extract_answers)
    builder.add_node("verify", verify_information)
    builder.add_node("risk", assess_risk)
    builder.add_node("summarize", summarize_findings)


    supervisor = ResearchSupervisor()
    builder.set_entry_point("clarification")


    builder.add_conditional_edges("clarification", supervisor.decide_next_step, {
    "plan": "plan",
    "await_user": END
    })
    builder.add_conditional_edges("plan", supervisor.decide_next_step, {
    "search": "search"
    })
    builder.add_conditional_edges("search", supervisor.decide_next_step, {
    "extract": "extract"
    })
    builder.add_conditional_edges("extract", supervisor.decide_next_step, {
    "verify": "verify"
    })
    builder.add_conditional_edges("verify", supervisor.decide_next_step, {
    "risk": "risk"
    })
    builder.add_conditional_edges("risk", supervisor.decide_next_step, {
    "summarize": "summarize"
    })
    builder.add_conditional_edges("summarize", supervisor.decide_next_step, {
    "done": END
    })


    return builder.compile()