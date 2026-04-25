from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from dotenv import load_dotenv
import pandas as pd
import sqlite3
import io
import os

load_dotenv()   # reads .env from the backend directory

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


# ── Snowflake configuration ───────────────────────────────────

class SnowflakeConfig(db.Model):
    __tablename__ = 'snowflake_config'

    id         = db.Column(db.Integer,    primary_key=True)
    account    = db.Column(db.String(300), default='')      # e.g. xy12345.us-east-1
    warehouse  = db.Column(db.String(200), default='')
    database   = db.Column(db.String(200), default='sf_db')
    schema     = db.Column(db.String(200), default='public')
    role       = db.Column(db.String(200), default='')
    updated_at = db.Column(db.DateTime,   default=datetime.utcnow)

    # credentials come from .env — never stored in the DB
    @staticmethod
    def _env_user():
        return os.environ.get('SNOWFLAKE_USER', '').strip()

    @staticmethod
    def _env_pass():
        return os.environ.get('SNOWFLAKE_PASSWORD', '').strip()

    def is_configured(self):
        return bool(
            self.account
            and self.warehouse
            and self._env_user()
            and self._env_pass()
        )

    def to_dict(self):
        env_user = self._env_user()
        return {
            'account':       self.account    or '',
            'warehouse':     self.warehouse  or '',
            'database':      self.database   or 'sf_db',
            'schema':        self.schema     or 'public',
            'role':          self.role       or '',
            'is_configured': self.is_configured(),
            'env_user':      env_user,
            'has_env_creds': bool(env_user and self._env_pass()),
            'updated_at':    self.updated_at.isoformat() if self.updated_at else None,
        }


def _get_snowflake_conn():
    """Return an open snowflake.connector connection, or raise on error."""
    cfg      = SnowflakeConfig.query.first() or SnowflakeConfig()
    sf_user  = SnowflakeConfig._env_user()
    sf_pass  = SnowflakeConfig._env_pass()

    if not sf_user or not sf_pass:
        raise RuntimeError(
            'SNOWFLAKE_USER and SNOWFLAKE_PASSWORD are not set in the .env file.'
        )
    if not cfg.account:
        raise RuntimeError(
            'Snowflake account is not configured. Click the Snowflake button to set it.'
        )
    if not cfg.warehouse:
        raise RuntimeError(
            'Snowflake warehouse is not configured. Click the Snowflake button to set it.'
        )

    import snowflake.connector
    return snowflake.connector.connect(
        account=cfg.account,
        user=sf_user,
        password=sf_pass,
        warehouse=cfg.warehouse,
        database=cfg.database  or 'sf_db',
        schema=cfg.schema      or 'public',
        role=cfg.role          or None,
    )


def run_sql_on_snowflake(sql_statement):
    """Execute one SQL statement on Snowflake.
    Returns (rows_affected: int, error: str|None).
    """
    try:
        conn   = _get_snowflake_conn()
        cursor = conn.cursor()
        cursor.execute(sql_statement)
        rows = max(cursor.rowcount, 0)
        cursor.close()
        conn.close()
        return rows, None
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


def build_create_table_sql(table_name, mappings):
    lines = []
    for m in mappings:
        dt       = (m.target_data_type or '').upper().strip()
        sql_type = DATA_TYPE_MAP.get(dt, 'TEXT')
        lines.append(f'    {m.target_attribute_name}  {sql_type}')
    cols = ',\n'.join(lines)
    return f'CREATE TABLE IF NOT EXISTS {table_name} (\n{cols}\n);'


def build_insert_select_sql(table_name, mappings):
    target_cols  = []
    select_exprs = []
    source_tables = []

    for m in mappings:
        if not m.target_attribute_name:
            continue
        target_cols.append(m.target_attribute_name)

        mt     = (m.mapping_type   or 'Direct').strip()
        logic  = (m.mapping_logic  or '').strip()
        src_tbl = (m.source_table_name  or '').strip()
        src_col = (m.source_attribute_name or '').strip()

        if mt == 'Direct':
            if src_tbl and src_col:
                if src_tbl not in source_tables:
                    source_tables.append(src_tbl)
                select_exprs.append(f'{src_tbl}.{src_col}')
            elif logic:
                select_exprs.append(logic)
            else:
                select_exprs.append('NULL')

        elif mt in ('Expression', 'Derived', 'Transformation'):
            if logic:
                if src_tbl and src_tbl not in source_tables:
                    source_tables.append(src_tbl)
                select_exprs.append(logic)
            else:
                select_exprs.append('NULL')

        elif mt in ('Constant', 'Hardcoded'):
            if logic:
                try:
                    float(logic)
                    select_exprs.append(logic)
                except ValueError:
                    select_exprs.append(f"'{logic}'")
            else:
                select_exprs.append('NULL')

        elif mt == 'Lookup':
            if src_tbl and src_tbl not in source_tables:
                source_tables.append(src_tbl)
            select_exprs.append(logic if logic else 'NULL')

        else:
            select_exprs.append(logic if logic else 'NULL')

    if not target_cols:
        return f'-- No active column mappings for {table_name}'

    tc_sql  = ',\n    '.join(target_cols)
    se_sql  = ',\n    '.join(select_exprs)
    frm_sql = '\nFROM ' + '\nJOIN '.join(source_tables) if source_tables else ''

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
        STTMMapping.target_attribute_name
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


