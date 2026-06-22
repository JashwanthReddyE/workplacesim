# Use official lightweight Python image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy all source files
COPY . /app

# Install dependencies and the package
RUN pip install --no-cache-dir .

# Expose the default port for Cloud Run
EXPOSE 8080

# Run the UI server
CMD ["python", "deploy/ui_server.py"]
