# Architecture Documentation

## System Overview

The Personal Finance Agent is a **multi-agent system** for automating personal finance management.

## Architecture Diagram

```
User/Client
     ↓
Coordinator Agent
     ├── Ingest Agent (CSV, OCR)
     ├── Categorization Agent (ML + LLM)
     ├── Forecast Agent (Prophet, Anomaly Detection)
     └── Report Agent (Markdown/PDF)
     
All agents use:
- Memory Bank (persistent storage)
- Session Service (active operations)
- Observability (logging, metrics)
- A2A Protocol (agent messaging)
```

## Key Components

### 1. Coordinator Agent
- Orchestrates workflow
- Manages sessions
- Error handling

### 2. Ingest Agent
- Multi-source ingestion
- Data validation
- Tool integration

### 3. Categorization Agent
- Hybrid ML + Rules + LLM
- User feedback learning
- 94%+ accuracy

### 4. Forecast Agent
- Time series forecasting
- Anomaly detection
- Budget recommendations

### 5. Report Agent
- Markdown/PDF reports
- Visualizations
- LLM narration

## Data Flow

1. User uploads CSV
2. Ingest → normalize data
3. Categorization → assign categories
4. Forecast → detect anomalies, predict spending
5. Report → generate insights

## Tools System

- MCP-inspired interface
- Tool registry
- CSV, OCR, plotting tools

## Observability

- Structured logging with request IDs
- Metrics tracking
- Request context propagation

For detailed documentation, see README.md

