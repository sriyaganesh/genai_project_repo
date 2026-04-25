from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from dotenv import load_dotenv
import pandas as pd
import sqlite3
import io
import os
import re
import time as _time
import requests as _req

load_dotenv()

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(BASE_DIR, 'sttm.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class STTMMapping(db.Model):
    __tablename__ = 'sttm_mappings'

    id = db.Column(db.Integer, primary_key=True)
    target_table_name = db.Column(db.String(200), nullable=False)
    target_attribute_name = db.Column(db.String(200), nullable=False)
    target_data_type = db.Column(db.String(100))
    source_table_name = db.Column(db.String(200))
    source_attribute_name = db.Column(db.String(200))
    source_data_type = db.Column(db.String(100))
    mapping_type = db.Column(db.String(50), default='Direct')
    mapping_logic = db.Column(db.Text)
    transformation = db.Column(db.Text)
    notes = db.Column(db.Text)
    status = db.Column(db.String(20), default='Active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'target_table_name': self.target_table_name or '',
            'target_attribute_name': self.target_attribute_name or '',
            'target_data_type': self.target_data_type or '',
            'source_table_name': self.source_table_name or '',
            'source_attribute_name': self.source_attribute_name or '',
            'source_data_type': self.source_data_type or '',
            'mapping_type': self.mapping_type or 'Direct',
            'mapping_logic': self.mapping_logic or '',
            'transformation': self.transformation or '',
            'notes': self.notes or '',
            'status': self.status or 'Active',
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class ExecutionLog(db.Model):
    __tablename__ = 'execution_logs'

    id             = db.Column(db.Integer, primary_key=True)
    action         = db.Column(db.String(50))   # create_tables | data_load
    target_table   = db.Column(db.String(200))
    status         = db.Column(db.String(20))   # success | failed
    sql_executed   = db.Column(db.Text)
    rows_affected  = db.Column(db.Integer, default=0)
    error_message  = db.Column(db.Text)
    executed_at    = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id':            self.id,
            'action':        self.action,
            'target_table':  self.target_table,
            'status':        self.status,
            'sql_executed':  self.sql_executed,
            'rows_affected': self.rows_affected,
            'error_message': self.error_message,
            'executed_at':   self.executed_at.isoformat() if self.executed_at else None,
        }


def _sf_cfg():
    """Read Snowflake connection settings from .env."""
    account   = os.environ.get('SNOWFLAKE_ACCOUNT',  '').strip()
    user      = os.environ.get('SNOWFLAKE_USER',     '').strip()
    password  = os.environ.get('SNOWFLAKE_PASSWORD', '').strip()
    role      = os.environ.get('SNOWFLAKE_ROLE',     '').strip()
    warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE','').strip()
    database  = os.environ.get('SNOWFLAKE_DATABASE', 'SF_DB').strip()
    schema    = os.environ.get('SNOWFLAKE_SCHEMA',   'PUBLIC').strip()
    if not account or not user or not password:
        raise RuntimeError(
            'SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER and SNOWFLAKE_PASSWORD must be set in .env'
        )
    return dict(account=account, user=user, password=password,
                role=role, warehouse=warehouse, database=database, schema=schema)


class _SFSession:
    """
    Lightweight Snowflake session over plain HTTPS (no proprietary connector).
    Uses the Snowflake REST API: login → execute → logout.
    """
    _TIMEOUT = 60

    def __init__(self):
        c = _sf_cfg()
        self._base = f"https://{c['account']}.snowflakecomputing.com"

        qp = {}
        if c['warehouse']: qp['warehouse']    = c['warehouse']
        if c['role']:      qp['roleName']     = c['role']
        if c['database']:  qp['databaseName'] = c['database']
        if c['schema']:    qp['schemaName']   = c['schema']

        r = _req.post(
            f"{self._base}/session/v1/login-request",
            json={'data': {
                'CLIENT_APP_ID':      'sttm_app',
                'CLIENT_APP_VERSION': '1.0',
                'LOGIN_NAME':  c['user'],
                'PASSWORD':    c['password'],
                'ACCOUNT_NAME': c['account'],
            }},
            params=qp,
            timeout=self._TIMEOUT,
        )
        d = r.json()
        if not d.get('success'):
            raise RuntimeError(
                f"Snowflake login failed: {d.get('message') or f'HTTP {r.status_code}'}"
            )
        self._token = d['data']['token']

    def _h(self):
        return {
            'Authorization': f'Snowflake Token="{self._token}"',
            'Content-Type':  'application/json',
        }

    def _query(self, sql):
        return _req.post(
            f"{self._base}/queries/v1/query-request",
            headers=self._h(),
            json={'sqlText': sql, 'asyncExec': False,
                  'sequenceId': int(_time.time() * 1000)},
            timeout=self._TIMEOUT,
        ).json()

    def execute(self, sql):
        """Run DDL/DML. Returns (rows_affected, error)."""
        d = self._query(sql)
        if not d.get('success'):
            return 0, d.get('message') or 'Unknown Snowflake error'
        data = d.get('data') or {}
        rows = data.get('finalDatabaseRowCount') or data.get('rowCount') or 0
        return int(rows), None

    def fetchall(self, sql):
        """Run SELECT. Returns list of row lists."""
        d = self._query(sql)
        if not d.get('success'):
            raise RuntimeError(d.get('message') or 'Unknown Snowflake error')
        return (d.get('data') or {}).get('rowset', [])

    def close(self):
        try:
            _req.delete(f"{self._base}/session", headers=self._h(), timeout=5)
        except Exception:
            pass

    def __enter__(self):  return self
    def __exit__(self, *_): self.close()


def run_sql_on_snowflake(sql_statement):
    """Execute one SQL statement on Snowflake. Returns (rows_affected, error)."""
    try:
        with _SFSession() as sf:
            return sf.execute(sql_statement)
    except Exception as exc:
        return 0, str(exc)


# ── SQL generation helpers ────────────────────────────────────

DATA_TYPE_MAP = {
    'VARCHAR':   'VARCHAR(255)',     'VARCHAR2':  'VARCHAR(255)',
    'NVARCHAR':  'NVARCHAR(255)',    'CHAR':      'CHAR(50)',
    'TEXT':      'TEXT',            'CLOB':      'TEXT',
    'INT':       'INTEGER',         'INTEGER':   'INTEGER',
    'BIGINT':    'BIGINT',          'SMALLINT':  'SMALLINT',
    'DECIMAL':   'DECIMAL(18,4)',   'NUMERIC':   'NUMERIC(18,4)',
    'NUMBER':    'NUMBER(18,4)',
    'FLOAT':     'FLOAT',           'DOUBLE':    'DOUBLE PRECISION',
    'REAL':      'REAL',
    'DATE':      'DATE',            'DATETIME':  'DATETIME',
    'TIMESTAMP': 'TIMESTAMP',
    'BOOLEAN':   'BOOLEAN',
    'BLOB':      'BLOB',
}


# Placeholder strings that mean "no value" in source fields
_NA_VALUES = {'NA', 'N/A', 'N.A.', 'NONE', '-', ''}


def _is_identity(m):
    """True when the column is auto-generated (IDENTITY / AUTO_INCREMENT / Sequence)."""
    transform = (m.transformation or '').upper()
    logic     = (m.mapping_logic  or '').upper()
    return (
        'AUTO_INCREMENT' in transform
        or 'AUTOINCREMENT' in transform
        or 'IDENTITY'     in transform
        or 'SEQUENCE'     in logic
    )


def _src(val):
    """Return empty string if the value is a NA/N/A placeholder."""
    v = (val or '').strip()
    return '' if v.upper() in _NA_VALUES else v


_HASH_FUNC_RE = re.compile(r'^(MD5|SHA2?|HASH)\s*\((.+)\)\s*$', re.IGNORECASE | re.DOTALL)
_LITERAL_RE   = re.compile(r"^'[^']*'$")
_SAFE_FUNC_RE = re.compile(r'^(COALESCE|IFNULL|NVL)\s*\(', re.IGNORECASE)


def _null_safe_hash(logic):
    """
    Wrap every column reference inside a hash function call with
    COALESCE(col::VARCHAR, '') so that a NULL input column does not
    null-out the entire HASH_DIFF / HASH_KEY value.

    Handles:
      MD5(col1 || col2 || col3)
      MD5(col1 || '~' || col2)          — string literals left untouched
      SHA2(col1 || col2, 256)
      HASH(col1, col2, col3)             — Snowflake HASH()
    Already-safe expressions (COALESCE/IFNULL/NVL) are left as-is.
    """
    logic = logic.strip()
    m = _HASH_FUNC_RE.match(logic)
    if not m:
        return logic

    func  = m.group(1).upper()
    inner = m.group(2).strip()

    def _wrap(token):
        t = token.strip()
        if not t:
            return t
        if _LITERAL_RE.match(t):   # 'delimiter' — keep as-is
            return t
        if _SAFE_FUNC_RE.match(t): # already null-safe
            return t
        return f"COALESCE({t}::VARCHAR, '')"

    if func in ('MD5', 'SHA', 'SHA2'):
        # Split on || preserving the operator, then wrap each non-literal token
        tokens = re.split(r'(\|\|)', inner)
        result = []
        for tok in tokens:
            if tok.strip() == '||':
                result.append(' || ')
            else:
                result.append(_wrap(tok))
        return f"{func}({''.join(result)})"

    if func == 'HASH':
        # Snowflake HASH() — comma-separated arguments
        args = [a.strip() for a in inner.split(',')]
        return f"HASH({', '.join(_wrap(a) for a in args)})"

    return logic


def build_create_table_sql(table_name, mappings):
    lines = []
    for m in mappings:
        dt       = (m.target_data_type or '').upper().strip()
        sql_type = DATA_TYPE_MAP.get(dt, 'TEXT')
        suffix   = ' AUTOINCREMENT' if _is_identity(m) else ''
        lines.append(f'    {m.target_attribute_name}  {sql_type}{suffix}')
    cols = ',\n'.join(lines)
    return f'CREATE TABLE IF NOT EXISTS {table_name} (\n{cols}\n);'


_SKIP_TABLES = {'SYSTEM', 'SYS'}


def _is_join_condition(logic):
    """True when logic is a WHERE/JOIN condition (contains a bare = not part of !=, <=, >=, ==)."""
    stripped = re.sub(r"'[^']*'", '', logic)          # ignore string literals
    return bool(re.search(r'(?<![!<>=])=(?!=)', stripped))


def _extract_table_refs(expr):
    """Return unique table names found as TABLE.COLUMN references inside expr."""
    refs = re.findall(r'\b([A-Za-z_]\w*)\.(?:[A-Za-z_]\w*)\b', expr)
    seen, out = set(), []
    for r in refs:
        if r.upper() not in seen:
            seen.add(r.upper())
            out.append(r)
    return out


def _register(table, source_tables):
    if table and table.upper() not in _SKIP_TABLES and table not in source_tables:
        source_tables.append(table)


def build_insert_select_sql(table_name, mappings):
    target_cols  = []
    select_exprs = []
    source_tables = []
    where_conds   = []

    for m in mappings:
        if not m.target_attribute_name:
            continue

        # IDENTITY / AUTO_INCREMENT columns are generated by Snowflake — omit from INSERT
        if _is_identity(m):
            continue

        target_cols.append(m.target_attribute_name)

        mt        = (m.mapping_type or 'Direct').strip()
        MT        = mt.upper()
        raw_logic = (m.mapping_logic or '').strip()
        is_cond   = _is_join_condition(raw_logic)
        logic     = raw_logic if is_cond else _null_safe_hash(raw_logic)

        # Support comma-separated source tables and source attributes
        src_tbls = [t for t in (_src(t) for t in (m.source_table_name    or '').split(',')) if t]
        src_cols = [c for c in (_src(c) for c in (m.source_attribute_name or '').split(',')) if c]
        src_tbl  = src_tbls[0] if src_tbls else ''
        src_col  = src_cols[0] if src_cols else ''

        # Register all explicitly listed source tables
        for t in src_tbls:
            _register(t, source_tables)

        # ── mapping_logic is a JOIN / WHERE condition ─────────────
        if is_cond:
            # Extract every table referenced inside the condition expression
            for t in _extract_table_refs(raw_logic):
                _register(t, source_tables)
            # Split on AND to support multiple conditions in one cell
            for part in re.split(r'\bAND\b', raw_logic, flags=re.IGNORECASE):
                part = part.strip()
                if part and part not in where_conds:
                    where_conds.append(part)
            # The SELECT value is the source column resolved by the condition
            select_exprs.append(f'{src_tbl}.{src_col}' if src_tbl and src_col else 'NULL')
            continue

        # ── normal expression / direct / constant / lookup ────────
        if MT == 'DIRECT':
            if src_tbl and src_col:
                select_exprs.append(f'{src_tbl}.{src_col}')
            elif logic:
                select_exprs.append(logic)
            else:
                select_exprs.append('NULL')

        elif MT in ('EXPRESSION', 'DERIVED', 'TRANSFORMATION'):
            if logic:
                # Auto-register any TABLE.COLUMN refs embedded in the expression
                for t in _extract_table_refs(logic):
                    _register(t, source_tables)
                select_exprs.append(logic)
            else:
                select_exprs.append('NULL')

        elif MT in ('CONSTANT', 'HARDCODED'):
            if logic:
                try:
                    float(logic)
                    select_exprs.append(logic)
                except ValueError:
                    select_exprs.append(f"'{logic}'")
            else:
                select_exprs.append('NULL')

        elif MT == 'LOOKUP':
            _register(src_tbl, source_tables)
            select_exprs.append(logic if logic else 'NULL')

        else:
            select_exprs.append(logic if logic else 'NULL')

    if not target_cols:
        return f'-- No active column mappings for {table_name}'

    tc_sql = ',\n    '.join(target_cols)
    se_sql = ',\n    '.join(select_exprs)

    # FROM clause — SYSTEM/SYS already excluded by _register
    if source_tables:
        if len(source_tables) > 1 and where_conds:
            # Multiple tables with join conditions → LEFT OUTER JOIN ... ON
            on_clause = '\n  AND '.join(where_conds)
            frm_sql = '\nFROM ' + source_tables[0]
            for t in source_tables[1:]:
                frm_sql += f'\nLEFT OUTER JOIN {t} ON {on_clause}'
        else:
            frm_sql = '\nFROM ' + '\nJOIN '.join(source_tables)
            if where_conds:
                frm_sql += '\nWHERE ' + '\n  AND '.join(where_conds)
    else:
        frm_sql = ''

    return (
        f'INSERT INTO {table_name} (\n    {tc_sql}\n)'
        f'\nSELECT\n    {se_sql}{frm_sql};'
    )


with app.app_context():
    db.create_all()


@app.route('/api/mappings', methods=['GET'])
def get_mappings():
    query = STTMMapping.query

    search = request.args.get('search', '').strip()
    mapping_type = request.args.get('mapping_type', '').strip()
    status = request.args.get('status', '').strip()
    target_table = request.args.get('target_table', '').strip()

    if search:
        like = f'%{search}%'
        query = query.filter(
            db.or_(
                STTMMapping.target_table_name.ilike(like),
                STTMMapping.target_attribute_name.ilike(like),
                STTMMapping.source_table_name.ilike(like),
                STTMMapping.source_attribute_name.ilike(like),
                STTMMapping.mapping_logic.ilike(like),
                STTMMapping.notes.ilike(like),
            )
        )
    if mapping_type:
        query = query.filter(STTMMapping.mapping_type == mapping_type)
    if status:
        query = query.filter(STTMMapping.status == status)
    if target_table:
        query = query.filter(STTMMapping.target_table_name.ilike(f'%{target_table}%'))

    mappings = query.order_by(
        STTMMapping.target_table_name,
        STTMMapping.id
    ).all()
    return jsonify([m.to_dict() for m in mappings])


@app.route('/api/mappings', methods=['POST'])
def create_mapping():
    data = request.json or {}
    if not data.get('target_table_name') or not data.get('target_attribute_name'):
        return jsonify({'error': 'target_table_name and target_attribute_name are required'}), 400

    mapping = STTMMapping(
        target_table_name=data.get('target_table_name', ''),
        target_attribute_name=data.get('target_attribute_name', ''),
        target_data_type=data.get('target_data_type', ''),
        source_table_name=data.get('source_table_name', ''),
        source_attribute_name=data.get('source_attribute_name', ''),
        source_data_type=data.get('source_data_type', ''),
        mapping_type=data.get('mapping_type', 'Direct'),
        mapping_logic=data.get('mapping_logic', ''),
        transformation=data.get('transformation', ''),
        notes=data.get('notes', ''),
        status=data.get('status', 'Active'),
    )
    db.session.add(mapping)
    db.session.commit()
    return jsonify(mapping.to_dict()), 201


@app.route('/api/mappings/<int:mapping_id>', methods=['PUT'])
def update_mapping(mapping_id):
    mapping = STTMMapping.query.get_or_404(mapping_id)
    data = request.json or {}

    fields = [
        'target_table_name', 'target_attribute_name', 'target_data_type',
        'source_table_name', 'source_attribute_name', 'source_data_type',
        'mapping_type', 'mapping_logic', 'transformation', 'notes', 'status',
    ]
    for field in fields:
        if field in data:
            setattr(mapping, field, data[field])

    mapping.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(mapping.to_dict())


@app.route('/api/mappings/<int:mapping_id>', methods=['DELETE'])
def delete_mapping(mapping_id):
    mapping = STTMMapping.query.get_or_404(mapping_id)
    db.session.delete(mapping)
    db.session.commit()
    return jsonify({'message': 'Deleted successfully'})


@app.route('/api/mappings/bulk-delete', methods=['POST'])
def bulk_delete_mappings():
    ids = (request.json or {}).get('ids', [])
    if not ids:
        return jsonify({'error': 'No IDs provided'}), 400
    deleted = STTMMapping.query.filter(STTMMapping.id.in_(ids)).delete(synchronize_session=False)
    db.session.commit()
    return jsonify({'message': f'Deleted {deleted} mapping{"s" if deleted != 1 else ""}', 'count': deleted})


@app.route('/api/mappings/export', methods=['GET'])
def export_mappings():
    mappings = STTMMapping.query.order_by(
        STTMMapping.target_table_name, STTMMapping.target_attribute_name
    ).all()

    rows = [m.to_dict() for m in mappings]
    df = pd.DataFrame(rows)

    col_map = {
        'id': 'ID',
        'target_table_name': 'Target_Table_Name',
        'target_attribute_name': 'Target_Attribute_Name',
        'target_data_type': 'Target_Data_Type',
        'source_table_name': 'Source_Table_Name',
        'source_attribute_name': 'Source_Attribute_Name',
        'source_data_type': 'Source_Data_Type',
        'mapping_type': 'Mapping_Type',
        'mapping_logic': 'Mapping_Logic',
        'transformation': 'Transformation',
        'notes': 'Notes',
        'status': 'Status',
        'created_at': 'Created_At',
        'updated_at': 'Updated_At',
    }
    if not df.empty:
        df = df.rename(columns=col_map)

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        if not df.empty:
            df.to_excel(writer, index=False, sheet_name='STTM_Mappings')
            ws = writer.sheets['STTM_Mappings']
            # Auto-size columns
            for col in ws.columns:
                max_len = max((len(str(cell.value or '')) for cell in col), default=10)
                ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 60)
        else:
            pd.DataFrame(columns=list(col_map.values())).to_excel(
                writer, index=False, sheet_name='STTM_Mappings'
            )
    output.seek(0)

    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name='STTM_Mappings.xlsx',
    )


