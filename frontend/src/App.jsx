import { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import "./App.css";

function getStatusClass(status) {
  if (status === "Healthy") return "healthy";
  if (status === "Warning") return "warning";
  return "critical";
}

function formatBytes(bytes) {
  if (bytes >= 1e9) return (bytes / 1e9).toFixed(1) + " GB";
  if (bytes >= 1e6) return (bytes / 1e6).toFixed(1) + " MB";
  if (bytes >= 1e3) return (bytes / 1e3).toFixed(1) + " KB";
  return bytes + " B";
}

function getImpactClass(impact) {
  if (impact === "High") return "critical";
  if (impact === "Medium") return "warning";
  return "healthy";
}

function formatImpact(impact) {
  if (impact <= -20) return "High impact";
  if (impact <= -10) return "Medium impact";
  return "Low impact";
}

// General example questions, always offered as starting points.
const GENERAL_QUESTIONS = [
  "Nobody can hear me on a Zoom call",
  "How do I find a file",
  "What should I name my folder",
];

// A ready-made question for each kind of issue AIMEN can detect.
const ISSUE_QUESTIONS = {
  CPU: "Why is my CPU usage high and how do I fix it?",
  Memory: "How do I free up memory (RAM)?",
  Disk: "How do I free up disk space?",
  Processes: "How do I reduce background processes?",
  "Idle Efficiency": "How do I stop background apps running while idle?",
  "Idle Memory Usage": "Why is my memory high while idle and how do I fix it?",
};

// Build the suggested-question buttons: one per non-healthy issue in the report,
// then general questions to fill out the list.
function getSuggestedQuestions(report) {
  const contextual = (report?.breakdown || [])
    .filter(item => item.status !== "Healthy" && ISSUE_QUESTIONS[item.name])
    .map(item => ISSUE_QUESTIONS[item.name]);

  const seen = new Set(contextual);
  const result = [...contextual];
  for (const q of GENERAL_QUESTIONS) {
    if (!seen.has(q)) result.push(q);
  }
  return result.slice(0, 6);
}

function App() {
  const [hasStarted, setHasStarted] = useState(false);
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedActions, setExpandedActions] = useState(new Set());
  // index -> { loading, explanation, steps, sources, error } from the /explain endpoint.
  const [explanations, setExplanations] = useState({});
  // Free-form "Ask the Guides" chat.
  const [messages, setMessages] = useState([]);   // {role, content, sources?, error?}
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const transcriptEndRef = useRef(null);

  // Auto-scroll to the newest message as the chat grows / streams.
  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Replace the last message in the list (used to grow the streaming reply).
  function updateLastMessage(patch) {
    setMessages(prev => {
      const next = [...prev];
      next[next.length - 1] = { ...next[next.length - 1], ...patch };
      return next;
    });
  }

  async function askQuestion(text) {
    const q = (text ?? question).trim();
    if (!q || asking) return;

    // Add the user's message + an empty assistant bubble we'll stream into.
    setMessages(prev => [
      ...prev,
      { role: "user", content: q },
      { role: "assistant", content: "" },
    ]);
    setQuestion("");
    setAsking(true);

    try {
      const res = await fetch("http://127.0.0.1:8000/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      if (!res.ok || !res.body) throw new Error("Failed to get an answer");

      const sources = (res.headers.get("X-Sources") || "").split(",").filter(Boolean);
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let acc = "";

      // Read the stream chunk-by-chunk, appending to the assistant bubble as it types.
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        acc += decoder.decode(value, { stream: true });
        updateLastMessage({ content: acc });
      }
      updateLastMessage({ content: acc, sources });
    } catch (err) {
      updateLastMessage({ content: `Error: ${err.message}`, error: true });
    } finally {
      setAsking(false);
    }
  }

  async function toggleAction(index, action) {
    const isOpen = expandedActions.has(index);
    setExpandedActions(prev => {
      const next = new Set(prev);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });

    // First time this action is opened, ask the backend to translate AIMEN's
    // diagnosis into a grounded explanation + steps. Skip if already fetched.
    if (!isOpen && action.concern && !explanations[index]) {
      setExplanations(prev => ({ ...prev, [index]: { loading: true } }));
      try {
        const res = await fetch("http://127.0.0.1:8000/explain", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(action.concern),
        });
        if (!res.ok) throw new Error("Failed to load explanation");
        const data = await res.json();
        setExplanations(prev => ({ ...prev, [index]: { loading: false, ...data } }));
      } catch (err) {
        setExplanations(prev => ({ ...prev, [index]: { loading: false, error: err.message } }));
      }
    }
  }

  async function fetchReport() {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("http://127.0.0.1:8000/system-report");
      if (!response.ok) throw new Error("Failed to fetch system report");
      const data = await response.json();
      setReport(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleStart() {
    setHasStarted(true);
    fetchReport();
  }

  if (!hasStarted) {
    return (
      <main id="center">
        <div className="hero">
          <h1>AIMEN</h1>
          <p>Your personal system health assistant.</p>
        </div>
        <button className="counter" onClick={handleStart}>
          Check My System
        </button>
      </main>
    );
  }

  if (loading) {
    return (
      <main id="center">
        <div className="hero">
          <h1>AIMEN</h1>
          <p>Analyzing your system...</p>
        </div>
      </main>
    );
  }

  if (error) {
    return (
      <main id="center">
        <div className="hero">
          <h1>AIMEN</h1>
          <p>Error: {error}</p>
        </div>
        <button className="counter" onClick={fetchReport}>
          Try Again
        </button>
      </main>
    );
  }

  return (
    <main id="center">
      <div className="hero">
        <h1>AIMEN System Report</h1>
        <p>Your system health, issues, and recommendations.</p>
      </div>

      <button className="counter" onClick={fetchReport}>
        Refresh Report
      </button>

      {/* TOP SECTION */}
      <section id="AIMEN-output">
        <div className="docs">
          <div className="card-header">
            <h2>Health Score</h2>
          </div>
          <p className={`score ${getStatusClass(report.status)}`}>{report.health_score}</p>
          <p className={getStatusClass(report.status)}>{report.status}</p>
        </div>

        <div>
          <div className="card-header">
            <h2>Metrics</h2>
          </div>
          <ul className="report-list-column">
            <li>CPU: {report.metrics.cpu_percent}%</li>
            <li>Memory: {report.metrics.memory_percent}%</li>
            <li>Disk: {report.metrics.disk_percent}%</li>
            <li>Bytes Sent: {formatBytes(report.metrics.bytes_sent)}</li>
            <li>Bytes Received: {formatBytes(report.metrics.bytes_recv)}</li>
            <li>Tasks Open: {report.metrics.process_count}</li>
          </ul>
        </div>
      </section>

      <div className="ticks"></div>

      {/* TOP ALERT SECTION */}
      {report.top_alert && (
        <section id="top-alert">
          <div className={`alert-box ${getStatusClass(report.top_alert.status)}`}>
            <strong>{report.top_alert.name}</strong>
            <p>{report.top_alert.message}</p>
          </div>
        </section>
      )}

      {/* TOP ACTIONS SECTION */}
      {report.top_actions && report.top_actions.length > 0 && (
        <section id="top-actions">
          <div className="docs">
            <div className="card-header">
              <h2>Top Actions</h2>
            </div>
            <ul className="report-list">
              {report.top_actions.map((action, index) => (
                <li key={index}>
                  <strong>{action.title}</strong>
                  <span className={getImpactClass(action.impact)}> — {action.impact} impact</span>
                  <br />
                  <small>{action.reason}</small>
                  {action.steps && (
                    <>
                      <br />
                      <button className="counter" onClick={() => toggleAction(index, action)}>
                        {expandedActions.has(index) ? "Hide steps" : "Show how to fix this"}
                      </button>
                      {expandedActions.has(index) && (
                        <div className="explanation">
                          {(() => {
                            const ex = explanations[index];

                            // No grounded explanation available — show AIMEN's canned steps.
                            if (!action.concern || (ex && ex.error)) {
                              return (
                                <>
                                  {ex && ex.error && (
                                    <p className="warning">
                                      <small>Couldn't reach the guides ({ex.error}) — showing default steps.</small>
                                    </p>
                                  )}
                                  <ol className="steps-list">
                                    {action.steps.map((step, i) => <li key={i}>{step}</li>)}
                                  </ol>
                                </>
                              );
                            }

                            // Waiting on the backend — fall back to canned steps meanwhile.
                            if (!ex || ex.loading) {
                              return (
                                <>
                                  <p><small><em>AIMEN AI is reading the guides…</em></small></p>
                                  <ol className="steps-list">
                                    {action.steps.map((step, i) => <li key={i}>{step}</li>)}
                                  </ol>
                                </>
                              );
                            }

                            // Grounded result from the official guides.
                            return (
                              <>
                                {ex.explanation && <p>{ex.explanation}</p>}
                                {ex.steps && ex.steps.length > 0 && (
                                  <ol className="steps-list">
                                    {ex.steps.map((step, i) => <li key={i}>{step}</li>)}
                                  </ol>
                                )}
                                {ex.sources && ex.sources.length > 0 && (
                                  <p><small>Sources: {ex.sources.join(", ")}</small></p>
                                )}
                              </>
                            );
                          })()}
                        </div>
                      )}
                    </>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}
  
      {/* SUMMARY SECTION */}
      <section id="summary">
        <div className="docs">
          <div className="card-header">
            <h2>Summary</h2>
          </div>
          <ul className="report-list">
            <li>Total Issues: {report.summary.total_issues}</li>
            <li>Top Concern: {report.summary.top_concern?.name || "None"}</li>
          </ul>
          {report.summary.top_concern && (
            <div className="top-concern">
              <p>Status: {report.summary.top_concern.status}</p>
              <p>Impact: {formatImpact(report.summary.top_concern.impact)}</p>
              <p>Message: {report.summary.top_concern.message}</p>
            </div>
          )}
        </div>
      </section>

      {/* ISSUES SECTION */}
      <section id="issues">
        <div className="docs">
          <div className="card-header">
            <h2>Issues</h2>
          </div>
          <ul className="report-list">
            {report.issues.map((issue, index) => (
              <li key={index}>{issue}</li>
            ))}
          </ul>
        </div>
      </section>

      {/* BREAKDOWN + RECOMMENDATIONS */}
      <section id="breakdown">
        <div className="docs">
          <div className="card-header">
            <h2>Breakdown</h2>
          </div>
          <ul className="report-list">
            {report.breakdown.map((item, index) => (
              <li key={index}>
                <strong>{item.name}</strong> — <span className={getStatusClass(item.status)}>{item.status}</span> ({item.value}{item.name === "Processes" ? "" : "%"})
                <br />
                <small>{item.message}</small>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <div className="card-header">
            <h2>Recommendations</h2>
          </div>
          <ul className="report-list">
            {report.recommendations.map((rec, index) => (
              <li key={index}>{rec}</li>
            ))}
          </ul>
        </div>
      </section>

      {/* ASK THE GUIDES — free-form chat + suggested questions */}
      <section id="ask-guides">
        <div className="ask-panel">
          <div className="card-header">
            <h2>Ask the Guides</h2>
          </div>
          <p className="ask-hint">
            Ask your own PC question, or tap one based on your report:
          </p>

          <div className="suggested-questions">
            {getSuggestedQuestions(report).map((q, i) => (
              <button
                key={i}
                className="counter chip"
                onClick={() => askQuestion(q)}
                disabled={asking}
              >
                {q}
              </button>
            ))}
          </div>

          {messages.length > 0 && (
            <div className="chat-transcript">
              {messages.map((m, i) => (
                <div key={i} className={`chat-row ${m.role}`}>
                  <div className="chat-avatar">{m.role === "user" ? "🧑" : "🤖"}</div>
                  <div className={`chat-bubble ${m.role}${m.error ? " error" : ""}`}>
                    {m.role === "assistant" ? (
                      m.content
                        ? <div className="md"><ReactMarkdown>{m.content}</ReactMarkdown></div>
                        : <span className="typing">● ● ●</span>
                    ) : (
                      m.content
                    )}
                    {m.sources && m.sources.length > 0 && (
                      <div className="chat-sources">
                        <small>Sources: {m.sources.join(", ")}</small>
                      </div>
                    )}
                  </div>
                </div>
              ))}
              <div ref={transcriptEndRef} />
            </div>
          )}

          <form
            className="ask-form"
            onSubmit={(e) => { e.preventDefault(); askQuestion(); }}
          >
            <input
              type="text"
              className="ask-input"
              placeholder="e.g. My PC is running slow"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button type="submit" className="counter chip" disabled={asking || !question.trim()}>
              Ask
            </button>
          </form>
        </div>
      </section>
    </main>
  );
}

export default App;
