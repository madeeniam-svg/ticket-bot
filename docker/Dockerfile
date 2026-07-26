FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create directories
RUN mkdir -p transcripts/output logs

# Non-root user for security
RUN useradd -r -u 1001 botuser && chown -R botuser:botuser /app
USER botuser

# Default: run the bot (override for API)
CMD ["python", "main.py"]