# Canonical column order used for positional fallback during import
IMPORT_FIELD_ORDER = [
    'target_table_name', 'target_attribute_name', 'target_data_type',
    'source_table_name',  'source_attribute_name',  'source_data_type',
    'mapping_type', 'mapping_logic', 'transformation', 'notes', 'status',
]


def _norm_col(name):
    """Normalize a column header to snake_case lowercase."""
    return re.sub(r'[\s\-_]+', '_', str(name).strip().lower())


@app.route('/api/mappings/import', methods=['POST'])
def import_mappings():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    filename = file.filename.lower()

    try:
        # keep_default_na=False / na_values=[] prevents pandas from converting
        # "NA", "N/A", "none" etc. to NaN — those strings must reach the DB intact.
        # sheet_name=None reads ALL sheets from an Excel file as {name: DataFrame}.
        if filename.endswith('.csv'):
            all_sheets = {'Sheet1': pd.read_csv(file, keep_default_na=False, na_values=[])}
        elif filename.endswith(('.xlsx', '.xls')):
            all_sheets = pd.read_excel(file, sheet_name=None, keep_default_na=False, na_values=[])
        else:
            return jsonify({'error': 'Unsupported file type. Use .csv or .xlsx'}), 400
    except Exception as e:
        return jsonify({'error': f'Failed to parse file: {str(e)}'}), 400

    # ── helpers ───────────────────────────────────────────────────
    def _val(row, key, default=''):
        v = str(row.get(key, default))
        return '' if v in ('nan', 'None', 'NaT') else v.strip()

    _STATUS_MAP = {'ACTIVE': 'Active', 'DRAFT': 'Draft', 'DEPRECATED': 'Deprecated'}
    _MT_MAP = {
        'DIRECT': 'Direct', 'DERIVED': 'Derived', 'LOOKUP': 'Lookup',
        'CONSTANT': 'Constant', 'EXPRESSION': 'Expression',
        'TRANSFORMATION': 'Transformation', 'HARDCODED': 'Hardcoded',
    }

    def _norm_status(raw):
        return _STATUS_MAP.get(raw.upper(), 'Active') if raw else 'Active'

    def _norm_mt(raw):
        return _MT_MAP.get(raw.upper(), raw) if raw else 'Direct'

    def _prepare_sheet(df):
        """Normalise column headers and apply positional fallback if needed."""
        df.columns = [_norm_col(c) for c in df.columns]
        if not {'target_table_name', 'target_attribute_name'}.intersection(df.columns):
            positional_map = {}
            field_idx = 0
            for col in df.columns:
                if field_idx >= len(IMPORT_FIELD_ORDER):
                    break
                if col in ('id', 'no', 'sl_no', 'sr_no', '#'):
                    continue
                positional_map[col] = IMPORT_FIELD_ORDER[field_idx]
                field_idx += 1
            df = df.rename(columns=positional_map)
        return df

    # ── process every sheet ───────────────────────────────────────
    count           = 0
    sheets_imported = 0

    for sheet_name, df in all_sheets.items():
        if df is None or df.empty:
            continue

        df = _prepare_sheet(df)

        sheet_count = 0
        for _, row in df.iterrows():
            target_table = _val(row, 'target_table_name')
            target_attr  = _val(row, 'target_attribute_name')
            if not target_table or not target_attr:
                continue

            mapping = STTMMapping(
                target_table_name     = target_table,
                target_attribute_name = target_attr,
                target_data_type      = _val(row, 'target_data_type'),
                source_table_name     = _val(row, 'source_table_name'),
                source_attribute_name = _val(row, 'source_attribute_name'),
                source_data_type      = _val(row, 'source_data_type'),
                mapping_type          = _norm_mt(_val(row, 'mapping_type')),
                mapping_logic         = _val(row, 'mapping_logic'),
                transformation        = _val(row, 'transformation'),
                notes                 = _val(row, 'notes'),
                status                = _norm_status(_val(row, 'status')),
            )
            db.session.add(mapping)
            sheet_count += 1

        if sheet_count:
            count += sheet_count
            sheets_imported += 1

    db.session.commit()

    if sheets_imported > 1:
        msg = f'Successfully imported {count} mappings from {sheets_imported} sheets'
    else:
        msg = f'Successfully imported {count} mappings'
    return jsonify({'message': msg, 'count': count, 'sheets': sheets_imported})


