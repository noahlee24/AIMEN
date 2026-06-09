"""
ask.py - free-form Q&A over the guides

Unlike explain.py (which translates one of AIMEN's diagnoses), this answers a
question the user TYPES themselves -- grounded only in the retrieved guide chunks.
This is the v1 "Unofficial Guide" generation behaviour, exposed as an API instead
of a Gradio UI.

`stream_answer` yields the answer token-by-token (for the live "typing" chat effect);
`answer_question` returns the whole thing at once (handy for tests).
"""

from groq import Groq

from rag.config import GROQ_API_KEY, LLM_MODEL, N_RESULTS
from rag.retrieve import retrieve

client = Groq(api_key=GROQ_API_KEY)

# The system prompt is the guardrail: it forces the model to stay grounded in the
# retrieved context and to admit when the answer isn't there -- this is what stops
# hallucination.
SYSTEM_PROMPT = (
    "You are a helpful PC-troubleshooting assistant. Answer the user's question "
    "USING ONLY the provided context from official guides. If the context does not "
    "contain the answer, say you don't know rather than guessing. Keep answers "
    "concise and step-by-step using Markdown (short intro, then a numbered list), "
    "and cite the source file(s) you used."
)


def _retrieve_context(question, k):
    """Fetch grounding chunks and assemble the labelled context block + source list."""
    hits = retrieve(question, k)
    context = "\n\n".join(f"[Source: {h['source']}]\n{h['text']}" for h in hits)
    sources = sorted({h["source"] for h in hits})
    return context, sources


def _messages(question, context):
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
    ]


def stream_answer(question, k=N_RESULTS):
    """
    Returns (sources, generator). The generator yields answer text chunks as Groq
    produces them. Sources are known up front (from retrieval), so the endpoint can
    send them in a header before the body streams.
    """
    context, sources = _retrieve_context(question, k)

    completion = client.chat.completions.create(
        model=LLM_MODEL,
        messages=_messages(question, context),
        temperature=0.2,   # low = stick close to the facts, less creative drift
        stream=True,
    )

    def gen():
        for chunk in completion:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta

    return sources, gen()


def answer_question(question, k=N_RESULTS):
    """Non-streaming convenience: return {"answer": str, "sources": [...]}."""
    context, sources = _retrieve_context(question, k)
    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=_messages(question, context),
        temperature=0.2,
    )
    return {"answer": response.choices[0].message.content, "sources": sources}


# Verification: a couple of the v1 evaluation questions end-to-end.
if __name__ == "__main__":
    for q in ["Nobody can hear me on zoom call.", "what should i name my folder"]:
        out = answer_question(q)
        print(f"Q: {q}")
        print(f"A: {out['answer']}")
        print(f"(sources: {', '.join(out['sources'])})\n{'=' * 72}")
