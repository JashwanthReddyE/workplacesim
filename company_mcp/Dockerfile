# Use official lightweight Python image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install dependencies directly to ensure the build remains self-contained 
# inside /company_mcp when deployed using gcloud run deploy.
RUN pip install --no-cache-dir \
    "google-cloud-storage>=2.10.0" \
    "mcp>=1.0.0" \
    "pyyaml>=6.0"

# Copy the server source code
COPY server.py /app/

# Expose the default port for Cloud Run
EXPOSE 8080

# Run the server using python
CMD ["python", "server.py"]