@app.route('/api/stats', methods=['GET'])
def get_stats():
    total      = STTMMapping.query.count()
    active     = STTMMapping.query.filter(db.func.upper(STTMMapping.status) == 'ACTIVE').count()
    draft      = STTMMapping.query.filter(db.func.upper(STTMMapping.status) == 'DRAFT').count()
    deprecated = STTMMapping.query.filter(db.func.upper(STTMMapping.status) == 'DEPRECATED').count()
    target_tables = db.session.query(STTMMapping.target_table_name).distinct().count()
    source_tables = db.session.query(STTMMapping.source_table_name).distinct().count()
    mapping_types = db.session.query(
        STTMMapping.mapping_type, db.func.count(STTMMapping.id)
    ).group_by(STTMMapping.mapping_type).all()

    return jsonify({
        'total': total,
        'active': active,
        'draft': draft,
        'deprecated': deprecated,
        'target_tables': target_tables,
        'source_tables': source_tables,
        'by_mapping_type': {mt: cnt for mt, cnt in mapping_types},
    })


# ── Execute: preview SQL ──────────────────────────────────────

@app.route('/api/execute/preview', methods=['POST'])
def execute_preview():
    data        = request.json or {}
    action      = data.get('action', 'create_tables')
    table_names = data.get('tables', [])

    query = STTMMapping.query.filter(db.func.upper(STTMMapping.status) == 'ACTIVE')
    if table_names:
        query = query.filter(STTMMapping.target_table_name.in_(table_names))
    mappings = query.order_by(
        STTMMapping.target_table_name, STTMMapping.id
    ).all()

    grouped = {}
    for m in mappings:
        grouped.setdefault(m.target_table_name, []).append(m)

    results = []
    for tbl in sorted(grouped):
        cols = grouped[tbl]
        sql  = (build_create_table_sql(tbl, cols)
                if action == 'create_tables'
                else build_insert_select_sql(tbl, cols))
        results.append({'table': tbl, 'sql': sql, 'column_count': len(cols)})

    return jsonify(results)