@app.route('/api/mappings/import', methods=['POST'])
def import_mappings():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    filename = file.filename.lower()

    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(file)
        elif filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(file)
        else:
            return jsonify({'error': 'Unsupported file type. Use .csv or .xlsx'}), 400
    except Exception as e:
        return jsonify({'error': f'Failed to parse file: {str(e)}'}), 400

    df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]

    count = 0
    for _, row in df.iterrows():
        target_table = str(row.get('target_table_name', '')).strip()
        target_attr = str(row.get('target_attribute_name', '')).strip()
        if not target_table or not target_attr or target_table == 'nan':
            continue

        mapping = STTMMapping(
            target_table_name=target_table,
            target_attribute_name=target_attr,
            target_data_type=str(row.get('target_data_type', '')).replace('nan', ''),
            source_table_name=str(row.get('source_table_name', '')).replace('nan', ''),
            source_attribute_name=str(row.get('source_attribute_name', '')).replace('nan', ''),
            source_data_type=str(row.get('source_data_type', '')).replace('nan', ''),
            mapping_type=str(row.get('mapping_type', 'Direct')).replace('nan', 'Direct'),
            mapping_logic=str(row.get('mapping_logic', '')).replace('nan', ''),
            transformation=str(row.get('transformation', '')).replace('nan', ''),
            notes=str(row.get('notes', '')).replace('nan', ''),
            status=str(row.get('status', 'Active')).replace('nan', 'Active'),
        )
        db.session.add(mapping)
        count += 1

    db.session.commit()
    return jsonify({'message': f'Successfully imported {count} mappings'})


@app.route('/api/stats', methods=['GET'])
def get_stats():
    total = STTMMapping.query.count()
    active = STTMMapping.query.filter_by(status='Active').count()
    draft = STTMMapping.query.filter_by(status='Draft').count()
    deprecated = STTMMapping.query.filter_by(status='Deprecated').count()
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

    query = STTMMapping.query.filter_by(status='Active')
    if table_names:
        query = query.filter(STTMMapping.target_table_name.in_(table_names))
    mappings = query.order_by(
        STTMMapping.target_table_name, STTMMapping.target_attribute_name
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

    query = STTMMapping.query.filter_by(status='Active')
    if table_names:
        query = query.filter(STTMMapping.target_table_name.in_(table_names))
    mappings = query.order_by(
        STTMMapping.target_table_name, STTMMapping.target_attribute_name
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


# ── Snowflake config endpoints ────────────────────────────────

@app.route('/api/snowflake/config', methods=['GET'])
def get_snowflake_config():
    cfg = SnowflakeConfig.query.first()
    if not cfg:
        cfg = SnowflakeConfig()
    return jsonify(cfg.to_dict())


@app.route('/api/snowflake/config', methods=['POST'])
def save_snowflake_config():
    data = request.json or {}
    cfg  = SnowflakeConfig.query.first()
    if not cfg:
        cfg = SnowflakeConfig()
        db.session.add(cfg)

    # Only non-credential fields are stored; credentials live in .env
    for field in ['account', 'warehouse', 'database', 'schema', 'role']:
        if field in data:
            setattr(cfg, field, data[field])
    cfg.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(cfg.to_dict())


@app.route('/api/snowflake/test', methods=['POST'])
def test_snowflake_config():
    data     = request.json or {}
    sf_user  = SnowflakeConfig._env_user()
    sf_pass  = SnowflakeConfig._env_pass()

    if not sf_user or not sf_pass:
        return jsonify({
            'success': False,
            'message': 'SNOWFLAKE_USER and SNOWFLAKE_PASSWORD are not set in backend/.env',
        }), 400

    try:
        import snowflake.connector
        conn = snowflake.connector.connect(
            account=data.get('account', ''),
            user=sf_user,
            password=sf_pass,
            warehouse=data.get('warehouse', ''),
            database=data.get('database', 'sf_db') or 'sf_db',
            schema=data.get('schema',   'public')  or 'public',
            role=data.get('role') or None,
            login_timeout=10,
        )
        version = conn.cursor().execute('SELECT CURRENT_VERSION()').fetchone()[0]
        conn.close()
        return jsonify({
            'success': True,
            'message': f'Connected as {sf_user}  ·  Snowflake {version}',
        })
    except Exception as exc:
        return jsonify({'success': False, 'message': str(exc)}), 400


# ── Execute: logs ─────────────────────────────────────────────

@app.route('/api/execute/logs', methods=['GET'])
def get_execution_logs():
    logs = (ExecutionLog.query
            .order_by(ExecutionLog.executed_at.desc())
            .limit(200).all())
    return jsonify([l.to_dict() for l in logs])


if __name__ == '__main__':
    app.run(debug=True, port=5000)
