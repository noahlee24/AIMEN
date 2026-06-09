"""
explain.py - AIMEN's translation layer

AIMEN (the psutil monitor in main.py) decides WHAT is wrong. This module is the
translator: it takes one of AIMEN's diagnoses, pulls the relevant chunks from the
official guides, and asks Groq to (a) restate the diagnosis in plain language and
(b) give fix-it steps GROUNDED ONLY in those guide chunks.

The diagnosis is never invented here -- it comes from AIMEN. The guide grounding is
what stops the model from hallucinating made-up fixes.
"""

import json

from groq import Groq

from rag.config import GROQ_API_KEY, LLM_MODEL, N_RESULTS
from rag.retrieve import retrieve

client = Groq(api_key=GROQ_API_KEY)

# AIMEN reports concerns by a short `name` (set in main.py's breakdown/top_concern).
# Each name maps to a richer retrieval query so we fetch the most relevant guide
# chunks. Falls back to the concern's own message if the name isn't mapped.
QUERY_BY_NAME = {
    "CPU": "high CPU usage slow computer performance close heavy apps task manager",
    "Memory": "high memory RAM usage free up memory close apps",
    "Disk": "free up disk space storage full clean up files",
    "Processes": "too many background processes startup apps disable task manager",
    "Idle Efficiency": "many background processes running while idle disable startup apps",
    "Idle Memory Usage": "memory usage high while idle memory leak free up RAM",
}

SYSTEM_PROMPT = (
    "You are the explanation layer for AIMEN, a PC system-health monitor. AIMEN has "
    "already diagnosed an issue on the user's computer -- your job is NOT to re-diagnose "
    "it, but to translate it for a non-technical user. "
    "First, explain in plain, friendly terms what the diagnosis means and why it matters. "
    "Then give concise, numbered, step-by-step instructions to fix it, USING ONLY the "
    "provided guide excerpts. If the excerpts don't cover the fix, say so honestly rather "
    "than inventing steps. "
    'Respond as JSON with exactly two keys: "explanation" (a short plain-English paragraph) '
    'and "steps" (an array of short step strings).'
)


def explain_issue(concern, k=N_RESULTS):
    """
    Translate one AIMEN diagnosis into a grounded, plain-English explanation + steps.

    `concern` is a dict like:
        {"name": "CPU", "value": 92, "status": "Critical",
         "message": "CPU usage is very high."}

    Returns:
        {"explanation": str, "steps": [str, ...], "sources": [filename, ...]}
    """
    name = (concern.get("name") or "").strip()
    message = concern.get("message") or ""
    value = concern.get("value")

    # Build the retrieval query from the diagnosis, then fetch grounding chunks.
    query = QUERY_BY_NAME.get(name, message or name)
    hits = retrieve(query, k)

    # Stitch the retrieved chunks into one context block, labelled by source.
    context = "\n\n".join(
        f"[Source: {h['source']}]\n{h['text']}" for h in hits
    )

    # Hand AIMEN's diagnosis + the guide context to the model.
    diagnosis = f"{name}: {message}"
    if value is not None:
        diagnosis += f" (measured value: {value})"

    user_message = (
        f"AIMEN diagnosis: {diagnosis}\n\n"
        f"Guide excerpts:\n{context}\n\n"
        f"Explain this diagnosis and how to fix it."
    )

    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.2,   # low = stick close to the facts, less creative drift
        response_format={"type": "json_object"},
    )

    # Parse the JSON the model returned. Be defensive: if anything is off, fall back
    # to surfacing the raw text as the explanation rather than crashing the endpoint.
    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
        explanation = data.get("explanation", "")
        steps = data.get("steps", [])
        if not isinstance(steps, list):
            steps = [str(steps)]
    except (json.JSONDecodeError, TypeError):
        explanation = raw
        steps = []

    # Sources come from the retrieval metadata, not the model -- so they're always
    # the guides we actually grounded on, never something the LLM made up.
    sources = sorted({h["source"] for h in hits})

    return {"explanation": explanation, "steps": steps, "sources": sources}


# Verification: run a couple of AIMEN-style concerns end-to-end.
if __name__ == "__main__":
    samples = [
        {"name": "CPU", "value": 92, "status": "Critical",
         "message": "CPU usage is very high."},
        {"name": "Disk", "value": 94, "status": "Critical",
         "message": "Disk usage is critical."},
    ]
    for c in samples:
        result = explain_issue(c)
        print(f"== {c['name']} ==")
        print("Explanation:", result["explanation"])
        print("Steps:", result["steps"])
        print("Sources:", result["sources"])
        print("=" * 72)
