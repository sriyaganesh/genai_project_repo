import React, { useState, useMemo } from 'react';

const PAGE_SIZES = [25, 50, 100];

const MAPPING_TYPE_CLASS = {
  Direct:         'badge-direct',
  Derived:        'badge-derived',
  Lookup:         'badge-lookup',
  Constant:       'badge-constant',
  Expression:     'badge-expression',
  Transformation: 'badge-transformation',
  Hardcoded:      'badge-hardcoded',
};

const STATUS_CLASS = {
  Active:     'badge-active',
  Draft:      'badge-draft',
  Deprecated: 'badge-deprecated',
};

const COLUMNS = [
  { key: 'target_table_name',     label: 'Target Table',     sortable: true },
  { key: 'target_attribute_name', label: 'Target Attribute', sortable: true },
  { key: 'target_data_type',      label: 'Target DType',     sortable: false },
  { key: 'source_table_name',     label: 'Source Table',     sortable: true },
  { key: 'source_attribute_name', label: 'Source Attribute', sortable: true },
  { key: 'source_data_type',      label: 'Source DType',     sortable: false },
  { key: 'mapping_type',          label: 'Mapping Type',     sortable: true },
  { key: 'mapping_logic',         label: 'Mapping Logic',    sortable: false },
  { key: 'transformation',        label: 'Transformation',   sortable: false },
  { key: 'notes',                 label: 'Notes',            sortable: false },
  { key: 'status',                label: 'Status',           sortable: true },
];

function truncate(str, max = 80) {
  if (!str) return '—';
  return str.length > max ? str.slice(0, max) + '…' : str;
}

const COPY_FIELDS = [
  'target_table_name', 'target_attribute_name', 'target_data_type',
  'source_table_name', 'source_attribute_name', 'source_data_type',
  'mapping_type', 'mapping_logic', 'transformation', 'notes', 'status',
];

const COPY_HEADERS = [
  'Target_Table_Name', 'Target_Attribute_Name', 'Target_Data_Type',
  'Source_Table_Name', 'Source_Attribute_Name', 'Source_Data_Type',
  'Mapping_Type', 'Mapping_Logic', 'Transformation', 'Notes', 'Status',
];

