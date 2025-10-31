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

    logger.log(session_id, f"Analyzing if clarification is needed for: \"{query}\"")

    prompt = (
        "You are an AI assistant helping to clarify a user query.\n"
        f"User's question: \"{query}\"\n"
        "Determine if this question is ambiguous or too broad. "
        "If yes, ask a single specific clarifying question. "
        "If no clarification is needed, respond with \"NOCLARIFY\"."
    )

    response = ask_gemini(prompt)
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
            log = f"🤔 **Clarification needed:** {clarification_question}"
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
    logger.log(state.session_id, f"📝 Planning research for query: \"{query}\"")
    plan_prompt = (
        "You are a research planner. Break down the query into 3-5 specific research questions that cover all aspects of the topic.\n"
        f"Main Query: {query}\n"
        "Sub-questions:"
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
    logger.log(state.session_id, "🔬 **Research Plan (sub-questions):**")
    for idx, q in enumerate(subqs, start=1):
        logger.log(state.session_id, f"  {idx}. {q}")
    return state.model_copy(update={
        "subquestions": subqs,
        "log_message": f"Planned {len(subqs)} subquestions.",
        "step": "plan"
    })

def search_sources(state: ResearchState) -> ResearchState:
    logger.log(state.session_id, "🔎 Gathering sources for each sub-question...")
    all_results = []
    global_ref_counter = 1
    global_sources_map = {}
    for subq in state.subquestions:
        wiki_results = web_tools.search_wikipedia(subq, max_results=2)
        used_result = False
        if wiki_results:
            top = wiki_results[0]
            title = top["title"]
            summary = web_tools.wiki_summary(title)
            text = summary if summary else top["snippet"]
            source_url = top["url"]
            if source_url not in global_sources_map:
                global_sources_map[source_url] = global_ref_counter
                global_ref_counter += 1
            ref_num = global_sources_map[source_url]
            all_results.append({
                "subquestion": subq,
                "source": title + " (Wikipedia)",
                "text": text,
                "url": source_url,
                "ref": ref_num
            })
            used_result = True
            logger.log(state.session_id, f"✅ Source found (Wikipedia): {title} [{ref_num}]")
        ddg_data = web_tools.search_duckduckgo(subq)
        if ddg_data:
            ddg_text = ddg_data.get("AbstractText") or ""
            ddg_url = ddg_data.get("AbstractURL", "")
            ddg_source = "DuckDuckGo Abstract"
            if not ddg_text and ddg_data.get("Results"):
                res = ddg_data["Results"][0]
                ddg_text = res.get("Text", "")
                ddg_url = res.get("FirstURL", "")
                ddg_source = res.get("Text", "")[:50] + "..."
            if ddg_text and (not used_result or (ddg_url and ddg_url not in global_sources_map)):
                if ddg_url and ddg_url not in global_sources_map:
                    global_sources_map[ddg_url] = global_ref_counter
                    global_ref_counter += 1
                ref_num = global_sources_map.get(ddg_url, global_ref_counter)
                all_results.append({
                    "subquestion": subq,
                    "source": ddg_source,
                    "text": ddg_text,
                    "url": ddg_url,
                    "ref": ref_num
                })
                logger.log(state.session_id, f"✅ Source found (DuckDuckGo): {ddg_source} [{ref_num}]")
    return state.model_copy(update={
        "search_results": all_results,
        "log_message": f"Collected {len(all_results)} source snippets.",
        "step": "search"
    })

def extract_answers(state: ResearchState):
    """
    Summarize or extract answers for each sub-question from the collected sources.
    Uses Qwen (via OpenRouter) for factual summarization with citations.
    """
    logger.log(state.session_id, "📝 Summarizing findings for each sub-question...")
    subq_answers = []
    # Group sources by subquestion for context
    subq_to_sources = {}
    for item in state.search_results:
        subq = item["subquestion"]
        subq_to_sources.setdefault(subq, []).append(item)
    # Use Qwen (or GPT-3.5) to summarize each subquestion's info with references
    for subq, sources in subq_to_sources.items():
        # Prepare the prompt with sources labeled [1], [2], ...
        prompt_lines = [f"Question: {subq}"]
        prompt_lines.append("Sources:")
        local_ref_map = {}  # map local [n] to global [ref] for replacement
        for i, src in enumerate(sources, start=1):
            text = src["text"]
            ref_num = src["ref"]  # global reference number
            prompt_lines.append(f"[{i}] {text}")
            local_ref_map[str(i)] = str(ref_num)
        prompt_lines.append("\nWrite a concise answer to the question using the facts from the sources above.")
        prompt_lines.append("Cite the source numbers in square brackets for each fact.")
        prompt = "\n".join(prompt_lines)
        messages = [
            {"role": "user", "content": prompt}
        ]
        # Use Qwen via OpenRouter for factual summarization (large context if needed)
        answer_text = ask_openai(messages, model="qwen-plus")
        if not answer_text:
            # Fallback: use GPT-3.5 if Qwen failed
            answer_text = ask_openai(messages, model="gpt-3.5-turbo")
        # Replace local reference markers [1], [2], ... with global reference numbers
        for local, global_ref in local_ref_map.items():
            answer_text = answer_text.replace(f"[{local}]", f"[{global_ref}]")
        subq_answers.append(answer_text.strip())
        logger.log(state.session_id, f"✅ Answer for '{subq}': {answer_text.strip()}")
    state.extracted_answers = subq_answers

def verify_information(state: ResearchState):
    """
    Verify consistency of the extracted answers across sources.
    Uses GPT-3.5 to check for contradictions or errors.
    """
    if not state.extracted_answers:
        state.verified = True
        return
    logger.log(state.session_id, "✔️ Verifying information consistency across sources...")
    combined = "\n\n".join(state.extracted_answers)
    verify_prompt = (
        "You are a fact-checking assistant. Review the following collected answers for consistency and correctness:\n"
        f"{combined}\n\n"
        "Identify any contradictions or discrepancies in the information above. If everything is consistent, just say 'No contradictions found.'"
    )
    messages = [
        {"role": "user", "content": verify_prompt}
    ]
    result = ask_openai(messages, model="gpt-3.5-turbo")
    state.verified = True
    state.verification_notes = result.strip() if result else "No contradictions found."
    if result:
        if "No contradictions" in result or "consistent" in result:
            logger.log(state.session_id, "🔎 Verification: No contradictions found among sources.")
        else:
            logger.log(state.session_id, f"🔎 Verification notes: {state.verification_notes}")

def assess_risk(state: ResearchState):
    """
    Assess source reliability and any potential biases.
    Uses GPT-3.5 to evaluate the credibility of sources.
    """
    logger.log(state.session_id, "🔍 Assessing source credibility and potential biases...")
    # Compile list of sources (URLs or titles)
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
    # Log a short summary of risk assessment
    if result:
        summary_line = result.split('\n')[0]  # first line as summary
        logger.log(state.session_id, f"🔎 Source reliability: {summary_line}")
    else:
        logger.log(state.session_id, "🔎 Source reliability: All sources appear credible.")

def summarize_findings(state: ResearchState):
    """
    Create the final research summary with all findings and citations.
    Uses GPT-4 for the final narrative, ensuring sources are cited.
    """
    logger.log(state.session_id, "📝 Generating final report...")
    # Combine all extracted answers (which already contain citations)
    content = ""
    for ans in state.extracted_answers:
        # Ensure each answer is in a separate paragraph
        content += ans.strip()
        if not content.endswith("\n"):
            content += "\n"
        content += "\n"
    # Include verification notes or risk notes if relevant
    if state.verification_notes:
        content += f"Verification: {state.verification_notes}\n\n"
    if state.risk_assessment:
        content += f"Sources Reliability: {state.risk_assessment}\n\n"
    # Ask GPT-4 to synthesize this into a coherent summary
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
        # Fallback to GPT-3.5 if GPT-4 is not available
        final_text = ask_openai(messages, model="gpt-3.5-turbo")
    state.final_summary = final_text.strip() if final_text else "(No summary generated)"
    logger.log(state.session_id, f"📋 **Final Summary:**\n{state.final_summary}")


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
