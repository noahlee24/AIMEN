import psutil
from enum import Enum
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from rag.explain import explain_issue
from rag.ask import stream_answer

# Create the FastAPI app instance.
# You need this object because routes get attached to it with @app.get(...)
app = FastAPI()

# Allow your React frontend to talk to FastAPI during development.
# This is what fixes the browser blocking your frontend requests.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # okay for MVP/dev; tighten later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Sources"],  # let the browser read the sources header on /ask
)

SYSTEM_PROCESSES = {
    # Windows kernel / core
    "system", "idle", "registry", "smss.exe", "csrss.exe",
    "wininit.exe", "lsass.exe", "svchost.exe", "services.exe",
    "winlogon.exe", "fontdrvhost.exe", "dwm.exe",
    # Windows shell
    "explorer.exe", "taskhostw.exe", "sihost.exe", "ctfmon.exe",
    "runtimebroker.exe", "shellexperiencehost.exe",
    # Security
    "msmpeng.exe", "securityhealthservice.exe", "securityhealthsystray.exe",
    # Audio
    "audiodg.exe",
    # Linux equivalents
    "systemd", "kthreadd", "init", "kworker", "ksoftirqd"
}

BASELINES = {
    "cpu_idle": {
        "optimal": 10,
        "acceptable": 20,
        "elevated": 30
    },
    "memory": {
        "optimal": 50,
        "acceptable": 65,
        "elevated": 75
    },
    "processes": {
        "optimal": 130,
        "acceptable": 160,
        "elevated": 200
    },
    "disk": {
        "optimal": 60,
        "acceptable": 75,
        "elevated": 85
    }
}


# Enum for centralized metric names.
# This helps avoid typos and keeps metric keys consistent.
class MetricType(str, Enum):
    CPU = "cpu_percent"
    MEMORY = "memory_percent"
    DISK = "disk_percent"
    BYTES_SENT = "bytes_sent"
    BYTES_RECV = "bytes_recv"
    PROCESSES = "process_count"  # fixed: removed accidental leading space



# Collect the raw system metrics.
# This is your low-level data collection step.
def get_basic_metrics():
    return {
        MetricType.CPU: psutil.cpu_percent(interval=1),
        MetricType.MEMORY: psutil.virtual_memory().percent,
        MetricType.DISK: psutil.disk_usage("/").percent,
        MetricType.BYTES_SENT: psutil.net_io_counters().bytes_sent,
        MetricType.BYTES_RECV: psutil.net_io_counters().bytes_recv,
        MetricType.PROCESSES: len(psutil.pids())
    }

def get_context(cpu):
    if cpu < 20:
        return "idle"
    elif cpu < 50:
        return "light"
    else:
        return "active"
