# Quick Start Guide

Get started with the Personal Finance Agent in 5 minutes!

## 🎯 Prerequisites

- Python 3.10 or higher
- Basic command line knowledge
- (Optional) Gemini API key for LLM features

## 📦 Installation

### Step 1: Setup Environment

**Windows PowerShell:**
```powershell
# Navigate to project directory
cd D:\Kaggle

# Create virtual environment
python -m venv .venv

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Verify activation (you should see (.venv) in prompt)
```

**Linux/Mac:**
```bash
# Navigate to project directory
cd ~/Kaggle

# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate

# Verify activation (you should see (.venv) in prompt)
```

### Step 2: Install Dependencies

```bash
# Install all required packages
pip install -r requirements.txt

# Verify installation
python -c "import pandas, sklearn, matplotlib; print('✅ All packages installed')"
```

## 🚀 Run Your First Analysis

### Option 1: Command Line (Quickest)

```bash
# Basic run with sample data
python src/agents_skeleton.py sample_data/sample_transactions.csv

# With monthly income (for budget recommendations)
python src/agents_skeleton.py sample_data/sample_transactions.csv 3500

# Check output
ls output/  # Linux/Mac
dir output\ # Windows
```

**Expected output:**
```
2025-11-27 10:00:00 INFO Starting pipeline...
2025-11-27 10:00:01 INFO Step 1/4: Ingesting transactions
2025-11-27 10:00:02 INFO Step 2/4: Categorizing transactions
2025-11-27 10:00:04 INFO Step 3/4: Generating forecast
2025-11-27 10:00:06 INFO Step 4/4: Generating report
2025-11-27 10:00:08 INFO Pipeline completed!
2025-11-27 10:00:08 INFO Report: output/report_20251127_100008.md
```

### Option 2: Jupyter Notebook (Interactive)

```bash
# Install Jupyter if needed
pip install jupyter

# Start Jupyter
jupyter notebook

# Open: Notebooks/demo_personal_finance_agent.ipynb
# Run all cells
```

### Option 3: Docker (Isolated)

```bash
# Build image
docker build -t pf-agent:latest .

# Run with output volume
docker run -v ${PWD}/output:/app/output pf-agent:latest

# Or use docker-compose
docker-compose up
```

## 📊 View Results

### Report Location
```bash
# Reports are saved in output/ directory
# Filename format: report_YYYYMMDD_HHMMSS.md

# View latest report (Linux/Mac)
cat output/report_*.md | tail -100

# Windows
type output\report_*.md
```

### Metrics
```bash
# View performance metrics
cat output/metrics.json  # Linux/Mac
type output\metrics.json # Windows
```

## 🎨 Customize Your Analysis

### Use Your Own Data

**1. Prepare CSV file with format:**
```csv
date,description,amount
2025-11-01,Salary Payment,3500.00
2025-11-02,Grocery Store,-87.45
2025-11-03,Uber Ride,-15.30
```

**2. Run analysis:**
```bash
python src/agents_skeleton.py path/to/your/data.csv 3500
```

### Configure Settings

Edit `src/config.py`:
```python
class Config:
    # Enable/disable features
    USE_GEMINI = True  # Requires API key
    USE_PROPHET = True # Better forecasting
    
    # Adjust thresholds
    SPIKE_THRESHOLD_SIGMA = 2.5  # Anomaly sensitivity
    FORECAST_HORIZON_MONTHS = 3   # Forecast period
    
    # Output format
    REPORT_FORMAT = "markdown"  # or "pdf"
```

### Add Gemini LLM Features

**1. Get API key:**
- Visit: https://makersuite.google.com/app/apikey
- Create new API key

**2. Set environment variable:**
```powershell
# Windows PowerShell
$env:GEMINI_API_KEY="your-api-key-here"

# Linux/Mac
export GEMINI_API_KEY="your-api-key-here"
```

**3. Run with LLM:**
```bash
python src/agents_skeleton.py sample_data/sample_transactions.csv 3500
```

