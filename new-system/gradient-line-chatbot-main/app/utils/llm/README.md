LLM/RAG utilities for brand FAQ and conversational responses.

- `rag_processor.py`: builds/loads vector indexes, hybrid retrieval (BM25 + vector), and synthesizes answers using Gemini
- `hybridge_retriever.py`: combines retrievers
- `prompt_template/`: system prompts for generating answers and step checks

Required env: `GEMINI_API_KEY`. Artifacts can be persisted locally and mirrored to remote storage (see code references to Firebase helpers).