# Analyze the metrics and turn them into product-friendly output.
# This is where your app starts becoming useful instead of just descriptive.
def analyze_metrics(metrics):
    issues = []
    breakdown = []
    health_score = 100

    # These weights let some metrics affect the score more than others.
    # For now, keep them simple.
    weights = {
        "CPU": 0.3,
        "Memory": 0.3,
        "Disk": 0.3,
        "Processes": 1.0
    }

    # -----------------------------
    # Initialize components
    # -----------------------------
    cpu = metrics[MetricType.CPU]
    processes = metrics[MetricType.PROCESSES]
    memory = metrics[MetricType.MEMORY]
    disk = metrics[MetricType.DISK]
    context = get_context(cpu)



    # -----------------------------
    # If idle analsys
    # -----------------------------
    if context == "idle":
        if processes > 160:
            issues.append("Your system is idle, but many background processes are running.")
            breakdown.append({
                "name": "Idle Efficiency",
                "value": processes,
                "status": "Warning",
                "impact": -5,
                "message": "Your system is idle, but many background processes are running."
            })
            health_score -= 5
        if memory > 70:
            issues.append("Memory usage is high despite low activity.")
            breakdown.append({
                "name": "Idle Memory Usage",
                "value": memory,
                "status": "Warning",
                "impact": -5,
                "message": "Memory usage is elevated even while the system appears idle."
            })
            health_score -= 5
            



    # -----------------------------
    # Process count analysis
    # -----------------------------
    if processes > 180:
        issues.append("Background process count is very high.")
        breakdown.append({
            "name": "Processes",
            "value": processes,
            "status": "Critical",
            "impact": -20 * weights["Processes"],
            "message": "Too many background processes are running."
        })
        health_score -= 20 * weights["Processes"]
    else:
        breakdown.append({
            "name": "Processes",
            "value": processes,
            "status": "Healthy",
            "impact": 0,
            "message": "Background process count is normal."
        })

    # -----------------------------
    # CPU analysis
    # -----------------------------
    if cpu > 85:
        issues.append("CPU usage is very high.")
        breakdown.append({
            "name": "CPU",
            "value": cpu,
            "status": "Critical",
            "impact": -20 * weights["CPU"],
            "message": "CPU usage is very high."
        })
        health_score -= 20 * weights["CPU"]
    elif cpu > 70:
        issues.append("CPU usage is moderately high.")
        breakdown.append({
            "name": "CPU",
            "value": cpu,
            "status": "Warning",
            "impact": -10 * weights["CPU"],
            "message": "CPU usage is moderately high."
        })
        health_score -= 10 * weights["CPU"]
    else:
        breakdown.append({
            "name": "CPU",
            "value": cpu,
            "status": "Healthy",
            "impact": 0,
            "message": "CPU usage is normal."
        })


    # -----------------------------
    # Memory analysis
    # -----------------------------
    if memory > 85:
        issues.append("Memory usage is very high.")
        breakdown.append({
            "name": "Memory",
            "value": memory,
            "status": "Critical",
            "impact": -20 * weights["Memory"],
            "message": "Memory usage is very high."
        })
        health_score -= 20 * weights["Memory"]
    elif memory > 70:
        issues.append("Memory usage is moderately high.")
        breakdown.append({
            "name": "Memory",
            "value": memory,
            "status": "Warning",
            "impact": -10 * weights["Memory"],
            "message": "Memory usage is moderately high."
        })
        health_score -= 10 * weights["Memory"]
    else:
        breakdown.append({
            "name": "Memory",
            "value": memory,
            "status": "Healthy",
            "impact": 0,
            "message": "Memory usage is normal."
        })

    # -----------------------------
    # Disk analysis
    # -----------------------------
    if disk > 90:
        issues.append("Disk usage is critical.")
        breakdown.append({
            "name": "Disk",
            "value": disk,
            "status": "Critical",
            "impact": -25 * weights["Disk"],
            "message": "Disk usage is very high."
        })
        health_score -= 25 * weights["Disk"]
    elif disk > 75:
        issues.append("Disk usage is getting high.")
        breakdown.append({
            "name": "Disk",
            "value": disk,
            "status": "Warning",
            "impact": -10 * weights["Disk"],
            "message": "Disk usage is getting high."
        })
        health_score -= 10 * weights["Disk"]
    else:
        breakdown.append({
            "name": "Disk",
            "value": disk,
            "status": "Healthy",
            "impact": 0,
            "message": "Disk usage is normal."
        })

    # If nothing went wrong, say so clearly.
    if not issues:
        issues.append("System looks healthy.")

    # Prevent score from dropping below 0.
    final_score = max(health_score, 0)

    # Convert score into a simple overall status for the UI.
    if final_score >= 85:
        overall_status = "Healthy"
    elif final_score >= 60:
        overall_status = "Warning"
    else:
        overall_status = "Critical"

    # Find the worst breakdown item by most negative impact.
    negative_items = [item for item in breakdown if item["impact"] < 0]
    top_concern = min(negative_items, key=lambda x: x["impact"]) if negative_items else None

    return {
        "health_score": final_score,
        "status": overall_status,
        "issues": issues,
        "breakdown": breakdown,
        "summary": {
            "total_issues": 0 if issues == ["System looks healthy."] else len(issues),
            "top_concern": top_concern,
            "final_health_score": final_score
        }
    }


def build_top_alert(top_concern):
    if not top_concern:
        return None
    messages = {
        "CPU":               "CPU usage is elevated — close heavy applications to improve responsiveness.",
        "Memory":            "Memory pressure is high — close unused apps to free up RAM.",
        "Disk":              "Disk usage is getting critical — clean up files to prevent slowdowns.",
        "Processes":         "Too many background processes are running — this is slowing your system down.",
        "Idle Efficiency":   "Many background processes are active even while your system appears idle.",
        "Idle Memory Usage": "Memory is elevated despite low activity — something may be leaking memory."
    }
    return {
        "name": top_concern["name"],
        "status": top_concern["status"],
        "message": messages.get(top_concern["name"], top_concern["message"])
    }


# Turn detected issues into user-facing recommendations.
# This is what makes the app feel like an assistant instead of a dashboard.
def provide_recommendations(issues):
    recommendations = []

    for issue in issues:
        if issue == "System looks healthy.":
            recommendations.append("No immediate action is needed. Your system looks stable.")
        elif issue == "Background process count is very high.":
            recommendations.append("Close unnecessary background apps and disable unneeded startup programs.")
        elif issue == "CPU usage is very high.":
            recommendations.append("Close heavy applications and check for tasks using too much CPU.")
        elif issue == "CPU usage is moderately high.":
            recommendations.append("Monitor CPU usage and reduce unnecessary active programs.")
        elif issue == "Memory usage is very high.":
            recommendations.append("Close memory-heavy apps or restart the system to free up RAM.")
        elif issue == "Memory usage is moderately high.":
            recommendations.append("Monitor memory usage and close apps you are not using.")
        elif issue == "Disk usage is critical.":
            recommendations.append("Free up disk space soon to prevent slowdowns and storage issues.")
        elif issue == "Disk usage is getting high.":
            recommendations.append("Clean up files and uninstall unused programs to recover storage.")

    # Optional: remove duplicates if multiple rules generate similar advice.
    return list(dict.fromkeys(recommendations))


