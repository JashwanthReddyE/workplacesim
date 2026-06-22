# Launch WorkplaceSim locally against Vertex AI using your gcloud ADC (no API key needed).
# Forces Vertex mode so a stray GEMINI_API_KEY / GOOGLE_API_KEY in your environment cannot
# hijack the run and send it to the AI Studio endpoint. Run from anywhere:  .\run_local.ps1
Set-Location $PSScriptRoot

$env:GOOGLE_GENAI_USE_VERTEXAI = "TRUE"
if (-not $env:GOOGLE_CLOUD_PROJECT)  { $env:GOOGLE_CLOUD_PROJECT  = "workplacesim" }
if (-not $env:GOOGLE_CLOUD_LOCATION) { $env:GOOGLE_CLOUD_LOCATION = "us-central1" }

# Optional: also expose the Company Systems MCP tools locally by setting MCP_SERVER_URL here.
# $env:MCP_SERVER_URL = "http://localhost:8080"

Write-Host "Launching adk web against Vertex (project=$($env:GOOGLE_CLOUD_PROJECT), location=$($env:GOOGLE_CLOUD_LOCATION))..." -ForegroundColor Cyan
& "$PSScriptRoot\.venv\Scripts\python.exe" -m google.adk.cli web agents
