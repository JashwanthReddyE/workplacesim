#!/bin/bash
# Design Intent: Automate the packaging and deployment of the Company Systems MCP server
# to Google Cloud Run from the /company_mcp directory context.

# Exit immediately if a command exits with a non-zero status
set -e

echo "Starting deployment of Company Systems MCP server..."

# Navigate to the server directory
cd "$(dirname "$0")/../company_mcp"

# Run the deployment
gcloud run deploy company-mcp \
  --source . \
  --region us-central1 \
  --allow-unauthenticated

echo "Deployment completed successfully!"
