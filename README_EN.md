# AlarmFatigueSPCAnalyzer

ICU Monitor Alarm Fatigue SPC Analyzer — uses Statistical Process Control (SPC) X-bar control charts to analyze abnormal alarm frequency periods in ICU monitoring equipment, combining nurse response records to output a list of high-risk alarm fatigue time periods for nursing department and biomedical engineering department decision-making reference.

## Project Background

ICU monitor alarm fatigue is a significant clinical nursing safety issue. When monitors alarm too frequently, nurses can become fatigued, potentially leading to delayed or missed responses to genuine critical alarms. Traditionally, nursing departments rely on manual experience to identify alarm peak periods, lacking objective statistical evidence.

This tool applies Statistical Process Control (SPC) methods to perform X-bar control chart analysis on alarm frequencies across departments and shifts, automatically detecting:
- Abnormal periods where alarm counts exceed statistical control limits (UCL/LCL)
- Trend anomalies with continuously rising alarm frequencies across multiple consecutive shifts
- High-risk records of nurse response timeouts

Helps nursing departments and biomedical engineering departments speak with data, scientifically adjusting alarm thresholds and scheduling strategies.

## Features

- **SPC Engine**: X-bar control charts, control limit calculations, mean shift detection, trend anomaly detection
- **Multi-dimensional Analysis**: Aggregated analysis by department and shift (day/evening/night shifts)
- **Alarm Type Distribution**: Statistics for low blood oxygen / rapid heart rate / high blood pressure / rapid breathing / equipment offline types
- **Nurse Response Analysis**: Response timeout record marking and summary
- **Multi-department Comparison**: Side-by-side comparison view of ICU-1, ICU-2, ICU-3
- **Output Formats**: HTML ledger-style report (with control charts, anomaly tables), JSON data export

## Tech Stack

- Python + pandas + statsmodels (data analysis and SPC statistics)
- Click (command-line interface)
- Flask + Jinja2 (web report display)
- matplotlib (control chart SVG export)

## Quick Start

### 1. Installation

```bash
pip install -e .
```

### 2. Prepare Data

Input file in CSV or Excel format, containing the following fields:

| Field | Description | Example |
|-------|-------------|---------|
| `record_id` | Record ID | R001 |
| `patient_id` | Patient ID | P001 |
| `department` | Department | ICU-1 |
| `bed_no` | Bed number | 01 |
| `alarm_timestamp` | Alarm time | 2024-01-01 08:30:00 |
| `alarm_type` | Alarm type | Low SpO2/Rapid HR/High BP/Rapid Breathing/Equipment Offline |
| `severity` | Severity level | critical/warning/info |
| `nurse_confirm_time` | Nurse confirmation time | 2024-01-01 08:32:00 |
| `shift` | Shift | Day/Evening/Night |

> Tip: This project includes `data/alarm_sample.csv` with simulated data (539 records) for direct testing.

### 3. Run Analysis

**CLI Mode (suitable for batch processing and automation):**

```bash
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html
```

**Web Mode (suitable for interactive exploration):**

```bash
python -m alarm_fatigue_spc web --port 5000
# Open http://localhost:5000 in browser
```

## Directory Structure

```
alarm-fatigue-spc-analyzer/
├── src/
│   └── alarm_fatigue_spc/
│       ├── __init__.py
│       ├── loader.py          # Data loading module
│       ├── spc_engine.py      # SPC analysis engine
│       ├── report_generator.py # HTML report generation
│       ├── cli.py             # Click CLI
│       └── web.py             # Flask Web
├── data/
│   └── alarm_sample.csv       # Simulated data
├── templates/
│   └── report_template.html   # Report template
├── tests/
│   └── ...
├── requirements.txt
├── README.md
└── buymeacoffee.png
```

## Installation

```bash
pip install -e .
```

## Usage

### CLI Usage

```bash
# Basic analysis
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html

# Filter by department
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html --department ICU-1

# Custom control limit parameters
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output report.html --sigma 3 --min-samples 10

# Export JSON
python -m alarm_fatigue_spc analyze --input data/alarm_sample.csv --output result.json --format json
```

### Web Usage

```bash
python -m alarm_fatigue_spc web --port 5000
```

Then open http://localhost:5000 in your browser, upload a CSV file to generate the report.

## Output Description

The report includes the following sections:

1. **Control Chart Overview**: X-bar control chart showing alarm counts and control limits per shift
2. **Abnormal Period Table**: Department, shift, alarm count, anomaly type (mean shift/trend rise)
3. **Nurse Response Timeout List**: Records where response time exceeds threshold (default 5 minutes)
4. **Alarm Type Distribution**: Proportion statistics for each alarm type

## CLI Parameter Reference

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--input` | Input CSV file path | Required |
| `--output` | Output report path | Required |
| `--department` | Filter by department | All |
| `--severity` | Filter by severity (critical/warning/info) | All |
| `--shift` | Filter by shift (Day/Evening/Night) | All |
| `--sigma` | Control limit multiplier (σ) | 3 |
| `--min-samples` | Minimum sample count | 10 |
| `--trend-n` | Trend detection sensitivity (N consecutive points rising) | 5 |
| `--format` | Output format (html/json) | html |

## Technical Architecture

```
+----------------+     +------------------+     +------------------+
|   CSV/Excel    | --> |   Loader Module  | --> |   Aggregated Data|
+----------------+     +------------------+     +------------------+
                                                        |
                                                        v
+----------------+     +------------------+     +------------------+
|   HTML Report  | <-- |   Report Module  | <-- |   SPC Engine    |
+----------------+     +------------------+     +------------------+
        |                                               |
        v                                               v
+----------------+     +------------------+     +------------------+
|   CLI / Web    | --> |   Integration    | --> |   Anomaly Results|
+----------------+     +------------------+     +------------------+
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest --cov=src

# Lint
ruff check src/ tests/
```

## License

MIT License