# ── Execute: run SQL on Snowflake ─────────────────────────────

@app.route('/api/execute/run', methods=['POST'])
def execute_run():
    data        = request.json or {}
    action      = data.get('action', 'create_tables')
    table_names = data.get('tables', [])

    query = STTMMapping.query.filter(db.func.upper(STTMMapping.status) == 'ACTIVE')
    if table_names:
        query = query.filter(STTMMapping.target_table_name.in_(table_names))
    mappings = query.order_by(
        STTMMapping.target_table_name, STTMMapping.id
    ).all()

    grouped = {}
    for m in mappings:
        grouped.setdefault(m.target_table_name, []).append(m)

    results = []
    for tbl in sorted(grouped):
        cols = grouped[tbl]
        sql  = (build_create_table_sql(tbl, cols)
                if action == 'create_tables'
                else build_insert_select_sql(tbl, cols))

        rows_affected, error_msg = run_sql_on_snowflake(sql)
        status = 'failed' if error_msg else 'success'

        log = ExecutionLog(
            action=action,
            target_table=tbl,
            status=status,
            sql_executed=sql,
            rows_affected=rows_affected,
            error_message=error_msg,
        )
        db.session.add(log)
        results.append({
            'table':         tbl,
            'status':        status,
            'sql':           sql,
            'rows_affected': rows_affected,
            'error':         error_msg,
        })

    db.session.commit()
    return jsonify(results)



