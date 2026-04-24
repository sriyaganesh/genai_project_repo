# STTM Manager – Source to Target Mapping

A full-stack application (Python Flask + React) to create, manage and export Source-to-Target Mappings.

## STTM Fields

| Field | Description |
|---|---|
| Target_Table_Name | Name of the target/destination table |
| Target_Attribute_Name | Column name in the target table |
| Target_Data_Type | Data type of the target column |
| Source_Table_Name | Name of the source/staging table |
| Source_Attribute_Name | Column name in the source table |
| Source_Data_Type | Data type of the source column |
| Mapping_Type | Direct / Derived / Lookup / Constant / Expression / Transformation / Hardcoded |
| Mapping_Logic | The actual expression or formula |
| Transformation | Any data transformation applied |
| Notes | Business rules, assumptions, quality notes |
| Status | Active / Draft / Deprecated |

---

## Setup

### 1 – Backend (Flask)

```bash
cd sttm_app/backend

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac/Linux

pip install -r requirements.txt
python app.py
# Runs on http://localhost:5000
```

### 2 – Frontend (React)

```bash
cd sttm_app/frontend

npm install
npm start
# Runs on http://localhost:3000
```

Open **http://localhost:3000** in your browser.

---

## Features

- **Add / Edit / Delete** mappings via a clean modal form
- **Search** across all text fields
- **Filter** by Mapping Type and Status
- **Export** all mappings to a formatted Excel file (`STTM_Mappings.xlsx`)
- **Import** mappings from CSV or Excel (columns must match field names)
- **Stats bar** showing total, active, draft counts and table counts
- **Sortable columns** – click any column header
- **Pagination** – 25 / 50 / 100 rows per page
- **Color-coded badges** for mapping type and status

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/mappings` | List all (supports `search`, `mapping_type`, `status` params) |
| POST | `/api/mappings` | Create a mapping |
| PUT | `/api/mappings/<id>` | Update a mapping |
| DELETE | `/api/mappings/<id>` | Delete a mapping |
| GET | `/api/mappings/export` | Download Excel file |
| POST | `/api/mappings/import` | Upload CSV or Excel |
| GET | `/api/stats` | Summary statistics |

---

## Import File Format

The import file (`.csv` or `.xlsx`) should have these column headers (case-insensitive, spaces allowed):

```
Target_Table_Name, Target_Attribute_Name, Target_Data_Type,
Source_Table_Name, Source_Attribute_Name, Source_Data_Type,
Mapping_Type, Mapping_Logic, Transformation, Notes, Status
```
