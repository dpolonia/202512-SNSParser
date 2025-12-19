# Quick Start Guide

## Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/dpolonia/202512-SNSParser.git
cd 202512-SNSParser
```

### 2. Install Dependencies
```bash
pip3 install -r requirements.txt
```

### 3. Validate Installation
```bash
# Run comprehensive validation
python3 validate.py

# Or run unit tests
python3 tests/test_parser.py
```

## Basic Usage

### Quick Test
```python
from orchestrator import SNSDataOrchestrator

# Initialize
orchestrator = SNSDataOrchestrator()

# Get statistics
stats = orchestrator.get_dashboard_data()
print(f"Institutions: {stats['total_institutions']}")
print(f"- ULS: {stats['uls_count']}")
print(f"- IPO: {stats['ipo_count']}")

# List institutions
institutions = orchestrator.db.list_institutions()
for inst in institutions[:5]:
    print(f"{inst['name']} - NIF: {inst['nif']}")
```

### Extract Local Files
```python
from orchestrator import SNSDataOrchestrator

orchestrator = SNSDataOrchestrator()

# Extract files from a directory
results = orchestrator.extract_local_files(
    directory='/path/to/files',
    institution_id='uls_braga'
)

for result in results:
    if result.success:
        print(f"✓ Extracted: {result.file_path}")
        if result.tables:
            print(f"  Tables: {len(result.tables)}")
```

### Fetch API Data (requires network access)
```python
from orchestrator import SNSDataOrchestrator

orchestrator = SNSDataOrchestrator()

# Fetch financial data for specific institutions
data = orchestrator.fetch_transparency_data(
    dataset_id='agregados-economico-financeiros',
    institutions=['uls_braga', 'ipo_porto'],
    years=[2023, 2024]
)

for inst_id, df in data.items():
    print(f"{inst_id}: {len(df)} records")
```

## Project Structure

```
202512-SNSParser/
├── config/                    # Configuration files
│   ├── settings.py           # Main configuration
│   └── institutions.json     # 42 institutions database
├── extractors/               # File extractors
│   └── file_extractors.py   # Multi-format extractors
├── parsers/                  # Web scrapers and API clients
│   └── web_scraper.py
├── tests/                    # Test suite
│   └── test_parser.py
├── orchestrator.py           # Main orchestrator
├── validate.py               # Validation script
└── data/                     # Data directories (created on first run)
    ├── raw/                  # Raw downloaded files
    ├── processed/            # Processed data
    ├── exports/              # Exported data
    └── institutions/         # Per-institution data
```

## Database Location

The SQLite database is created at:
```
/home/dpolonia/202512-SNSParser/data/sns_institutions.db
```

## Supported File Formats

- **PDF**: `.pdf` (via pdfplumber + pypdf)
- **Word**: `.docx`, `.doc` (via python-docx)
- **Excel**: `.xlsx`, `.xls`, `.csv`, `.tsv` (via pandas + openpyxl)
- **JSON**: `.json`
- **Parquet**: `.parquet`, `.pq`
- **XML**: `.xml`
- **HTML**: `.html`, `.htm`
- **Text**: `.txt`, `.md`, `.rst`

## Available Datasets

| Dataset ID | Description | Frequency |
|------------|-------------|-----------|
| agregados-economico-financeiros | Financial Aggregates | Monthly |
| despesa-com-medicamentos-nos-hospitais-do-sns | Medication Expenses | Monthly |
| lotacao-hospitalar-para-doentes-agudos-1 | Bed Capacity | Monthly |
| tempos-de-espera | Waiting Times | Monthly |
| pessoal-ao-servico | Personnel | Monthly |
| portal-base | Public Contracts | Continuous |

## Getting Help

- **Full Documentation**: See [README.md](README.md)
- **Issues**: https://github.com/dpolonia/202512-SNSParser/issues
- **Configuration**: Edit `config/settings.py` for custom paths

## Common Commands

```bash
# Validate installation
python3 validate.py

# Run tests
python3 tests/test_parser.py

# Interactive Python
python3
>>> from orchestrator import SNSDataOrchestrator
>>> orch = SNSDataOrchestrator()
>>> stats = orch.get_dashboard_data()
>>> print(stats)
```

## Notes

- First run creates directory structure and initializes database
- Database auto-populated with 42 institutions (39 ULS + 3 IPO)
- API calls respect rate limits (100 req/min)
- Responses cached for 24h by default
- All logs saved to `logs/sns_parser.log`
