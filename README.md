# DataForge

> A scalable API that auto-profiles any CSV dataset, synthesizes optimized cleaning code, and executes it locally or distributed, using AI only for semantic inference.

## Features

- **Intelligent Inspection**: Fast column/type/missing profiling via Polars
- **Semantic Mapping (AI)**: One Claude MCP call maps unknown columns to standardized schema
- **Deterministic Codegen**: Template-driven Python cleaning scripts—no hallucination
- **Automated Validation**: Dry-run + schema checks before full execution
- **Efficient Execution**: Runs locally or distributed (Ray/Dask) with chunked I/O
- **Multi-Dataset Fusion**: Auto-detect compatible schemas and merge datasets intelligently
- **EDA + Report**: Pre/post-clean summaries, stats, and visual profiling
- **API-First Design**: RESTful endpoints for all operations

## Architecture

```
DataForge/
├── app/
│   ├── api/           # FastAPI routes
│   ├── core/          # Core processing engines
│   │   ├── profiler.py        # Polars-based profiling
│   │   ├── code_generator.py  # Template-driven codegen
│   │   ├── executor.py        # Local/distributed execution
│   │   ├── fusion.py          # Multi-dataset merging
│   │   └── reporter.py        # EDA & reporting
│   ├── ai/            # AI inference layer
│   │   └── semantic_mapper.py # Claude MCP integration
│   ├── models/        # Pydantic models
│   └── utils/         # Utilities
├── data/              # Storage (uploads, outputs, jobs)
├── logs/              # Application logs
├── config.py          # Configuration
└── main.py            # Application entry point
```

## Quick Start

### 1. Installation

```bash
# Clone repository
git clone <repository-url>
cd DataForge

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

Edit `.env` with your settings:
- Add your `ANTHROPIC_API_KEY` for AI semantic mapping
- Configure Dask/Ray settings for distributed execution
- Adjust resource limits as needed

### 3. Run the API

```bash
python main.py
```

The API will be available at `http://localhost:8000`

Interactive docs: `http://localhost:8000/docs`

## API Endpoints

### 1. Upload CSV
```bash
POST /api/v1/upload
```
Upload a CSV file for processing.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/v1/upload" \
  -F "file=@data.csv"
```

### 2. Inspect Dataset
```bash
POST /api/v1/inspect
```
Fast profiling with Polars - get stats, types, missing values, data quality metrics.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/v1/inspect" \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "data/uploads/file_abc123_data.csv",
    "sample_size": 10000,
    "include_correlations": true
  }'
```

### 3. Map Schema (AI)
```bash
POST /api/v1/map
```
AI-powered semantic column mapping using Claude.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/v1/map?file_path=data/uploads/file_abc123_data.csv"
```

### 4. Generate Cleaning Code
```bash
POST /api/v1/generate-code
```
Generate deterministic, template-driven cleaning code.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/v1/generate-code" \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "data/uploads/file_abc123_data.csv",
    "handle_missing": "drop",
    "remove_duplicates": true,
    "outlier_detection": "iqr",
    "optimize_for": "speed"
  }'
```

### 5. Run Cleaning Code
```bash
POST /api/v1/run
```
Execute generated code locally or distributed.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/v1/run" \
  -H "Content-Type: application/json" \
  -d '{
    "code_id": "code_xyz789",
    "file_path": "data/uploads/file_abc123_data.csv",
    "mode": "local",
    "dry_run": false,
    "validate_output": true
  }'
```

### 6. Merge Datasets
```bash
POST /api/v1/merge
```
Intelligently merge multiple CSV files.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/v1/merge" \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_paths": [
      "data/uploads/file1.csv",
      "data/uploads/file2.csv"
    ]
  }'
```

### 7. Generate Report
```bash
POST /api/v1/report
```
Comprehensive EDA with pre/post-clean comparison.

**Example:**
```bash
curl -X POST "http://localhost:8000/api/v1/report?file_path=data/outputs/cleaned.csv&include_plots=true"
```

## Workflow Example

```python
import requests

BASE_URL = "http://localhost:8000/api/v1"

# 1. Upload CSV
with open("my_data.csv", "rb") as f:
    response = requests.post(f"{BASE_URL}/upload", files={"file": f})
    file_path = response.json()["file_path"]

# 2. Inspect dataset
profile = requests.post(f"{BASE_URL}/inspect", json={
    "file_path": file_path,
    "include_correlations": True
})
print(profile.json())

# 3. AI schema mapping (optional)
mapping = requests.post(f"{BASE_URL}/map", params={"file_path": file_path})
print(mapping.json())

# 4. Generate cleaning code
code_response = requests.post(f"{BASE_URL}/generate-code", json={
    "file_path": file_path,
    "handle_missing": "fill_mean",
    "remove_duplicates": True,
    "outlier_detection": "iqr"
})
code_id = code_response.json()["code_id"]
print(code_response.json()["generated_code"])

# 5. Execute cleaning
execution = requests.post(f"{BASE_URL}/run", json={
    "code_id": code_id,
    "file_path": file_path,
    "mode": "local",
    "validate_output": True
})
result = execution.json()
print(f"Cleaned data saved to: {result['output_path']}")

# 6. Generate report
report = requests.post(f"{BASE_URL}/report", params={
    "file_path": result["output_path"],
    "include_plots": True,
    "compare_with": file_path  # Compare with original
})
print(report.json())
```

## Key Design Principles

1. **Token Efficiency**: AI used only for semantic inference (schema mapping, ambiguous transformations)
2. **Reproducibility**: Template-driven code generation ensures deterministic results
3. **Verifiable**: Dry-run validation before execution
4. **Production-Ready**: Proper error handling, logging, validation
5. **Scalable**: Local or distributed execution based on data size

## Performance

- **Profiling**: Polars is 5-10x faster than pandas for large datasets
- **Code Generation**: Template-based, < 1 second for most operations
- **Execution**:
  - Local mode: suitable for < 100K rows
  - Distributed mode: handles millions of rows efficiently

## Development

### Running Tests
```bash
pytest tests/ -v
```

### Code Formatting
```bash
black app/
```

### Type Checking
```bash
mypy app/
```

## License

MIT

## Contributing

Contributions welcome! Please open an issue or submit a PR.
# dataforge