export default function STTMTable({ mappings, onEdit, onDelete }) {
  const [sort, setSort]         = useState({ key: 'target_table_name', dir: 'asc' });
  const [page, setPage]         = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [copiedId, setCopiedId] = useState(null);

  const handleCopy = (m) => {
    const headerRow = COPY_HEADERS.join('\t');
    const valueRow  = COPY_FIELDS.map(f => (m[f] || '').toString().replace(/\t/g, ' ')).join('\t');
    navigator.clipboard.writeText(`${headerRow}\n${valueRow}`).then(() => {
      setCopiedId(m.id);
      setTimeout(() => setCopiedId(null), 1800);
    });
  };

  const handleSort = (key) => {
    setSort(prev =>
      prev.key === key
        ? { key, dir: prev.dir === 'asc' ? 'desc' : 'asc' }
        : { key, dir: 'asc' }
    );
    setPage(1);
  };

  const sorted = useMemo(() => {
    const data = [...mappings];
    data.sort((a, b) => {
      const av = (a[sort.key] || '').toString().toLowerCase();
      const bv = (b[sort.key] || '').toString().toLowerCase();
      if (av < bv) return sort.dir === 'asc' ? -1 :  1;
      if (av > bv) return sort.dir === 'asc' ?  1 : -1;
      return 0;
    });
    return data;
  }, [mappings, sort]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const safePage   = Math.min(page, totalPages);
  const pageData   = sorted.slice((safePage - 1) * pageSize, safePage * pageSize);

  const SortIcon = ({ col }) => {
    if (!col.sortable) return null;
    if (sort.key !== col.key) return <span className="sort-icon">⇅</span>;
    return <span className="sort-icon">{sort.dir === 'asc' ? '↑' : '↓'}</span>;
  };

  const pageNums = () => {
    const pages = [];
    const delta = 2;
    const left  = safePage - delta;
    const right = safePage + delta + 1;
    let last = 0;
    for (let i = 1; i <= totalPages; i++) {
      if (i === 1 || i === totalPages || (i >= left && i < right)) {
        if (last && i - last !== 1) pages.push('…');
        pages.push(i);
        last = i;
      }
    }
    return pages;
  };

  return (
    <div className="table-card">
      <div className="table-header-row">
        <span className="table-title">
          Mappings
          <span className="row-count">({mappings.length} total)</span>
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: '.8rem', color: '#64748b' }}>Rows per page:</span>
          <select
            className="page-size-select"
            value={pageSize}
            onChange={e => { setPageSize(Number(e.target.value)); setPage(1); }}
          >
            {PAGE_SIZES.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
      </div>

      <div className="table-scroll">
        <table className="sttm-table">
          <thead>
            <tr>
              <th style={{ width: 40 }}>#</th>
              {COLUMNS.map(col => (
                <th
                  key={col.key}
                  className={sort.key === col.key ? 'sorted' : ''}
                  onClick={() => col.sortable && handleSort(col.key)}
                  style={{ cursor: col.sortable ? 'pointer' : 'default' }}
                >
                  {col.label} <SortIcon col={col} />
                </th>
              ))}
              <th style={{ width: 126, textAlign: 'center' }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {pageData.length === 0 ? (
              <tr>
                <td colSpan={COLUMNS.length + 2}>
                  <div className="empty-state">
                    <div className="empty-icon">📋</div>
                    <h3>No mappings found</h3>
                    <p>Add your first mapping or adjust the filters.</p>
                  </div>
                </td>
              </tr>
            ) : (
              pageData.map((m, idx) => (
                <tr key={m.id}>
                  <td className="number">{(safePage - 1) * pageSize + idx + 1}</td>
                  <td className="table-name">{m.target_table_name || '—'}</td>
                  <td className="attr-name">{m.target_attribute_name || '—'}</td>
                  <td className="data-type">{m.target_data_type || '—'}</td>
                  <td className="table-name">{m.source_table_name || '—'}</td>
                  <td className="attr-name">{m.source_attribute_name || '—'}</td>
                  <td className="data-type">{m.source_data_type || '—'}</td>
                  <td>
                    <span className={`badge ${MAPPING_TYPE_CLASS[m.mapping_type] || 'badge-hardcoded'}`}>
                      {m.mapping_type || '—'}
                    </span>
                  </td>
                  <td className="logic">
                    <span
                      className="logic-text"
                      title={m.mapping_logic || ''}
                    >
                      {m.mapping_logic || '—'}
                    </span>
                  </td>
                  <td className="logic">
                    <span className="logic-text" title={m.transformation || ''}>
                      {m.transformation || '—'}
                    </span>
                  </td>
                  <td className="logic">
                    <span className="logic-text" title={m.notes || ''}>
                      {m.notes || '—'}
                    </span>
                  </td>
                  <td>
                    <span className={`badge ${STATUS_CLASS[m.status] || 'badge-draft'}`}>
                      {m.status || 'Active'}
                    </span>
                  </td>
                  <td className="actions">
                    <button
                      className="btn btn-sm btn-icon"
                      onClick={() => handleCopy(m)}
                      title="Copy row to clipboard (paste into Excel)"
                      style={
                        copiedId === m.id
                          ? { background: '#dcfce7', color: '#15803d', border: '1px solid #86efac', marginRight: 4 }
                          : { background: '#f0fdf4', color: '#15803d', border: '1px solid #bbf7d0', marginRight: 4 }
                      }
                    >
                      {copiedId === m.id ? '✓' : '⎘'}
                    </button>
                    <button
                      className="btn btn-outline btn-sm btn-icon"
                      onClick={() => onEdit(m)}
                      title="Edit"
                      style={{ marginRight: 4 }}
                    >
                      ✏️
                    </button>
                    <button
                      className="btn btn-sm btn-icon"
                      onClick={() => onDelete(m.id)}
                      title="Delete"
                      style={{ background: '#fee2e2', color: '#991b1b', border: '1px solid #fca5a5' }}
                    >
                      🗑️
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {sorted.length > 0 && (
        <div className="pagination">
          <span className="pagination-info">
            Showing {(safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, sorted.length)} of {sorted.length}
          </span>
          <div className="pagination-controls">
            <button
              className="page-btn"
              disabled={safePage === 1}
              onClick={() => setPage(1)}
            >«</button>
            <button
              className="page-btn"
              disabled={safePage === 1}
              onClick={() => setPage(p => p - 1)}
            >‹</button>
            {pageNums().map((p, i) =>
              p === '…'
                ? <span key={`ellipsis-${i}`} style={{ padding: '0 4px', color: '#94a3b8' }}>…</span>
                : <button
                    key={p}
                    className={`page-btn ${safePage === p ? 'active' : ''}`}
                    onClick={() => setPage(p)}
                  >{p}</button>
            )}
            <button
              className="page-btn"
              disabled={safePage === totalPages}
              onClick={() => setPage(p => p + 1)}
            >›</button>
            <button
              className="page-btn"
              disabled={safePage === totalPages}
              onClick={() => setPage(totalPages)}
            >»</button>
          </div>
        </div>
      )}
    </div>
  );
}
