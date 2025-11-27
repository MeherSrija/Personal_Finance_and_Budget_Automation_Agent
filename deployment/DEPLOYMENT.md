# Deployment Guide - Personal Finance Agent

## Quick Deploy Options

### 1. Local Development

```bash
# Setup
python -m venv .venv
.\.venv\Scripts\Activate.ps1  # Windows
# source .venv/bin/activate   # Linux/Mac

pip install -r requirements.txt

# Run
python src/agents_skeleton.py sample_data/sample_transactions.csv 3500
```

### 2. Docker

```bash
# Build
docker build -t pf-agent:latest .

# Run
docker run -v ${PWD}/output:/app/output pf-agent:latest

# Or with docker-compose
docker-compose up
```

### 3. Google Cloud Run

```bash
# Build and deploy
gcloud builds submit --tag gcr.io/PROJECT_ID/pf-agent
gcloud run deploy pf-agent \
  --image gcr.io/PROJECT_ID/pf-agent \
  --region us-central1 \
  --platform managed \
  --allow-unauthenticated
```

### 4. Environment Variables

```bash
# Optional: Enable Gemini LLM
export GEMINI_API_KEY="your-api-key"

# Optional: Configure logging
export PF_AGENT_LOG_LEVEL="INFO"
```

## Production Checklist

- [ ] Environment variables configured
- [ ] API keys secured
- [ ] Resource limits set
- [ ] Monitoring enabled
- [ ] Backups configured

For detailed deployment instructions, see the main README.md

