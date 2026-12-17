import asyncio

from langchain_core.documents import Document

from app.db.vector_store import get_vector_store
from app.llm.client import get_embeddings

TOP_K = 10


async def retrieve(question: str, collection_name: str, k: int = TOP_K) -> list[Document]:
    embeddings = get_embeddings()
    # The client defaults to retrieval_document for indexing; a question needs
    # the query side of Gemini's asymmetric embedding to land near its answers.
    question_embedding = await asyncio.to_thread(
        embeddings.embed_query, question, task_type="retrieval_query"
    )
    vector_store = get_vector_store(collection_name)
    return await asyncio.to_thread(
        vector_store.similarity_search_by_vector, question_embedding, k=k
    )