def get_steps(process_name, metric, value):
    return [
        "Press Ctrl + Shift + Esc to open Task Manager.",
        "Click the 'Processes' tab at the top.",
        f"Find '{process_name}' in the list — it is using {value}% of your {metric}.",
        "Right-click it and select 'End Task'.",
        "Click 'End Task' again if a confirmation prompt appears."
    ]


# Map an action back to the AIMEN "concern" it addresses, so the /explain layer can
# build the right guide query. process metric -> the diagnosis name used in QUERY_BY_NAME.
METRIC_LABEL = {"cpu": "CPU", "memory": "Memory"}
IMPACT_STATUS = {"High": "Critical", "Medium": "Warning", "Low": "Healthy"}


def get_top_actions(top_concern=None):
    system_actions = []

    if top_concern and top_concern["name"] == "Processes":
        system_actions.append({
            "title": "Reduce background processes",
            "impact": "High",
            "reason": "Your system has too many background processes running at once.",
            "steps": [
                "Press Ctrl + Shift + Esc to open Task Manager.",
                "Click the 'Startup apps' tab at the top.",
                "Look for apps you don't use daily — right-click and select 'Disable'.",
                "Restart your computer to apply the changes.",
                "Check the 'Processes' tab after restart to see the count drop."
            ],
            # What AIMEN diagnosed -> the /explain layer grounds steps against this.
            "concern": {
                "name": "Processes",
                "value": top_concern.get("value"),
                "status": top_concern.get("status"),
                "message": top_concern.get("message"),
            },
        })

    candidates = []
    for proc in psutil.process_iter(["name", "memory_percent", "cpu_percent"]):
        try:
            name = proc.info["name"] or ""
            if name.lower() in SYSTEM_PROCESSES:
                continue
            mem = proc.info["memory_percent"] or 0
            cpu = proc.info["cpu_percent"] or 0
            if mem > 0.5 or cpu > 1.0:
                candidates.append({"name": name, "memory_percent": mem, "cpu_percent": cpu})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    candidates.sort(key=lambda x: x["memory_percent"], reverse=True)

    process_actions = []
    seen = set()
    for proc in candidates:
        if proc["name"] in seen:
            continue
        seen.add(proc["name"])

        mem = round(proc["memory_percent"], 1)
        cpu = round(proc["cpu_percent"], 1)
        primary_metric = "memory" if mem >= cpu else "cpu"
        primary_value = mem if primary_metric == "memory" else cpu

        if primary_value >= 10:
            impact = "High"
        elif primary_value >= 3:
            impact = "Medium"
        else:
            impact = "Low"

        process_actions.append({
            "title": f"Close {proc['name']}",
            "impact": impact,
            "reason": f"{proc['name']} is using {primary_value}% {primary_metric}.",
            "steps": get_steps(proc["name"], primary_metric, primary_value),
            # Tie this action to the CPU/Memory diagnosis it relieves, so /explain
            # retrieves the matching guide (e.g. the RAM or CPU performance guide).
            "concern": {
                "name": METRIC_LABEL[primary_metric],
                "value": primary_value,
                "status": IMPACT_STATUS[impact],
                "message": f"{proc['name']} is using {primary_value}% {primary_metric}.",
            },
        })

        if len(process_actions) == 3:
            break

    return (system_actions + process_actions)[:3]


# Debug/test endpoint.
# Keep this if you want a quick way to inspect raw metrics only.
@app.get("/metrics/basic")
def basic_metrics():
    return get_basic_metrics()


# Main endpoint for the frontend.
# This is the single route your React app should use for the MVP.
@app.get("/system-report")
def system_report():
    metrics = get_basic_metrics()
    analysis = analyze_metrics(metrics)
    recommendations = provide_recommendations(analysis["issues"])

    # Flatten the response a bit so the frontend can read it more easily.
    # This avoids nesting everything too deeply under "system_report".
    top_concern = analysis["summary"]["top_concern"]
    return {
        "metrics": metrics,
        "health_score": analysis["health_score"],
        "status": analysis["status"],
        "issues": analysis["issues"],
        "breakdown": analysis["breakdown"],
        "summary": analysis["summary"],
        "recommendations": recommendations,
        "top_alert": build_top_alert(top_concern),
        "top_actions": get_top_actions(top_concern)
    }


# One AIMEN diagnosis, as sent by the frontend when the user clicks "Show how to fix this".
class Concern(BaseModel):
    name: str
    value: float | int | None = None
    status: str | None = None
    message: str | None = None


# RAG translation layer: AIMEN already decided WHAT is wrong; this turns that diagnosis
# into a plain-English explanation + fix-it steps grounded in the official guides.
@app.post("/explain")
def explain(concern: Concern):
    return explain_issue(concern.model_dump())


# A free-form question the user types into the "Ask the Guides" chat.
class Question(BaseModel):
    question: str


# Free-form Q&A: stream the answer token-by-token (the "typing" chat effect),
# grounded only in the guides. Sources go in the X-Sources header since they're
# known before the body streams.
@app.post("/ask")
def ask(payload: Question):
    sources, gen = stream_answer(payload.question)
    return StreamingResponse(
        gen,
        media_type="text/plain",
        headers={"X-Sources": ",".join(sources)},
    )