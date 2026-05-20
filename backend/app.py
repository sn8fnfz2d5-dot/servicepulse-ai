import io
import os
import re
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Dict, List, Tuple

import pandas as pd
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file, send_from_directory

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "frontend"))

ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}
SEVERITY_COLORS = {
    "low": "#22c55e",
    "medium": "#facc15",
    "high": "#f97316",
    "critical": "#ef4444",
}

CATEGORY_META = {
    "aged_ros": {
        "title": "Aged ROs",
        "icon": "🕐",
        "description": "Repair orders older than 3 days without completion",
    },
    "stalled_vehicles": {
        "title": "Stalled Vehicles",
        "icon": "🚗",
        "description": "Vehicles with no meaningful update in 3+ days or waiting status",
    },
    "overloaded_techs": {
        "title": "Overloaded Technicians",
        "icon": "🧰",
        "description": "Technicians carrying too many open ROs or excessive labor load",
    },
    "advisor_carryover": {
        "title": "Advisor Carryover",
        "icon": "📋",
        "description": "Advisors with high percentage of carryover repair orders",
    },
    "missing_recommendations": {
        "title": "Missing Recommendations",
        "icon": "💡",
        "description": "Potential upsell opportunities missing recommendation evidence",
    },
    "parts_delays": {
        "title": "Parts Delays",
        "icon": "📦",
        "description": "Repair orders delayed by parts availability or backorder",
    },
    "high_risk_customers": {
        "title": "High-Risk Customers",
        "icon": "⚠️",
        "description": "Aged customer orders with weak communication trail",
    },
}

COLUMN_ALIASES = {
    "ro_number": [
        "ro number", "ro #", "ro#", "repair order", "repair order number", "r.o. number", "ronumber"
    ],
    "advisor_name": ["advisor", "advisor name", "service advisor", "writer"],
    "technician_name": ["technician", "technician name", "tech", "tech name", "assigned tech"],
    "ro_age_days": ["ro age", "ro age days", "age", "days open", "age days", "open days"],
    "appointment_date": ["appointment date", "appt date", "promised date", "drop off date", "date opened"],
    "last_update_date": ["last update", "last update date", "updated at", "status update date", "last status date"],
    "status_notes": ["status notes", "status", "notes", "service notes", "internal notes", "story"],
    "customer_name": ["customer", "customer name", "client name"],
    "customer_phone": ["customer phone", "phone", "phone number", "contact phone"],
    "communication_notes": ["communication notes", "customer communication", "contact notes", "communication"],
    "vehicle_info": ["vehicle", "vehicle info", "vehicle description", "unit", "vin", "year make model"],
    "labor_hours": ["labor hours", "hrs", "hours", "flagged hours", "sold hours"],
    "parts_status": ["parts status", "parts", "parts notes", "part status", "parts eta"],
}

REQUIRED_FIELDS = ["ro_number", "advisor_name", "technician_name", "ro_age_days", "appointment_date", "status_notes"]

last_analysis_lock = Lock()
last_analysis: Dict[str, Any] = {}

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024