# ── Execute: logs ─────────────────────────────────────────────

@app.route('/api/execute/logs', methods=['GET'])
def get_execution_logs():
    logs = (ExecutionLog.query
            .order_by(ExecutionLog.executed_at.desc())
            .limit(200).all())
    return jsonify([l.to_dict() for l in logs])


@app.route('/api/snowflake/tables', methods=['GET'])
def get_snowflake_tables():
    """Return table names that exist in the configured Snowflake schema."""
    try:
        cfg = _sf_cfg()
    except RuntimeError as exc:
        return jsonify({'tables': [], 'error': str(exc)})

    database = cfg['database']
    schema   = cfg['schema']
    try:
        with _SFSession() as sf:
            rows = sf.fetchall(
                f"SELECT TABLE_NAME FROM {database}.INFORMATION_SCHEMA.TABLES "
                f"WHERE TABLE_SCHEMA = '{schema.upper()}' ORDER BY TABLE_NAME"
            )
        return jsonify({'tables': [r[0] for r in rows]})
    except Exception as exc:
        return jsonify({'tables': [], 'error': str(exc)})


@app.route('/api/execute/run-sql', methods=['POST'])
def execute_run_sql():
    """Execute one or more DDL/DML statements supplied as raw SQL text."""
    data     = request.json or {}
    sql_text = data.get('sql', '').strip()
    if not sql_text:
        return jsonify({'error': 'No SQL provided'}), 400

    # Split on semicolons; skip blank lines and pure-comment statements
    raw_stmts = [s.strip() for s in sql_text.split(';') if s.strip()]
    statements = [s for s in raw_stmts if not s.lstrip().startswith('--')]

    if not statements:
        return jsonify({'error': 'No executable statements found (all lines are comments)'}), 400

    results = []
    for stmt in statements:
        rows, error = run_sql_on_snowflake(stmt)
        status = 'failed' if error else 'success'
        log = ExecutionLog(
            action='create_tables', target_table='(manual DDL)',
            status=status, sql_executed=stmt,
            rows_affected=rows, error_message=error,
        )
        db.session.add(log)
        results.append({'status': status, 'rows_affected': rows, 'error': error, 'sql': stmt})

    db.session.commit()
    failed = sum(1 for r in results if r['status'] == 'failed')
    overall = 'failed' if failed == len(results) else ('partial' if failed else 'success')
    return jsonify({'status': overall, 'total': len(results), 'failed': failed, 'results': results})


