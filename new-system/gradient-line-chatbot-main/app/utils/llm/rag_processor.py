import os
from typing import List, Dict, Any

from llama_index.core import (
    VectorStoreIndex,
    StorageContext,
    Document,
)
from llama_index.llms.google_genai import GoogleGenAI
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core import (
    VectorStoreIndex,
    StorageContext,
    Document,
    load_index_from_storage,
)
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.retrievers.bm25 import BM25Retriever
from llama_index.core.prompts import LangchainPromptTemplate
from llama_index.embeddings.gemini import GeminiEmbedding

from langchain import hub

from app.utils.external_services import fb
from app.utils.file_utils import (
    load_md,
    load_json,
    load_pickle,
    download_file,
    save_file,
)
from app.models.brand import BrandFAQPrompt
from .hybridge_retriever import HybridRetriever


class RAGProcessor:
    def __init__(
        self,
        llm_provider,
        llm_model_name,
        llm_api_key,
        index: VectorStoreIndex = None,
        embed_model=None,
        documents_path: str = "",
        index_folder: str = "",
    ):
        self.llm_provider = llm_provider
        self.llm_model_name = llm_model_name
        self.llm_api_key = llm_api_key
        self.index = index
        self.embed_model = embed_model

        self.documents_path = documents_path
        self.index_folder = index_folder

        if not self.index:
            self.index = self.load_index()
        if not self.embed_model:
            self.embed_model = self.get_embed_model()

        self.llm = self.get_llm()

    def get_llm(self):
        # TODO Later: Initialize the LLM based on the provider and model name
        llm = GoogleGenAI(model="models/gemini-2.0-flash", api_key=self.llm_api_key)

        return llm

    def get_embed_model(self):
        # TODO Later: Initialize the embedding model based on the provider and model name
        embed_model = GeminiEmbedding(
            model_name="models/embedding-001", api_key=self.llm_api_key
        )
        return embed_model

    def load_retriever(self, similarity_top_k: int = 5):
        vector_retriever = self.index.as_retriever(similarity_top_k=similarity_top_k)
        all_nodes = list(self.index.docstore.docs.values())
        bm25_retriever = BM25Retriever.from_defaults(
            nodes=all_nodes, similarity_top_k=similarity_top_k
        )

        hybrid_retriever = HybridRetriever(vector_retriever, bm25_retriever)

        return hybrid_retriever

    def process_documents(self, documents: List[str]):
        save_file(documents, self.documents_path)

        chunks = documents
        nodes = [Document(text=chunk.strip()) for chunk in chunks]

        # Initialize storage context
        storage_context = StorageContext.from_defaults()
        storage_context.docstore.add_documents(nodes)

        # Create index
        self.index = VectorStoreIndex(
            nodes, storage_context=storage_context, embed_model=self.embed_model
        )
        self.index.storage_context.persist(persist_dir=self.index_folder)

        fb.upload_folder(
            self.index_folder, self.index_folder
        )

        return self.index

    def load_index(self) -> VectorStoreIndex:
        try:
            if os.path.exists(self.index_folder):
                storage_context = StorageContext.from_defaults(persist_dir=self.index_folder)
                return load_index_from_storage(storage_context, embed_model=self.get_embed_model())
            else:
                return None
        except Exception as e:
            raise RuntimeError(f"Failed to load index from folder {self.index_folder}: {e}")


    def generate_response(
        self,
        message: str,
        brand_faq_prompt: BrandFAQPrompt,
        current_conversation: str = None,
        similarity_top_k: int = 5,
    ) -> Dict[str, Any]:
        answer = ""
        contexts = []
        response = ""

        current_conversation_prompt = (
            f"""Current Conversation:\n{current_conversation}\n"""
            if current_conversation
            else ""
        )

        prompt_template = load_md(
            "app/utils/llm/prompt_template/rag_prompt_template.md"
        )

        # Generate the response using the LLM
        query_engine = RetrieverQueryEngine.from_args(
            retriever=self.load_retriever(similarity_top_k=similarity_top_k),
            llm=self.llm,
        )

        langchain_prompt = hub.pull("rlm/rag-prompt")
        langchain_prompt.messages[0].prompt.template = prompt_template.format(
            context="{context}",
            question="{question}",
            current_conversation=current_conversation_prompt,
            intro=brand_faq_prompt.intro,
            guidelines=brand_faq_prompt.guidelines,
        )
        lc_prompt_tmpl = LangchainPromptTemplate(
            template=langchain_prompt,
            template_var_mappings={"query_str": "question", "context_str": "context"},
        )

        query_engine.update_prompts(
            {"response_synthesizer:text_qa_template": lc_prompt_tmpl}
        )

        response = query_engine.query(message)
        answer = response.response
        contexts = [node.node.get_content() for node in response.source_nodes]

        if answer.lower().strip() == "no answer" or answer.lower().strip() == "no answer.":
            answer = ""

        return {"answer": answer, "contexts": contexts, "response": response}