def normalize_header(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except Exception:
        pass
    return str(value).strip()


def as_int(value: Any, default: int = 0) -> int:
    numeric = pd.to_numeric(value, errors="coerce")
    if pd.isna(numeric):
        return default
    return int(numeric)


def as_float(value: Any, default: float = 0.0) -> float:
    numeric = pd.to_numeric(value, errors="coerce")
    if pd.isna(numeric):
        return default
    return float(numeric)


def parse_datetime(value: Any) -> Any:
    return pd.to_datetime(value, errors="coerce")


def to_date_string(value: Any) -> str:
    ts = parse_datetime(value)
    if isinstance(ts, pd.Timestamp) and not pd.isna(ts):
        return ts.date().isoformat()
    return ""


def severity_color(level: str) -> str:
    return SEVERITY_COLORS.get(level, SEVERITY_COLORS["low"])


def highest_severity(levels: List[str]) -> str:
    if not levels:
        return "low"
    return max(levels, key=lambda lvl: SEVERITY_ORDER.get(lvl, -1))


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def map_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str], List[str]]:
    normalized_to_original = {normalize_header(col): col for col in df.columns}
    rename_map: Dict[str, str] = {}

    for canonical, aliases in COLUMN_ALIASES.items():
        candidates = [canonical.replace("_", " ")] + aliases
        for candidate in candidates:
            normalized = normalize_header(candidate)
            if normalized in normalized_to_original:
                rename_map[normalized_to_original[normalized]] = canonical
                break

    mapped_df = df.rename(columns=rename_map).copy()
    for canonical in COLUMN_ALIASES:
        if canonical not in mapped_df.columns:
            mapped_df[canonical] = pd.NA

    missing_required = [field for field in REQUIRED_FIELDS if field not in rename_map.values()]
    column_mapping = {v: k for k, v in rename_map.items()}
    return mapped_df, column_mapping, missing_required


def parse_uploaded_file(file_storage) -> pd.DataFrame:
    filename = file_storage.filename or ""
    ext = filename.rsplit(".", 1)[1].lower() if "." in filename else ""

    if ext == "csv":
        df = pd.read_csv(file_storage)
    elif ext in {"xlsx", "xls"}:
        df = pd.read_excel(file_storage)
    else:
        raise ValueError("Unsupported file type. Please upload a CSV or Excel file.")

    if df.empty:
        raise ValueError("Uploaded file is empty. Please upload a report with data rows.")
    return df


def standardize_dataframe(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str], List[str]]:
    mapped_df, column_mapping, missing_required = map_columns(df)

    mapped_df["ro_age_days"] = pd.to_numeric(mapped_df["ro_age_days"], errors="coerce").fillna(0).astype(int)
    mapped_df["labor_hours"] = pd.to_numeric(mapped_df["labor_hours"], errors="coerce").fillna(0.0)
    mapped_df["appointment_date"] = mapped_df["appointment_date"].apply(parse_datetime)
    mapped_df["last_update_date"] = mapped_df["last_update_date"].apply(parse_datetime)

    text_fields = [
        "ro_number",
        "advisor_name",
        "technician_name",
        "status_notes",
        "customer_name",
        "customer_phone",
        "communication_notes",
        "vehicle_info",
        "parts_status",
    ]
    for field in text_fields:
        mapped_df[field] = mapped_df[field].apply(clean_text)

    return mapped_df, column_mapping, missing_required


def build_ro_item(row: pd.Series, severity: str, reason: str = "") -> Dict[str, Any]:
    return {
        "ro": clean_text(row.get("ro_number")),
        "advisor": clean_text(row.get("advisor_name")),
        "technician": clean_text(row.get("technician_name")),
        "age_days": as_int(row.get("ro_age_days")),
        "last_update": to_date_string(row.get("last_update_date")) or to_date_string(row.get("appointment_date")),
        "status": clean_text(row.get("status_notes")),
        "customer": clean_text(row.get("customer_name")),
        "severity": severity,
        "reason": reason,
    }


def analyze_aged_ros(df: pd.DataFrame) -> List[Dict[str, Any]]:
    items = []
    for _, row in df.iterrows():
        age = as_int(row.get("ro_age_days"))
        if age < 3:
            continue
        if age >= 30:
            sev = "critical"
        elif age >= 14:
            sev = "high"
        elif age >= 7:
            sev = "medium"
        else:
            sev = "low"
        items.append(build_ro_item(row, sev, f"RO aged {age} days"))
    return items


