# WorkplaceSim — Reproduce From Scratch

Ordered commands to stand up the entire system on a clean Google Cloud project. Commands are
written to run as-is in **PowerShell** (Windows) or bash; where a step ships as a bash script
(`*.sh`), the inline `gcloud` equivalent is given so PowerShell users don't need Git Bash.

Set these once at the top of your shell.

**PowerShell**
```powershell
$env:GOOGLE_CLOUD_PROJECT = "YOUR_PROJECT_ID"
$env:GOOGLE_CLOUD_LOCATION = "us-central1"
$env:SCENARIO_BUCKET = "YOUR_PROJECT_ID-scenarios"
$env:STAGING_BUCKET  = "gs://YOUR_PROJECT_ID-staging"
$env:ACTIVE_SCENARIO_ID = "data_engineer"
```
**bash**
```bash
export GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID GOOGLE_CLOUD_LOCATION=us-central1
export SCENARIO_BUCKET=YOUR_PROJECT_ID-scenarios STAGING_BUCKET=gs://YOUR_PROJECT_ID-staging
export ACTIVE_SCENARIO_ID=data_engineer
```

---

## 0. Prerequisites
- Billing linked to the project; your account has `roles/owner` or the equivalent admin roles.
- `gcloud` authenticated: `gcloud auth login` then `gcloud config set project $env:GOOGLE_CLOUD_PROJECT`.
- Python 3.11 with deps installed locally: `pip install -e .`

## 1. Enable APIs (single line)
```
gcloud services enable aiplatform.googleapis.com run.googleapis.com secretmanager.googleapis.com storage.googleapis.com firestore.googleapis.com modelarmor.googleapis.com
```

## 2. Create buckets and upload scenario packs
```
gcloud storage buckets create gs://$env:SCENARIO_BUCKET --location=$env:GOOGLE_CLOUD_LOCATION
gcloud storage buckets create $env:STAGING_BUCKET --location=$env:GOOGLE_CLOUD_LOCATION
gcloud storage cp scenarios/*.yaml gs://$env:SCENARIO_BUCKET/
```
The MCP server and the agent both read the active pack as `gs://$SCENARIO_BUCKET/$ACTIVE_SCENARIO_ID.yaml`.

## 3. (Optional) Create secrets
Only if a scenario or integration needs one. No secrets are required for the DE pack.
```
echo "SECRET_VALUE" | gcloud secrets create some-secret --data-file=-
gcloud secrets add-iam-policy-binding some-secret --member="serviceAccount:SERVICE_ACCOUNT" --role="roles/secretmanager.secretAccessor"
```

## 4. (Optional) Create a Model Armor template and export its id
```
gcloud model-armor templates create workplacesim-armor --location=$env:GOOGLE_CLOUD_LOCATION --rai-settings-filters="dangerous,harassment,hate-speech,sexually-explicit" --pi-and-jailbreak-filter-settings-enforcement=enabled
$env:MODEL_ARMOR_TEMPLATE = "workplacesim-armor"
```

## 5. Deploy the Company Systems MCP server to Cloud Run
The server reads the active pack from Cloud Storage, so pass the bucket + scenario id as env vars.
```
gcloud run deploy company-mcp --source company_mcp --region $env:GOOGLE_CLOUD_LOCATION --allow-unauthenticated --set-env-vars SCENARIO_BUCKET=$env:SCENARIO_BUCKET,ACTIVE_SCENARIO_ID=$env:ACTIVE_SCENARIO_ID
```
Capture the printed service URL:
```
$env:MCP_SERVER_URL = (gcloud run services describe company-mcp --region $env:GOOGLE_CLOUD_LOCATION --format="value(status.url)")
```
(bash equivalent of the helper script: `bash deploy/deploy_mcp.sh`, then read the URL.)

## 6. Deploy the agent to Vertex AI Agent Engine
```
python deploy/deploy_agent.py --project $env:GOOGLE_CLOUD_PROJECT --location $env:GOOGLE_CLOUD_LOCATION --staging-bucket $env:STAGING_BUCKET --mcp-url $env:MCP_SERVER_URL --scenario-bucket $env:SCENARIO_BUCKET --scenario-id $env:ACTIVE_SCENARIO_ID
```
Copy the printed `Resource name` (`projects/.../reasoningEngines/NNN`).

## 7. Smoke test the deployed agent
```
python deploy/smoke_test.py --resource-name "projects/.../reasoningEngines/NNN" --message "Hi, I'm the new data engineer. Show me the brief and who I can talk to."
```
You should see the Coordinator greet you, present the brief, and list the four stakeholders.

## 8. Deploy the Interactive Web UI to Cloud Run
To allow users to access the simulator via a web browser, deploy the FastAPI backend and HTML5 frontend to Cloud Run.

### 8.1 Grant Required IAM Roles to Compute Service Account
The container executes Vertex AI predictions in-process, which requires the `roles/aiplatform.user` (Vertex AI User) role. Ensure the default compute service account has this role:
```powershell
# Get your project's project number
$PROJECT_NUMBER = (gcloud projects describe $env:GOOGLE_CLOUD_PROJECT --format="value(projectNumber)")
$COMPUTE_SA = "${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

# Grant Vertex AI User role
gcloud projects add-iam-policy-binding $env:GOOGLE_CLOUD_PROJECT --member="serviceAccount:$COMPUTE_SA" --role="roles/aiplatform.user"
```

### 8.2 Build and Deploy UI Container
Deploy using the source directory (uses `Dockerfile` in root):
```powershell
gcloud run deploy workplacesim-ui `
  --source . `
  --region $env:GOOGLE_CLOUD_LOCATION `
  --allow-unauthenticated `
  --set-env-vars SCENARIO_BUCKET=$env:SCENARIO_BUCKET,ACTIVE_SCENARIO_ID=$env:ACTIVE_SCENARIO_ID,MCP_SERVER_URL=$env:MCP_SERVER_URL,STAGING_BUCKET=$env:STAGING_BUCKET,GOOGLE_CLOUD_PROJECT=$env:GOOGLE_CLOUD_PROJECT
```
Once complete, open the printed Service URL in your browser to interact with the multi-agent system.

---

## Local development (no cloud)
```
adk web agents          # interactive chat against the local DE pack (set GOOGLE_API_KEY for AI Studio)
pytest -q               # full offline suite: MCP tools, context isolation, skills, coach, security
```

## Release gate — no secrets in the tree
```
git grep -nE "AIza[0-9A-Za-z_\-]{20}|-----BEGIN|api[_-]?key\s*=\s*['\"]" ; echo "exit=$LASTEXITCODE (1 = clean / no matches)"
```

## Switching scenarios (configurability proof)
Change one variable, re-point the services — zero code changes:
```
$env:ACTIVE_SCENARIO_ID = "ai_engineer"   # or software_engineer
gcloud run services update company-mcp --region $env:GOOGLE_CLOUD_LOCATION --update-env-vars ACTIVE_SCENARIO_ID=$env:ACTIVE_SCENARIO_ID
gcloud run services update workplacesim-ui --region $env:GOOGLE_CLOUD_LOCATION --update-env-vars ACTIVE_SCENARIO_ID=$env:ACTIVE_SCENARIO_ID
python deploy/deploy_agent.py --scenario-id $env:ACTIVE_SCENARIO_ID --mcp-url $env:MCP_SERVER_URL --staging-bucket $env:STAGING_BUCKET
```