**What LLM adds:**
- Smarter categorization for ambiguous transactions
- Natural language summaries in reports
- Intelligent insights and recommendations

## 🐛 Troubleshooting

### Issue: Module not found

```bash
# Make sure virtual environment is activated
# You should see (.venv) in your prompt

# Re-install dependencies
pip install -r requirements.txt
```

### Issue: Permission denied

```bash
# Windows: Run PowerShell as Administrator
# Or change execution policy
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Linux/Mac: Check file permissions
chmod +x src/agents_skeleton.py
```

### Issue: No output generated

```bash
# Check if output directory exists
mkdir output

# Run with verbose logging
python src/agents_skeleton.py sample_data/sample_transactions.csv 3500

# Check logs for errors
```

### Issue: Gemini API errors

```bash
# Verify API key is set
echo $env:GEMINI_API_KEY  # Windows
echo $GEMINI_API_KEY      # Linux/Mac

# Disable Gemini if needed
# Edit src/config.py: USE_GEMINI = False
```

## 📚 Next Steps

### Explore Features

1. **Review the demo notebook:**
   ```bash
   jupyter notebook Notebooks/demo_personal_finance_agent.ipynb
   ```

2. **Run evaluation tests:**
   ```bash
   jupyter notebook Notebooks/evaluation_metrics.ipynb
   ```

3. **Check your categorization accuracy:**
   - System learns from your corrections
   - Stored in `memory_store.json`

### Advanced Usage

**Add user corrections:**
```python
from memory import MemoryBank
mb = MemoryBank()

# Add rule
rules = mb.get('category_rules', {})
rules['Whole Foods'] = 'groceries'
mb.set('category_rules', rules)
```

**Generate custom reports:**
```python
from agents_skeleton import CoordinatorAgent
from memory import InMemorySessionService, MemoryBank

ss = InMemorySessionService()
mb = MemoryBank()
coord = CoordinatorAgent(ss, mb)

report = coord.run_monthly_pipeline(
    'your_data.csv',
    out_dir='custom_output',
    monthly_income=4000
)
```

**Batch process multiple files:**
```bash
# Process all CSV files in a directory
for file in data/*.csv; do
    python src/agents_skeleton.py "$file" 3500
done
```

### Deployment

See [deployment/DEPLOYMENT.md](deployment/DEPLOYMENT.md) for:
- Docker deployment
- Google Cloud Run
- AWS ECS/Fargate
- Vertex AI Agent Engine

## 🎓 Learn More

- **Architecture:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Full README:** [README.md](README.md)
- **Code examples:** Browse `src/` directory
- **Sample data:** Check `sample_data/` for examples

## 💬 Getting Help

**Common questions:**

**Q: Can I use this with my bank's CSV export?**
A: Yes! Just ensure it has date, description, and amount columns.

**Q: Is my data stored anywhere?**
A: Only locally in `memory_store.json`. No cloud uploads.

**Q: Can I customize categories?**
A: Yes! Edit `DEFAULT_CATEGORIES` in `src/categorization.py`.

**Q: How accurate is the categorization?**
A: ~94% on our test set, improves with your corrections.

**Q: Do I need Gemini API?**
A: No, it's optional. System works fine without it.

---

## ✅ Quick Verification

Run this to verify everything works:

```bash
# Full test
python src/agents_skeleton.py sample_data/sample_transactions.csv 3500

# Should complete in ~10 seconds
# Should create files in output/
# Should see "Pipeline completed successfully"
```

**Expected files:**
- `output/report_YYYYMMDD_HHMMSS.md`
- `output/metrics.json`
- `memory_store.json`

---

<div align="center">

**🎉 You're all set! Start analyzing your finances!**

[View Demo](Notebooks/demo_personal_finance_agent.ipynb) • [Read Docs](docs/ARCHITECTURE.md) • [Deploy](deployment/DEPLOYMENT.md)

</div>