@app.route('/api/tables', methods=['GET'])
def get_tables():
    """Return all distinct target tables with total and active mapping counts."""
    total_rows = db.session.query(
        STTMMapping.target_table_name,
        db.func.count(STTMMapping.id).label('total'),
    ).group_by(STTMMapping.target_table_name).order_by(STTMMapping.target_table_name).all()

    active_rows = db.session.query(
        STTMMapping.target_table_name,
        db.func.count(STTMMapping.id).label('active'),
    ).filter(
        db.func.upper(STTMMapping.status) == 'ACTIVE'
    ).group_by(STTMMapping.target_table_name).all()

    active_map = {r.target_table_name: r.active for r in active_rows}

    return jsonify([{
        'table_name':      r.target_table_name,
        'total_mappings':  r.total,
        'active_mappings': active_map.get(r.target_table_name, 0),
    } for r in total_rows])


def _build_copy_sql(table_name, stage_path, file_format, delimiter, skip_header, on_error, purge):
    fmt = file_format.upper()
    if fmt == 'CSV':
        safe_delim = delimiter.replace("'", "\\'")
        fmt_clause = (
            f"FILE_FORMAT = (TYPE='CSV' FIELD_DELIMITER='{safe_delim}' "
            f"SKIP_HEADER={skip_header} NULL_IF=('NULL','null','') "
            f"EMPTY_FIELD_AS_NULL=TRUE TRIM_SPACE=TRUE)"
        )
    elif fmt == 'JSON':
        fmt_clause = "FILE_FORMAT = (TYPE='JSON' STRIP_OUTER_ARRAY=TRUE)"
    elif fmt == 'PARQUET':
        fmt_clause = "FILE_FORMAT = (TYPE='PARQUET')"
    elif fmt == 'ORC':
        fmt_clause = "FILE_FORMAT = (TYPE='ORC')"
    elif fmt == 'AVRO':
        fmt_clause = "FILE_FORMAT = (TYPE='AVRO')"
    else:
        fmt_clause = f"FILE_FORMAT = (TYPE='{fmt}')"

    purge_clause = 'PURGE=TRUE' if purge else 'PURGE=FALSE'
    return (
        f"COPY INTO {table_name}\n"
        f"FROM {stage_path}\n"
        f"{fmt_clause}\n"
        f"ON_ERROR='{on_error}'\n"
        f"{purge_clause};"
    )


