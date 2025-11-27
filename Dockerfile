FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/
COPY sample_data/ ./sample_data/

# Create necessary directories
RUN mkdir -p /app/output /app/data

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PF_AGENT_LOG_LEVEL=INFO
ENV PF_AGENT_MEMORY_PATH=/app/memory_store.json

# Create non-root user
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import sys; sys.exit(0)"

# Default command - run with sample data
CMD ["python", "src/agents_skeleton.py", "sample_data/sample_transactions.csv", "3500"]