def analyze_stalled_vehicles(df: pd.DataFrame) -> List[Dict[str, Any]]:
    wait_pattern = re.compile(r"wait|await|pending|hold|stalled|delay|no update", re.IGNORECASE)
    now_date = datetime.now(timezone.utc).date()
    items = []

    for _, row in df.iterrows():
        notes = clean_text(row.get("status_notes"))
        ro_age = as_int(row.get("ro_age_days"))
        last_update = row.get("last_update_date")

        stale_days = None
        if isinstance(last_update, pd.Timestamp) and not pd.isna(last_update):
            stale_days = (now_date - last_update.date()).days

        stale = stale_days is not None and stale_days >= 3
        waiting = bool(wait_pattern.search(notes))

        if not stale and not waiting:
            continue

        if stale_days is not None and stale_days >= 7:
            sev = "critical"
            reason = f"No update for {stale_days} days"
        elif stale or ro_age >= 14:
            sev = "high"
            reason = f"No update for {stale_days} days" if stale else "High age and waiting indicators"
        elif waiting and ro_age >= 7:
            sev = "medium"
            reason = "Waiting/stalled language in notes"
        else:
            sev = "low"
            reason = "Potential stall indicator"

        items.append(build_ro_item(row, sev, reason))

    return items


def analyze_overloaded_techs(df: pd.DataFrame) -> List[Dict[str, Any]]:
    tech_df = df.copy()
    tech_df["technician_name"] = tech_df["technician_name"].fillna("Unassigned")
    tech_df["labor_hours"] = pd.to_numeric(tech_df["labor_hours"], errors="coerce").fillna(0)

    grouped = tech_df.groupby("technician_name", dropna=False).agg(
        open_ro_count=("ro_number", "count"),
        total_labor_hours=("labor_hours", "sum"),
    ).reset_index()

    items = []
    for _, row in grouped.iterrows():
        ro_count = int(row["open_ro_count"])
        labor = float(row["total_labor_hours"])

        if ro_count <= 8 and labor <= 45:
            continue

        if ro_count >= 14 or labor >= 70:
            sev = "critical"
        elif ro_count >= 11 or labor >= 55:
            sev = "high"
        elif ro_count >= 9 or labor >= 46:
            sev = "medium"
        else:
            sev = "low"

        items.append(
            {
                "ro": f"{ro_count} open ROs",
                "advisor": "Multiple",
                "technician": clean_text(row["technician_name"]),
                "age_days": 0,
                "last_update": "",
                "status": f"{ro_count} open ROs / {round(labor, 1)} flagged labor hours",
                "customer": "",
                "severity": sev,
                "reason": "Technician workload exceeds threshold",
                "open_ros": ro_count,
                "flagged_labor_hours": round(labor, 1),
            }
        )

    return items


def analyze_advisor_carryover(df: pd.DataFrame) -> List[Dict[str, Any]]:
    advisor_df = df.copy()
    advisor_df["advisor_name"] = advisor_df["advisor_name"].fillna("Unassigned")
    advisor_df["ro_age_days"] = pd.to_numeric(advisor_df["ro_age_days"], errors="coerce").fillna(0)
    advisor_df["is_carryover"] = advisor_df["ro_age_days"] >= 1

    grouped = advisor_df.groupby("advisor_name", dropna=False).agg(
        total_ros=("ro_number", "count"),
        carryover_ros=("is_carryover", "sum"),
        avg_age=("ro_age_days", "mean"),
    ).reset_index()

    items = []
    for _, row in grouped.iterrows():
        total = int(row["total_ros"])
        carryover = int(row["carryover_ros"])
        if total == 0:
            continue

        pct = round((carryover / total) * 100, 1)
        if pct < 35:
            continue

        if pct >= 75:
            sev = "critical"
        elif pct >= 55:
            sev = "high"
        elif pct >= 40:
            sev = "medium"
        else:
            sev = "low"

        items.append(
            {
                "ro": f"{carryover}/{total}",
                "advisor": clean_text(row["advisor_name"]),
                "technician": "Multiple",
                "age_days": round(float(row["avg_age"]), 1),
                "last_update": "",
                "status": f"Carryover {pct}% ({carryover} of {total})",
                "customer": "",
                "severity": sev,
                "reason": "Carryover ratio above daily target",
                "carryover_percentage": pct,
            }
        )

    return items


