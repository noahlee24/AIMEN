import { useState } from "react";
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

function App() {
  const [hasStarted, setHasStarted] = useState(false);
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedActions, setExpandedActions] = useState(new Set());

  function toggleAction(index) {
    setExpandedActions(prev => {
      const next = new Set(prev);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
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
      <section id="next-steps">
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
          <ul className="report-list">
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
                      <button className="counter" onClick={() => toggleAction(index)}>
                        {expandedActions.has(index) ? "Hide steps" : "Show how to fix this"}
                      </button>
                      {expandedActions.has(index) && (
                        <ol className="steps-list">
                          {action.steps.map((step, i) => <li key={i}>{step}</li>)}
                        </ol>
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
    </main>
  );
}

export default App;
