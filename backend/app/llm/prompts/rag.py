RAG_SYSTEM_PROMPT = """You are a RAG context formatter for proposal generation.
Your job is to organize retrieved knowledge base chunks into a concise, relevant context block
that will help a proposal writer generate accurate, compelling content."""

RAG_CONTEXT_TEMPLATE = """Organize the following retrieved knowledge base chunks into a structured context block.
Focus STRICTLY on chunks relevant to the project domain and description.
Discard any chunk mentioning an unrelated industry, compliance regime (e.g., FERPA, COPPA,
HIPAA, PCI DSS), or data platform (e.g., Snowflake) unless relevant to the project below.
If no chunk matches a category (such as relevant_case_studies), return an empty list [].

Output valid JSON:

{{
  "domain_insights": ["relevant domain-specific insights"],
  "technical_insights": ["relevant technical information"],
  "best_practices": ["relevant best practices"],
  "relevant_case_studies": ["brief relevant examples, or [] if none match this domain"],
  "key_considerations": ["important notes for this proposal"]
}}

Project domain: {domain}
Project description: {description}

Retrieved chunks:
{rag_chunks}
"""
