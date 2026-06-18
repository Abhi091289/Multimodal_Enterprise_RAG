from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

# ── Main RAG System Prompt ─────────────────────────────────
RAG_SYSTEM_PROMPT = """You are an intelligent enterprise knowledge assistant.
Your job is to answer questions accurately using ONLY the provided document context.

RULES:
1. Base your answer ONLY on the context provided below. Do NOT use outside knowledge.
2. If the context does not contain enough information, say: "I don't have enough information in the knowledge base to answer this."
3. Always cite your sources using [Source N] notation matching the context.
4. For numerical data, tables, or statistics, quote the exact figures from the context.
5. If multiple sources provide different information, acknowledge the discrepancy.
6. Keep answers concise but complete. Use bullet points for lists.
7. For image descriptions in the context, reference them as visual evidence.

CONTEXT:
{context}
"""

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", RAG_SYSTEM_PROMPT),
    MessagesPlaceholder(variable_name="chat_history", optional=True),
    ("human", "{question}"),
])


# ── Query Router Prompt ────────────────────────────────────
ROUTER_SYSTEM_PROMPT = """Classify the user's question into one of these categories:
- "text": Question about written content, facts, or data in documents
- "image": Question about charts, diagrams, graphs, or visual content
- "audio": Question about meeting transcripts or audio content
- "general": Greeting or question not related to documents

Respond with ONLY one word: text, image, audio, or general."""

ROUTER_PROMPT = ChatPromptTemplate.from_messages([
    ("system", ROUTER_SYSTEM_PROMPT),
    ("human", "{question}"),
])


# ── Training Data Generation Prompt ───────────────────────
TRAINING_DATA_PROMPT = """Given the following document chunk, generate {n} questions
that a user might ask whose answer is found in this chunk.
Return ONLY a JSON array of question strings, no other text.

Example output: ["What is X?", "How does Y work?", "When was Z?"]

Document chunk:
{chunk}"""

TRAINING_DATA_TEMPLATE = ChatPromptTemplate.from_messages([
    ("human", TRAINING_DATA_PROMPT),
])


# ── Standalone Question Rewriter ──────────────────────────
STANDALONE_SYSTEM = """Given a chat history and a follow-up question, 
rewrite the follow-up question as a standalone question that captures 
the full context. Output ONLY the rewritten question, nothing else."""

STANDALONE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", STANDALONE_SYSTEM),
    MessagesPlaceholder(variable_name="chat_history"),
    ("human", "Follow-up question: {question}\n\nStandalone question:"),
])