def analyze_missing_recommendations(df: pd.DataFrame) -> List[Dict[str, Any]]:
    opportunity_pattern = re.compile(r"declined|due|worn|leak|vibration|noise|concern|inspect", re.IGNORECASE)
    recommendation_pattern = re.compile(r"recommend|quoted|estimate|approved|upsell|presented", re.IGNORECASE)

    items = []
    for _, row in df.iterrows():
        notes = clean_text(row.get("status_notes"))
        if not opportunity_pattern.search(notes) or recommendation_pattern.search(notes):
            continue

        age = as_int(row.get("ro_age_days"))
        sev = "high" if age >= 14 else "medium" if age >= 7 else "low"
        items.append(build_ro_item(row, sev, "Opportunity noted without recommendation evidence"))

    return items


def analyze_parts_delays(df: pd.DataFrame) -> List[Dict[str, Any]]:
    parts_pattern = re.compile(r"part|back ?order|eta|await|delay|shipping|ordered", re.IGNORECASE)
    wait_pattern = re.compile(r"wait|back|delay", re.IGNORECASE)

    items = []
    for _, row in df.iterrows():
        combined = f"{clean_text(row.get('parts_status'))} {clean_text(row.get('status_notes'))}".strip()
        if not combined:
            continue
        if not parts_pattern.search(combined) or not wait_pattern.search(combined):
            continue

        age = as_int(row.get("ro_age_days"))
        sev = "critical" if age >= 21 else "high" if age >= 10 else "medium" if age >= 5 else "low"
        items.append(build_ro_item(row, sev, "RO appears delayed by parts availability"))

    return items


def analyze_high_risk_customers(df: pd.DataFrame) -> List[Dict[str, Any]]:
    communication_pattern = re.compile(r"call|called|text|emailed|contact|spoke|voicemail|vm", re.IGNORECASE)
    items = []

    for _, row in df.iterrows():
        age = as_int(row.get("ro_age_days"))
        if age < 7:
            continue

        combined_notes = f"{clean_text(row.get('status_notes'))} {clean_text(row.get('communication_notes'))}"
        has_comm = bool(communication_pattern.search(combined_notes))
        has_phone = bool(clean_text(row.get("customer_phone")))

        if has_comm and has_phone:
            continue

        sev = "critical" if age >= 30 else "high" if age >= 14 else "medium"
        reason_parts = []
        if not has_comm:
            reason_parts.append("No clear communication notes")
        if not has_phone:
            reason_parts.append("Missing phone number")

        items.append(build_ro_item(row, sev, "; ".join(reason_parts) or "Elevated customer risk"))

    return items


