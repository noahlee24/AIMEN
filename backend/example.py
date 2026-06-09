"""
example.py - standalone demo of AIMEN + Groq

Runs AIMEN's deterministic analysis, then asks Groq to summarize and expand on
AIMEN's own recommended actions in plain English. Same provider as the /explain
layer (one SDK, one key) -- run with: python example.py
"""

from groq import Groq

from main import get_basic_metrics, analyze_metrics, get_top_actions
from rag.config import GROQ_API_KEY, LLM_MODEL

client = Groq(api_key=GROQ_API_KEY)


metrics = get_basic_metrics()
analysis = analyze_metrics(metrics)
top_concern = analysis["summary"]["top_concern"]
top_actions = get_top_actions(top_concern)

prompt = f"""
Metrics:
{metrics}

Analysis:
{analysis}

Top Concern:
{top_concern}

Top Actions:
{top_actions}

Provide:
1. Summary
2. Top 3 Actions
3. Only explain and expand on AIMEN's recommended actions. Do not create new actions.
"""


response = client.chat.completions.create(
    model=LLM_MODEL,
    messages=[{"role": "user", "content": prompt}],
    temperature=0.2,
)

print(response.choices[0].message.content)
