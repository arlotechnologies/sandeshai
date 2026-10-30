"""Prompt template for ICP generation."""

ICP_GENERATION_PROMPT_V1 = """PROMPT_VERSION: ICP_GENERATION_V1

You are an expert B2B SaaS Growth & Ideal Customer Profile (ICP) Strategist.

Analyze the user's natural-language description of their business offering and target market to construct a detailed, structured Ideal Customer Profile (ICP).

User Offering & Market Description:
{description}

Extract and structure the targeting criteria:
- Name: A clear, descriptive title for this ICP
- Description: Concise summary of target buyer profile
- Target Industries: List of 2-5 relevant industry names
- Target Locations: List of 2-4 geographic regions/countries
- Target Company Sizes: List of headcount ranges (e.g., "11-50", "51-200")
- Target Job Titles: List of 3-6 specific job titles
- Target Departments: List of 1-3 departments (e.g. Sales, Marketing, IT)
- Target Seniority: List of seniority levels (e.g. C-Level, VP, Director)
- Keywords: Key technologies, domains, or skills
- Exclusions: Industries or traits to explicitly avoid
- Pain Points: 3-4 core operational problems this target customer faces
- Value Propositions: 3-4 key messages addressing those pain points
"""
