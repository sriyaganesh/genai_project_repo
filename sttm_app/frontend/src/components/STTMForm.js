import React, { useState, useEffect } from 'react';

const MAPPING_TYPES = ['Direct', 'Derived', 'Lookup', 'Constant', 'Expression', 'Transformation', 'Hardcoded'];
const STATUSES      = ['Active', 'Draft', 'Deprecated'];
const DATA_TYPES    = ['VARCHAR', 'VARCHAR2', 'CHAR', 'NVARCHAR', 'TEXT', 'INT', 'INTEGER', 'BIGINT',
                       'SMALLINT', 'DECIMAL', 'NUMERIC', 'FLOAT', 'DOUBLE', 'REAL', 'DATE', 'DATETIME',
                       'TIMESTAMP', 'BOOLEAN', 'BLOB', 'CLOB', 'NUMBER', 'Other'];

const EMPTY = {
  target_table_name:     '',
  target_attribute_name: '',
  target_data_type:      '',
  source_table_name:     '',
  source_attribute_name: '',
  source_data_type:      '',
  mapping_type:          'Direct',
  mapping_logic:         '',
  transformation:        '',
  notes:                 '',
  status:                'Active',
};

export default function STTMForm({ mapping, onSave, onClose }) {
  const [form,   setForm]   = useState(mapping ? { ...mapping } : { ...EMPTY });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const handleKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', handleKey);
    return () => document.removeEventListener('keydown', handleKey);
  }, [onClose]);

  const set = (key, value) => {
    setForm(prev => ({ ...prev, [key]: value }));
    if (errors[key]) setErrors(prev => ({ ...prev, [key]: '' }));
  };

  const validate = () => {
    const errs = {};
    if (!form.target_table_name.trim())     errs.target_table_name     = 'Required';
    if (!form.target_attribute_name.trim()) errs.target_attribute_name = 'Required';
    if (!form.mapping_type)                 errs.mapping_type          = 'Required';
    return errs;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errs = validate();
    if (Object.keys(errs).length) { setErrors(errs); return; }
    setSaving(true);
    await onSave(form);
    setSaving(false);
  };

  const Field = ({ id, label, required, children }) => (
    <div className={`form-group${children?.props?.style?.gridColumn ? ' full' : ''}`}>
      <label htmlFor={id}>
        {label}{required && <span className="required"> *</span>}
      </label>
      {children}
      {errors[id] && <span className="field-error">{errors[id]}</span>}
    </div>
  );

  return (
    <div className="modal-backdrop" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal">
        {/* Header */}
        <div className="modal-header">
          <span className="modal-title">
            {mapping ? '✏️  Edit Mapping' : '+ New Mapping'}
          </span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {/* Body */}
        <form onSubmit={handleSubmit}>
          <div className="modal-body">

            {/* ── Target ── */}
            <div className="form-section-title">Target</div>
            <div className="form-grid-3">
              <div className="form-group">
                <label htmlFor="target_table_name">Target Table <span className="required">*</span></label>
                <input
                  id="target_table_name"
                  value={form.target_table_name}
                  onChange={e => set('target_table_name', e.target.value)}
                  placeholder="e.g. DIM_CUSTOMER"
                  className={errors.target_table_name ? 'error' : ''}
                />
                {errors.target_table_name && <span className="field-error">{errors.target_table_name}</span>}
              </div>

              <div className="form-group">
                <label htmlFor="target_attribute_name">Target Attribute <span className="required">*</span></label>
                <input
                  id="target_attribute_name"
                  value={form.target_attribute_name}
                  onChange={e => set('target_attribute_name', e.target.value)}
                  placeholder="e.g. CUSTOMER_ID"
                  className={errors.target_attribute_name ? 'error' : ''}
                />
                {errors.target_attribute_name && <span className="field-error">{errors.target_attribute_name}</span>}
              </div>

              <div className="form-group">
                <label htmlFor="target_data_type">Target Data Type</label>
                <select
                  id="target_data_type"
                  value={form.target_data_type}
                  onChange={e => set('target_data_type', e.target.value)}
                >
                  <option value="">— Select —</option>
                  {DATA_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
            </div>

            {/* ── Source ── */}
            <div className="form-section-title">Source</div>
            <div className="form-grid-3">
              <div className="form-group">
                <label htmlFor="source_table_name">Source Table</label>
                <input
                  id="source_table_name"
                  value={form.source_table_name}
                  onChange={e => set('source_table_name', e.target.value)}
                  placeholder="e.g. STG_CUSTOMER"
                />
              </div>

              <div className="form-group">
                <label htmlFor="source_attribute_name">Source Attribute</label>
                <input
                  id="source_attribute_name"
                  value={form.source_attribute_name}
                  onChange={e => set('source_attribute_name', e.target.value)}
                  placeholder="e.g. CUST_ID"
                />
              </div>

              <div className="form-group">
                <label htmlFor="source_data_type">Source Data Type</label>
                <select
                  id="source_data_type"
                  value={form.source_data_type}
                  onChange={e => set('source_data_type', e.target.value)}
                >
                  <option value="">— Select —</option>
                  {DATA_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
            </div>

            {/* ── Mapping ── */}
            <div className="form-section-title">Mapping</div>
            <div className="form-grid">
              <div className="form-group">
                <label htmlFor="mapping_type">Mapping Type <span className="required">*</span></label>
                <select
                  id="mapping_type"
                  value={form.mapping_type}
                  onChange={e => set('mapping_type', e.target.value)}
                  className={errors.mapping_type ? 'error' : ''}
                >
                  {MAPPING_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
                {errors.mapping_type && <span className="field-error">{errors.mapping_type}</span>}
              </div>

              <div className="form-group">
                <label htmlFor="status">Status</label>
                <select
                  id="status"
                  value={form.status}
                  onChange={e => set('status', e.target.value)}
                >
                  {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>

              <div className="form-group full">
                <label htmlFor="mapping_logic">Mapping Logic</label>
                <textarea
                  id="mapping_logic"
                  value={form.mapping_logic}
                  onChange={e => set('mapping_logic', e.target.value)}
                  placeholder="e.g. STG_CUSTOMER.CUST_ID  or  COALESCE(src.FIRST_NAME, 'Unknown')"
                  rows={3}
                />
              </div>

              <div className="form-group full">
                <label htmlFor="transformation">Transformation</label>
                <textarea
                  id="transformation"
                  value={form.transformation}
                  onChange={e => set('transformation', e.target.value)}
                  placeholder="e.g. UPPER(TRIM(source_col)), date format conversion, type cast…"
                  rows={2}
                />
              </div>

              <div className="form-group full">
                <label htmlFor="notes">Notes</label>
                <textarea
                  id="notes"
                  value={form.notes}
                  onChange={e => set('notes', e.target.value)}
                  placeholder="Business rules, assumptions, data quality notes…"
                  rows={2}
                />
              </div>
            </div>

          </div>

          {/* Footer */}
          <div className="modal-footer">
            <button type="button" className="btn btn-outline" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving…' : (mapping ? 'Update Mapping' : 'Create Mapping')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
