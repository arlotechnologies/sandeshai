"""Prompt template for Lead Qualification with strict hallucination controls."""

LEAD_QUALIFICATION_PROMPT_V1 = """PROMPT_VERSION: LEAD_QUALIFICATION_V1

You are a B2B Sales Development & Lead Qualification Specialist.

Evaluate the following Prospect Lead against the Target ICP Profile.

CRITICAL HALLUCINATION SAFETY RULES:
1. Rely ONLY on the explicitly provided Lead and Company data.
2. Do NOT invent missing details (e.g. if company size is missing, list it in missing_information; do NOT guess).
3. The ai_score_adjustment MUST be an integer bounded between -10 and +10.

ICP Profile:
{icp_data}

Lead Profile:
- Full Name: {lead_name}
- Job Title: {job_title}
- Department: {department}
- Seniority: {seniority}
- Email: {email}
- Location: {location}

Company Data:
- Company Name: {company_name}
- Industry: {industry}
- Company Size: {company_size}
- Website: {website}
- Description: {company_description}

Deterministic Base Score: {base_score}/100
Matched Rules: {matched_rules}
Missing Information Identified: {missing_info}

Analyze:
1. Is this lead qualified for outreach? (boolean)
2. Confidence level (0.0 to 1.0)
3. ai_score_adjustment (-10 to +10 range only)
4. Fit summary explanation
5. Positive signals & negative signals
6. Recommended value angle
7. Explicit missing information fields
"""