_BATCH_SIZE = 500  # rows per INSERT batch for local file uploads


def _df_to_sql_value(v):
    """Convert a pandas cell value to a SQL literal."""
    if v is None:
        return 'NULL'
    try:
        if pd.isna(v):
            return 'NULL'
    except (TypeError, ValueError):
        pass
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


@app.route('/api/execute/stage-load', methods=['POST'])
def execute_stage_load():
    table_name  = request.form.get('table_name',  '').strip()
    source_type = request.form.get('source_type', 'local')
    stage_path  = request.form.get('stage_path',  '').strip()
    file_format = request.form.get('file_format', 'CSV').upper()
    delimiter   = request.form.get('delimiter',   ',')
    skip_header = int(request.form.get('skip_header', '1'))
    on_error    = request.form.get('on_error',    'ABORT_STATEMENT')
    purge       = request.form.get('purge', 'false').lower() == 'true'

    if not table_name:
        return jsonify({'error': 'table_name is required'}), 400

    try:
        if source_type == 'local':
            # ── Read file with pandas → batched INSERT (no PUT needed) ──
            f_obj = request.files.get('file')
            if not f_obj:
                return jsonify({'error': 'No file provided for local source'}), 400

            try:
                if file_format == 'CSV':
                    df = pd.read_csv(f_obj, sep=delimiter,
                                     header=0 if skip_header else None,
                                     keep_default_na=False, na_values=[])
                elif file_format == 'JSON':
                    df = pd.read_json(f_obj)
                elif file_format == 'PARQUET':
                    df = pd.read_parquet(f_obj)
                else:
                    return jsonify({
                        'error': f'{file_format} local upload not supported; '
                                 'use Stage/URL source for this format'
                    }), 400
            except Exception as e:
                return jsonify({'error': f'Failed to read file: {e}'}), 400

            if df.empty:
                return jsonify({'status': 'success', 'rows_affected': 0,
                                'sql': f'-- {table_name}: file was empty'})

            rows_inserted = 0
            with _SFSession() as sf:
                for i in range(0, len(df), _BATCH_SIZE):
                    chunk = df.iloc[i:i + _BATCH_SIZE]
                    value_rows = []
                    for _, row in chunk.iterrows():
                        value_rows.append(
                            '(' + ', '.join(_df_to_sql_value(v) for v in row) + ')'
                        )
                    batch_sql = f"INSERT INTO {table_name} VALUES\n" + ',\n'.join(value_rows)
                    _, err = sf.execute(batch_sql)
                    if err:
                        raise RuntimeError(err)
                    rows_inserted += len(chunk)

            sql_desc = f'INSERT INTO {table_name} ({rows_inserted} rows, batch mode)'
            log = ExecutionLog(action='stage_load', target_table=table_name,
                               status='success', sql_executed=sql_desc,
                               rows_affected=rows_inserted)
            db.session.add(log)
            db.session.commit()
            return jsonify({'status': 'success', 'rows_affected': rows_inserted, 'sql': sql_desc})

        elif source_type == 'stage':
            # ── COPY INTO from Snowflake stage / external URL ──
            if not stage_path:
                return jsonify({'error': 'stage_path is required for stage source'}), 400
            sql = _build_copy_sql(table_name, stage_path, file_format,
                                  str(delimiter), str(skip_header), on_error, purge)
            with _SFSession() as sf:
                rows, err = sf.execute(sql)

            status = 'failed' if err else 'success'
            log = ExecutionLog(action='stage_load', target_table=table_name,
                               status=status, sql_executed=sql,
                               rows_affected=rows, error_message=err)
            db.session.add(log)
            db.session.commit()
            if err:
                return jsonify({'status': 'failed', 'error': err, 'sql': sql}), 500
            return jsonify({'status': 'success', 'rows_affected': rows, 'sql': sql})

        else:
            return jsonify({'error': f'Unknown source_type: {source_type}'}), 400

    except Exception as exc:
        err_str = str(exc)
        log = ExecutionLog(action='stage_load', target_table=table_name,
                           status='failed', sql_executed='', rows_affected=0,
                           error_message=err_str)
        db.session.add(log)
        db.session.commit()
        return jsonify({'status': 'failed', 'error': err_str}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)
