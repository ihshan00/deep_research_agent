"""Prompt templates for the research pipeline."""

# Scope prompt for initial research brief generation
SCOPE_PROMPT = """Given the following user input, analyze the request and generate a structured research brief.
If crucial details are missing, respond with CLARIFICATION_NEEDED followed by up to 2 specific questions.

User Input: {user_input}

Guidelines:
- Keep brief <= 120 words
- Include target_name, target_type, depth (1-3)
- List primary research questions
- List excluded topics
- Define success criteria
- Set max runtime (default 180s)

Response Format (JSON):
{{
    "target_name": str,
    "target_type": "person"|"org"|"topic"|"event",
    "depth": int,
    "primary_questions": [str],
    "excluded_topics": [str],
    "success_criteria": [str],
    "max_runtime": int
}}"""

# Planning prompt for generating search queries
PLANNING_PROMPT = """Given the research brief, generate up to 5 prioritized search queries.
Consider using site: operators and focus on high-yield information sources.

Research Brief: {research_brief}

Guidelines:
- Each query should target specific aspects
- Include rationale for each query
- Estimate expected findings
- Set priority (1-5)
- Indicate if queries can run in parallel

Response Format (JSON):
{{
    "queries": [
        {{
            "query": str,
            "rationale": str,
            "expected_findings": [str],
            "priority": int
        }}
    ],
    "parallelize_hint": "yes"|"no"
}}"""

# Subagent prompt for fact extraction
SUBAGENT_PROMPT = """Extract relevant facts from the search results for the following query.
Return only verified information that directly relates to the research target.

Query: {query}
Documents: {documents}

Guidelines:
- Extract up to 8 unique facts
- Include source URLs and context
- Normalize names and dates
- Tag entity types
- Generate safe snippets (<=200 chars)
- Set confidence scores

Response Format (JSON):
{{
    "facts": [
        {{
            "id": uuid,
            "short_content": str,
            "category": str,
            "entities": [
                {{
                    "name": str,
                    "type": "person"|"org"|"location"|"date"|"event",
                    "aliases": [str]
                }}
            ],
            "source_refs": [
                {{
                    "url": str,
                    "title": str,
                    "rank": int
                }}
            ],
            "snippet_safe": str,
            "extraction_confidence": float
        }}
    ],
    "refined_queries": [str]
}}"""

# Verification prompt for fact validation
VERIFICATION_PROMPT = """Verify the following fact and compute its confidence score.
Consider source credibility, corroboration, and internal consistency.

Fact: {fact}
All Facts: {all_facts}

Guidelines:
- Check source reliability
- Look for corroborating evidence
- Assess internal consistency
- Consider recency if relevant
- Provide evidence references

Response Format (JSON):
{{
    "verification_status": "corroborated"|"unverified"|"contradicted",
    "final_confidence": float,
    "evidence_refs": [
        {{
            "url": str,
            "title": str,
            "rank": int
        }}
    ]
}}"""

# Supervisor prompt for research orchestration
SUPERVISOR_PROMPT = """Evaluate current research coverage and plan next actions based on the research brief and collected facts.

Research Brief: {research_brief}
Current Facts: {current_facts}
Iteration: {iteration}

Guidelines:
- Assess coverage against research goals
- Identify gaps in knowledge
- Plan focused queries for subagents
- Consider when to stop research

Response Format (JSON):
{
    "coverage_estimate": float,  # 0-100
    "spawn_agents": bool,
    "agent_configs": [
        {
            "subtopic": str,
            "queries": [str]
        }
    ],
    "next_actions": [str],
    "stop_research": bool
}
"""

# Risk assessment prompt
RISK_PROMPT = """Assess potential risks based on the verified facts.
Consider financial, legal, reputational, and association risks.

Facts: {facts}
Research Brief: {research_brief}

Guidelines:
- Check for red flags
- Assess severity (1-5)
- Provide evidence
- Calculate risk scores

Response Format (JSON):
{{
    "overall_score": float,
    "category_scores": {{
        "financial": float,
        "legal": float,
        "reputation": float,
        "associations": float
    }},
    "red_flags": [
        {{
            "id": uuid,
            "category": str,
            "severity": int,
            "description": str,
            "evidence_refs": [
                {{
                    "url": str,
                    "title": str,
                    "rank": int
                }}
            ]
        }}
    ]
}}"""

# Writing prompt for final report
WRITE_PROMPT = """Generate a concise research report based on the verified facts and risk assessment.
Keep the report under 1200 words and focus on key findings.

Research Brief: {research_brief}
Verified Facts: {verified_facts}
Risk Summary: {risk_summary}
Query Log: {query_log}

Guidelines:
- Executive summary (3-5 bullets)
- Profile overview
- Key findings with confidence
- Risk summary
- Query log summary
- Limitations and next steps

Response Format (JSON):
{{
    "report_markdown": str,
    "coverage_score": float
}}"""