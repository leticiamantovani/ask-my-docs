"""Publish app/rag/prompts.py to LangSmith Hub as the new latest version.

Production resolves "latest", so this is a deploy: evaluate the edit with
`python -m app.evaluation.run --local-prompt` before running it.

    python -m app.scripts.push_prompt
"""
from dotenv import load_dotenv
from langsmith import Client

from app.rag.prompts import RAG_PROMPT_NAME, build_rag_prompt

load_dotenv()

hub = Client()
hub.push_prompt(RAG_PROMPT_NAME, object=build_rag_prompt())
print("Prompt pushed. Check LangSmith Hub to tag as 'stable'.")
