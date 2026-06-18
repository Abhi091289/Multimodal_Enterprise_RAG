from typing import List, Dict, Any, Optional, AsyncIterator
from dataclasses import dataclass, field
from loguru import logger

from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.output_parsers import StrOutputParser

from generation.llm import get_primary_llm, get_utility_llm, select_llm
from generation.prompts import RAG_PROMPT, ROUTER_PROMPT, STANDALONE_PROMPT
from retrieval.retriever import retrieve_documents, format_context, extract_sources
from config import get_settings

settings = get_settings()


@dataclass
class RAGResponse:
    answer: str
    sources: List[Dict[str, Any]]
    query_type: str = "text"
    context_length: int = 0
    num_chunks_retrieved: int = 0


@dataclass
class ConversationMemory:
    """Sliding window conversation memory."""
    messages: List = field(default_factory=list)
    max_turns: int = 6

    def add(self, human: str, ai: str):
        self.messages.append(HumanMessage(content=human))
        self.messages.append(AIMessage(content=ai))
        # Keep only last N turns (2 messages per turn)
        if len(self.messages) > self.max_turns * 2:
            self.messages = self.messages[-(self.max_turns * 2):]

    def get_history(self) -> List:
        return self.messages


class RAGChain:
    """
    Full RAG pipeline:
    1. Route query type
    2. Rewrite follow-up questions using conversation history
    3. Retrieve + rerank relevant chunks (with RBAC filtering)
    4. Generate answer with source citations (streaming)
    """

    def __init__(self):
        self.memory = ConversationMemory()
        self._router_chain = ROUTER_PROMPT | get_utility_llm() | StrOutputParser()
        self._standalone_chain = STANDALONE_PROMPT | get_utility_llm() | StrOutputParser()

    def _route_query(self, question: str) -> str:
        """Classify query type using fast utility LLM."""
        try:
            result = self._router_chain.invoke({"question": question})
            query_type = result.strip().lower()
            if query_type not in {"text", "image", "audio", "general"}:
                query_type = "text"
            return query_type
        except Exception as e:
            logger.warning(f"Routing failed: {e}, defaulting to 'text'")
            return "text"

    def _rewrite_if_followup(self, question: str) -> str:
        """If there's chat history, rewrite as standalone question."""
        if not self.memory.messages:
            return question
        try:
            standalone = self._standalone_chain.invoke({
                "chat_history": self.memory.get_history(),
                "question": question,
            })
            logger.debug(f"Rewritten: '{question}' → '{standalone}'")
            return standalone.strip()
        except Exception as e:
            logger.warning(f"Question rewrite failed: {e}")
            return question

    def query(
        self,
        question: str,
        user_departments: Optional[List[str]] = None,
        user_role: str = "viewer",
    ) -> RAGResponse:
        """
        Run a full RAG query and return the complete response.
        Use query_stream() for streaming token-by-token output.
        """
        # Handle general greetings without retrieval
        query_type = self._route_query(question)
        if query_type == "general":
            answer = "Hello! I'm your enterprise knowledge assistant. Ask me anything about your documents."
            self.memory.add(question, answer)
            return RAGResponse(answer=answer, sources=[], query_type="general")

        # Rewrite follow-up questions
        search_query = self._rewrite_if_followup(question)

        # Retrieve and rerank
        docs = retrieve_documents(
            query=search_query,
            user_departments=user_departments,
            user_role=user_role,
        )

        if not docs:
            answer = "I couldn't find any relevant information in the knowledge base for your question."
            self.memory.add(question, answer)
            return RAGResponse(answer=answer, sources=[], query_type=query_type)

        context = format_context(docs)
        sources = extract_sources(docs)

        # Select LLM based on context length
        llm = select_llm(len(context))
        chain = RAG_PROMPT | llm | StrOutputParser()

        answer = chain.invoke({
            "context": context,
            "question": question,
            "chat_history": self.memory.get_history(),
        })

        self.memory.add(question, answer)

        return RAGResponse(
            answer=answer,
            sources=sources,
            query_type=query_type,
            context_length=len(context),
            num_chunks_retrieved=len(docs),
        )

    async def query_stream(
        self,
        question: str,
        user_departments: Optional[List[str]] = None,
        user_role: str = "viewer",
    ) -> AsyncIterator[str]:
        """
        Stream the RAG response token by token.
        Yields special markers for sources and metadata.
        """
        query_type = self._route_query(question)
        if query_type == "general":
            yield "Hello! I'm your enterprise knowledge assistant. Ask me anything about your documents."
            return

        search_query = self._rewrite_if_followup(question)
        docs = retrieve_documents(
            query=search_query,
            user_departments=user_departments,
            user_role=user_role,
        )

        if not docs:
            yield "I couldn't find any relevant information in the knowledge base for your question."
            return

        context = format_context(docs)
        sources = extract_sources(docs)
        llm = select_llm(len(context))
        chain = RAG_PROMPT | llm | StrOutputParser()

        full_answer = ""
        async for token in chain.astream({
            "context": context,
            "question": question,
            "chat_history": self.memory.get_history(),
        }):
            full_answer += token
            yield token

        # Yield sources as a special JSON marker at the end
        import json
        yield f"\n\n__SOURCES__{json.dumps(sources)}"
        self.memory.add(question, full_answer)

    def clear_memory(self):
        """Reset conversation history."""
        self.memory = ConversationMemory()
        logger.info("Conversation memory cleared")