def build_category_payload(category_key: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    meta = CATEGORY_META[category_key]
    severity = highest_severity([item.get("severity", "low") for item in items])

    return {
        "title": meta["title"],
        "count": len(items),
        "severity": severity,
        "severity_color": severity_color(severity),
        "icon": meta["icon"],
        "description": meta["description"],
        "items": items,
    }


def calculate_health_score(total_ros: int, risk_distribution: Dict[str, int], alerts_total: int) -> int:
    if total_ros <= 0:
        return 100

    weighted = (
        (risk_distribution["low"] * 1)
        + (risk_distribution["medium"] * 2)
        + (risk_distribution["high"] * 3)
        + (risk_distribution["critical"] * 4)
    )

    max_weight = max(total_ros * 4, 1)
    risk_fraction = min(1.0, weighted / max_weight)
    alert_fraction = min(1.0, alerts_total / max(total_ros, 1))

    score = round(100 - ((risk_fraction * 70) + (alert_fraction * 30)))
    return max(0, min(100, score))


def analyze_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    categories = {
        "aged_ros": build_category_payload("aged_ros", analyze_aged_ros(df)),
        "stalled_vehicles": build_category_payload("stalled_vehicles", analyze_stalled_vehicles(df)),
        "overloaded_techs": build_category_payload("overloaded_techs", analyze_overloaded_techs(df)),
        "advisor_carryover": build_category_payload("advisor_carryover", analyze_advisor_carryover(df)),
        "missing_recommendations": build_category_payload("missing_recommendations", analyze_missing_recommendations(df)),
        "parts_delays": build_category_payload("parts_delays", analyze_parts_delays(df)),
        "high_risk_customers": build_category_payload("high_risk_customers", analyze_high_risk_customers(df)),
    }

    risk_distribution = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for category in categories.values():
        sev = category["severity"]
        risk_distribution[sev] += category["count"]

    alerts_total = sum(risk_distribution.values())
    total_ros = int(len(df))

    summary = {
        "total_ros": total_ros,
        "health_score": calculate_health_score(total_ros, risk_distribution, alerts_total),
        "risk_distribution": risk_distribution,
        "alerts_total": alerts_total,
    }

    return {
        "summary": summary,
        "categories": categories,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def build_excel_report(analysis_package: Dict[str, Any]) -> io.BytesIO:
    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        workbook = writer.book
        summary = analysis_package["summary"]
        categories = analysis_package["categories"]

        title_fmt = workbook.add_format({"bold": True, "font_size": 16, "font_color": "#111827"})
        subtitle_fmt = workbook.add_format({"font_size": 10, "font_color": "#374151"})
        header_fmt = workbook.add_format({"bold": True, "bg_color": "#1F2937", "font_color": "#FFFFFF", "border": 1})

        severity_fmt = {
            level: workbook.add_format({"bg_color": color, "font_color": "#111827", "border": 1})
            for level, color in SEVERITY_COLORS.items()
        }

        summary_df = pd.DataFrame(
            [
                {
                    "Category": payload["title"],
                    "Count": payload["count"],
                    "Severity": payload["severity"].title(),
                    "Description": payload["description"],
                }
                for payload in categories.values()
            ]
        )

        summary_df.to_excel(writer, sheet_name="Summary", index=False, startrow=4)
        ws = writer.sheets["Summary"]

        ws.write(0, 0, "ServicePulse Manager Health Report", title_fmt)
        ws.write(1, 0, f"Generated (UTC): {analysis_package.get('generated_at', '')}", subtitle_fmt)
        ws.write(2, 0, f"Total Open ROs: {summary['total_ros']}", subtitle_fmt)
        ws.write(2, 2, f"Health Score: {summary['health_score']}", subtitle_fmt)
        ws.write(2, 4, f"Total Alerts: {summary['alerts_total']}", subtitle_fmt)

        for col_idx, col_name in enumerate(summary_df.columns):
            ws.write(4, col_idx, col_name, header_fmt)

        for idx, row in summary_df.iterrows():
            sev = str(row["Severity"]).lower()
            if sev in severity_fmt:
                ws.write(5 + idx, 2, row["Severity"], severity_fmt[sev])

        dist_row = 7 + len(summary_df)
        ws.write(dist_row, 0, "Risk Distribution", header_fmt)
        for i, level in enumerate(["low", "medium", "high", "critical"], start=1):
            ws.write(dist_row + i, 0, level.title())
            ws.write(dist_row + i, 1, summary["risk_distribution"][level], severity_fmt[level])

        ws.set_column("A:A", 32)
        ws.set_column("B:B", 10)
        ws.set_column("C:C", 12)
        ws.set_column("D:D", 64)

        for category in categories.values():
            sheet_name = category["title"][:31]
            details_df = pd.DataFrame(category["items"])
            if details_df.empty:
                details_df = pd.DataFrame([{"message": "No issues found in this category."}])

            details_df.to_excel(writer, sheet_name=sheet_name, index=False, startrow=2)
            dws = writer.sheets[sheet_name]

            cat_sev = category["severity"]
            cat_header_fmt = workbook.add_format(
                {
                    "bold": True,
                    "font_size": 13,
                    "bg_color": SEVERITY_COLORS.get(cat_sev, "#E5E7EB"),
                    "font_color": "#111827",
                    "border": 1,
                }
            )

            dws.write(0, 0, category["title"], cat_header_fmt)
            dws.write(1, 0, f"Severity: {cat_sev.title()} | Findings: {category['count']}", subtitle_fmt)

            for col_idx, col_name in enumerate(details_df.columns):
                dws.write(2, col_idx, col_name, header_fmt)

            if "severity" in details_df.columns:
                sev_col_idx = details_df.columns.get_loc("severity")
                for ridx, row in details_df.iterrows():
                    row_sev = str(row.get("severity", "")).lower()
                    if row_sev in severity_fmt:
                        dws.write(3 + ridx, sev_col_idx, str(row.get("severity", "")).title(), severity_fmt[row_sev])

            for i, col in enumerate(details_df.columns):
                max_len = max((len(str(x)) for x in [col, *details_df[col].astype(str).tolist()]), default=12)
                dws.set_column(i, i, min(max(max_len + 2, 14), 48))

    output.seek(0)
    return output


@app.errorhandler(413)
def request_entity_too_large(_error):
    return jsonify({"success": False, "error": "File too large. Maximum upload size is 25MB."}), 413


@app.route("/api/upload", methods=["POST"])
def upload_report():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file provided. Use form-data with a file field named 'file'."}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"success": False, "error": "File name is missing."}), 400

    if not allowed_file(file.filename):
        return jsonify({"success": False, "error": "Unsupported file type. Please upload CSV, XLSX, or XLS."}), 400

    try:
        raw_df = parse_uploaded_file(file)
        clean_df, column_mapping, missing_required = standardize_dataframe(raw_df)

        if missing_required:
            return jsonify(
                {
                    "success": False,
                    "error": "Missing required columns.",
                    "missing_columns": [field.replace("_", " ") for field in missing_required],
                    "required_columns": [field.replace("_", " ") for field in REQUIRED_FIELDS],
                }
            ), 400

        analysis_package = analyze_dataframe(clean_df)
        analysis_package["metadata"] = {
            "filename": file.filename,
            "rows_processed": int(len(clean_df)),
            "column_mapping": column_mapping,
        }

        with last_analysis_lock:
            global last_analysis
            last_analysis = analysis_package

        return jsonify(
            {
                "success": True,
                "summary": analysis_package["summary"],
                "categories": analysis_package["categories"],
            }
        ), 200

    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        app.logger.exception("Upload processing failed: %s", exc)
        return jsonify({"success": False, "error": "Unexpected server error while processing upload."}), 500


@app.route("/api/report/download", methods=["GET"])
def download_report():
    with last_analysis_lock:
        snapshot = dict(last_analysis)

    if not snapshot:
        return jsonify({"success": False, "error": "No analysis available yet. Upload a report first."}), 404

    report_bytes = build_excel_report(snapshot)
    filename = f"servicepulse_manager_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.xlsx"

    return send_file(
        report_bytes,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.route("/api/health", methods=["GET"])
def health_check():
    with last_analysis_lock:
        has_cached = bool(last_analysis)

    return jsonify(
        {
            "success": True,
            "status": "ok",
            "service": "ServicePulse backend",
            "frontend_directory": FRONTEND_DIR,
            "has_cached_analysis": has_cached,
        }
    )


@app.route("/", methods=["GET"])
def serve_index():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return send_from_directory(FRONTEND_DIR, "index.html")

    return jsonify(
        {
            "message": "ServicePulse backend is running.",
            "hint": "Place frontend files in /home/team/shared/frontend/ to serve the UI.",
            "health": "/api/health",
        }
    )


@app.route("/<path:path>", methods=["GET"])
def serve_frontend_assets(path: str):
    if path.startswith("api/"):
        return jsonify({"success": False, "error": "API route not found."}), 404

    candidate = os.path.join(FRONTEND_DIR, path)
    if os.path.isfile(candidate):
        return send_from_directory(FRONTEND_DIR, path)

    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return send_from_directory(FRONTEND_DIR, "index.html")

    return jsonify({"success": False, "error": "Resource not found."}), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
