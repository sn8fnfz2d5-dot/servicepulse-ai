# ServicePulse Backend

Flask backend for ServicePulse AI Service Operations Health Report.

## Features
- `POST /api/upload` for CSV/Excel report ingestion and analysis
- `GET /api/report/download` returns a formatted manager Excel report (`.xlsx`)
- `GET /api/health` health endpoint
- Serves static frontend files from `/home/team/shared/frontend/`

## API Contract (frontend expected shape)

### `POST /api/upload`
Returns:
- `success`
- `summary` with: `total_ros`, `health_score`, `risk_distribution`, `alerts_total`
- `categories` with keys:
  - `aged_ros`
  - `stalled_vehicles`
  - `overloaded_techs`
  - `advisor_carryover`
  - `missing_recommendations`
  - `parts_delays`
  - `high_risk_customers`

Each category contains:
- `title`, `count`, `severity`, `severity_color`, `icon`, `description`, `items`

### `GET /api/report/download`
Returns downloadable Excel with content type:
`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`

## Local run
```bash
cd /home/team/shared/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Server runs on `0.0.0.0:5000`.

## Sample test file
A realistic test workbook is included at:
- `/home/team/shared/backend/sample_data.xlsx`
