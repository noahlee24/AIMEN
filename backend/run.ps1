# run.ps1 - start the AIMEN backend (FastAPI + RAG) on http://127.0.0.1:8000
# Usage (from the backend folder):  .\run.ps1
#
# If you see "running scripts is disabled on this system", either enable local
# scripts once (per-user, safe):
#     Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
# or run without changing policy:
#     powershell -ExecutionPolicy Bypass -File .\run.ps1

Set-Location $PSScriptRoot                       # so rag imports + chroma_db resolve
& "$PSScriptRoot\.venv\Scripts\python.exe" -m uvicorn main:app --reload
