from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import pandas as pd
import io
import os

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


if __name__ == '__main__':
    app.run(debug=True, port=5000)
