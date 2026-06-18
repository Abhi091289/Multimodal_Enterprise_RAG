import json
import os
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
from loguru import logger

from config import get_settings

settings = get_settings()


def run_evaluation() -> Dict[str, Any]:
    """
    Run RAGAS evaluation against the golden dataset.
    Uses Groq Llama 3.1 8B as the judge LLM (free).

    Returns dict with all metric scores and per-question details.
    """
    golden_path = Path(settings.golden_dataset_path)
    if not golden_path.exists():
        raise FileNotFoundError(
            f"Golden dataset not found at {golden_path}. "
            "Create it first or run: python evaluation/generate_golden_dataset.py"
        )

    dataset_raw = json.loads(golden_path.read_text())
    logger.info(f"Loaded {len(dataset_raw)} golden Q&A pairs for evaluation")

    # ── Run RAG pipeline on all questions ─────────────────
    from generation.rag_chain import RAGChain
    chain = RAGChain()

    questions, answers, contexts, ground_truths = [], [], [], []

    for item in dataset_raw:
        question = item["question"]
        ground_truth = item["ground_truth"]

        logger.info(f"Evaluating: {question[:60]}...")
        try:
            response = chain.query(question=question, user_role="admin")
            questions.append(question)
            answers.append(response.answer)
            ground_truths.append(ground_truth)
            # RAGAS expects list of context strings per question
            contexts.append([item.get("context", response.answer)])
        except Exception as e:
            logger.error(f"RAG query failed for '{question}': {e}")
            questions.append(question)
            answers.append("Error generating answer")
            ground_truths.append(ground_truth)
            contexts.append([""])

    # ── Run RAGAS metrics ─────────────────────────────────
    try:
        from ragas import evaluate
        from ragas.metrics import (
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall,
        )
        from datasets import Dataset
        from langchain_openai import ChatOpenAI

        # Use free Groq LLM as the RAGAS judge
        judge_llm = ChatOpenAI(
            model=settings.utility_llm,
            base_url="https://api.groq.com/openai/v1",
            api_key=settings.groq_api_key,
            temperature=0.0,
        )

        ragas_dataset = Dataset.from_dict({
            "question": questions,
            "answer": answers,
            "contexts": contexts,
            "ground_truth": ground_truths,
        })

        result = evaluate(
            ragas_dataset,
            metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
            llm=judge_llm,
            raise_exceptions=False,
        )

        df = result.to_pandas()
        scores = {
            "faithfulness":       round(float(df["faithfulness"].mean()), 4),
            "answer_relevancy":   round(float(df["answer_relevancy"].mean()), 4),
            "context_precision":  round(float(df["context_precision"].mean()), 4),
            "context_recall":     round(float(df["context_recall"].mean()), 4),
        }

        # Per-question detail
        per_question = df[
            ["question", "faithfulness", "answer_relevancy",
             "context_precision", "context_recall"]
        ].to_dict("records")

        # Flag low-confidence questions
        low_confidence = [
            q for q in per_question
            if q.get("faithfulness", 1) < 0.6 or q.get("answer_relevancy", 1) < 0.6
        ]

        output = {
            "timestamp": datetime.utcnow().isoformat(),
            "num_questions": len(questions),
            "scores": scores,
            "per_question": per_question,
            "low_confidence_queries": low_confidence,
            "judge_model": settings.utility_llm,
        }

        logger.success(f"RAGAS scores: {scores}")
        return output

    except ImportError:
        logger.error("RAGAS not installed. Run: pip install ragas datasets")
        return _manual_eval_fallback(questions, answers, ground_truths)
    except Exception as e:
        logger.error(f"RAGAS evaluation error: {e}")
        return {"error": str(e), "timestamp": datetime.utcnow().isoformat()}


def _manual_eval_fallback(questions, answers, ground_truths) -> Dict[str, Any]:
    """Simple keyword-overlap fallback when RAGAS is unavailable."""
    scores = []
    for q, a, gt in zip(questions, answers, ground_truths):
        gt_words = set(gt.lower().split())
        ans_words = set(a.lower().split())
        overlap = len(gt_words & ans_words) / max(len(gt_words), 1)
        scores.append({"question": q, "keyword_overlap": round(overlap, 3)})

    avg = sum(s["keyword_overlap"] for s in scores) / max(len(scores), 1)
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "note": "Fallback keyword-overlap eval (install ragas for proper metrics)",
        "avg_keyword_overlap": round(avg, 3),
        "per_question": scores,
    }


def generate_golden_dataset(output_path: str = None, num_questions_per_chunk: int = 3):
    """
    Auto-generate a golden dataset from your indexed documents
    using the utility LLM to create Q&A pairs.
    Run this once to create your evaluation dataset.
    """
    from retrieval.vectorstore import get_vectorstore
    from generation.llm import get_utility_llm
    from generation.prompts import TRAINING_DATA_TEMPLATE

    output_path = output_path or settings.golden_dataset_path
    vectorstore = get_vectorstore()
    llm = get_utility_llm()
    chain = TRAINING_DATA_TEMPLATE | llm

    collection = vectorstore._collection
    results = collection.get(include=["documents", "metadatas"])
    docs = results.get("documents", [])
    metas = results.get("metadatas", [])

    if not docs:
        logger.warning("No documents in vector store. Ingest some documents first.")
        return []

    # Sample up to 20 chunks
    import random
    sample = list(zip(docs, metas))
    random.shuffle(sample)
    sample = sample[:20]

    golden = []
    for chunk_text, meta in sample:
        try:
            response = chain.invoke({
                "n": num_questions_per_chunk,
                "chunk": chunk_text[:1000],
            })
            text = response.content if hasattr(response, "content") else str(response)
            # Strip markdown fences if present
            text = text.strip().strip("```json").strip("```").strip()
            questions = json.loads(text)

            for q in questions:
                golden.append({
                    "question": q,
                    "ground_truth": chunk_text[:500],
                    "context": chunk_text,
                    "source": meta.get("source", "unknown"),
                })
        except Exception as e:
            logger.warning(f"Failed to generate questions for chunk: {e}")

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(json.dumps(golden, indent=2))
    logger.success(f"Generated {len(golden)} golden Q&A pairs → {output_path}")
    return golden


if __name__ == "__main__":
    logger.info("Running RAGAS evaluation...")
    results = run_evaluation()
    print(json.dumps(results, indent=2))
