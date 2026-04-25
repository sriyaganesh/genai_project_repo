import React, { useRef } from 'react';

const MAPPING_TYPES = ['Direct', 'Derived', 'Lookup', 'Constant', 'Expression', 'Transformation', 'Hardcoded'];
const STATUSES = ['Active', 'Draft', 'Deprecated'];

export default function FilterBar({
  filters, onFilterChange,
  onAddNew, onExport, onImport,
  onSnowflakeConfig, snowflakeConfigured,
}) {
  const fileRef = useRef(null);

  const set = (key, value) => onFilterChange(prev => ({ ...prev, [key]: value }));

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) { onImport(file); e.target.value = ''; }
  };

  const handleReset = () => onFilterChange({ search: '', mapping_type: '', status: '' });
  const hasFilters  = filters.search || filters.mapping_type || filters.status;

  return (
    <div className="filter-bar">
      {/* Search */}
      <div className="search-wrap">
        <span className="search-icon">🔍</span>
        <input
          type="text"
          placeholder="Search mappings…"
          value={filters.search}
          onChange={e => set('search', e.target.value)}
        />
      </div>

      {/* Mapping Type */}
      <select value={filters.mapping_type} onChange={e => set('mapping_type', e.target.value)}>
        <option value="">All Mapping Types</option>
        {MAPPING_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
      </select>

      {/* Status */}
      <select value={filters.status} onChange={e => set('status', e.target.value)}>
        <option value="">All Statuses</option>
        {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}
      </select>

      {hasFilters && (
        <button className="btn btn-outline btn-sm" onClick={handleReset} title="Clear filters">
          ✕ Clear
        </button>
      )}

      <div className="filter-spacer" />

      {/* Import */}
      <input ref={fileRef} type="file" accept=".csv,.xlsx,.xls"
        style={{ display: 'none' }} onChange={handleFileChange} />
      <button className="btn btn-outline btn-sm" onClick={() => fileRef.current.click()}
        title="Import from Excel / CSV">
        📥 Import
      </button>

      {/* Export */}
      <button className="btn btn-outline btn-sm" onClick={onExport} title="Export to Excel">
        📤 Export
      </button>

      {/* Snowflake config */}
      <button
        className={`btn btn-sm ${snowflakeConfigured ? 'btn-sf-ok' : 'btn-sf-warn'}`}
        onClick={onSnowflakeConfig}
        title={snowflakeConfigured ? 'Snowflake connected — click to edit' : 'Configure Snowflake connection'}
      >
        <span className="sf-dot" />
        Snowflake
      </button>

      {/* Add New */}
      <button className="btn btn-primary" onClick={onAddNew}>
        + Add Mapping
      </button>
    </div>
  );
}
