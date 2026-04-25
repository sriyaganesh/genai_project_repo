import React, { useState, useMemo, useEffect, useCallback } from 'react';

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

const DETAIL_COLS = [
  { key: 'target_attribute_name', label: 'Target Attribute' },
  { key: 'target_data_type',      label: 'Target DType'     },
  { key: 'source_table_name',     label: 'Source Table'     },
  { key: 'source_attribute_name', label: 'Source Attribute' },
  { key: 'source_data_type',      label: 'Source DType'     },
  { key: 'mapping_type',          label: 'Mapping Type'     },
  { key: 'mapping_logic',         label: 'Mapping Logic'    },
  { key: 'transformation',        label: 'Transformation'   },
  { key: 'notes',                 label: 'Notes'            },
  { key: 'status',                label: 'Status'           },
];

function Pagination({ current, total, count, pageSize, onPage }) {
  if (count === 0) return null;

  const pageNums = () => {
    const pages = [];
    const delta = 2;
    let last = 0;
    for (let i = 1; i <= total; i++) {
      if (i === 1 || i === total || (i >= current - delta && i <= current + delta)) {
        if (last && i - last !== 1) pages.push('…');
        pages.push(i);
        last = i;
      }
    }
    return pages;
  };

  return (
    <div className="pagination">
      <span className="pagination-info">
        Showing {(current - 1) * pageSize + 1}–{Math.min(current * pageSize, count)} of {count}
      </span>
      <div className="pagination-controls">
        <button className="page-btn" disabled={current === 1} onClick={() => onPage(1)}>«</button>
        <button className="page-btn" disabled={current === 1} onClick={() => onPage(p => Math.max(1, p - 1))}>‹</button>
        {pageNums().map((p, i) =>
          p === '…'
            ? <span key={`e${i}`} style={{ padding: '0 4px', color: '#94a3b8' }}>…</span>
            : <button key={p} className={`page-btn ${current === p ? 'active' : ''}`} onClick={() => onPage(p)}>{p}</button>
        )}
        <button className="page-btn" disabled={current === total} onClick={() => onPage(p => Math.min(total, p + 1))}>›</button>
        <button className="page-btn" disabled={current === total} onClick={() => onPage(total)}>»</button>
      </div>
    </div>
  );
}

// Indeterminate checkbox helper
function Checkbox({ checked, indeterminate, onChange, onClick }) {
  return (
    <input
      type="checkbox"
      checked={checked}
      ref={el => { if (el) el.indeterminate = indeterminate || false; }}
      onChange={onChange}
      onClick={onClick}
      style={{ cursor: 'pointer', width: 15, height: 15, accentColor: '#1d4ed8' }}
    />
  );
}

export default function STTMTable({ mappings, onEdit, onDelete, onDuplicate, onTableAction, onBulkDelete }) {
  const [selectedTable, setSelectedTable] = useState(null);
  const [summaryPage,   setSummaryPage]   = useState(1);
  const [detailPage,    setDetailPage]    = useState(1);
  const [pageSize,      setPageSize]      = useState(25);
  const [selectedIds,   setSelectedIds]   = useState(new Set());

  // Keep selectedIds in sync — drop IDs that no longer exist in mappings
  useEffect(() => {
    const valid = new Set(mappings.map(m => m.id));
    setSelectedIds(prev => {
      const next = new Set([...prev].filter(id => valid.has(id)));
      return next.size === prev.size ? prev : next;
    });
  }, [mappings]);

  // If the selected table disappears from filtered data, return to summary
  useEffect(() => {
    if (selectedTable && !mappings.some(m => m.target_table_name === selectedTable)) {
      setSelectedTable(null);
    }
  }, [mappings, selectedTable]);

  // ── Group mappings by target table ────────────────────────────
  const groups = useMemo(() => {
    const map = {};
    mappings.forEach(m => {
      const tbl = m.target_table_name || '(no table)';
      if (!map[tbl]) {
        map[tbl] = {
          target_table_name: tbl,
          count: 0,
          source_tables: new Set(),
          mapping_types: new Set(),
          statuses: { Active: 0, Draft: 0, Deprecated: 0 },
        };
      }
      map[tbl].count++;
      if (m.source_table_name) map[tbl].source_tables.add(m.source_table_name);
      if (m.mapping_type)      map[tbl].mapping_types.add(m.mapping_type);
      const s = m.status || 'Active';
      map[tbl].statuses[s] = (map[tbl].statuses[s] || 0) + 1;
    });
    return Object.values(map).sort((a, b) =>
      a.target_table_name.toLowerCase().localeCompare(b.target_table_name.toLowerCase())
    );
  }, [mappings]);

  // ── Detail rows for selected table ───────────────────────────
  const detailData = useMemo(() => {
    if (!selectedTable) return [];
    return mappings.filter(m => m.target_table_name === selectedTable);
  }, [mappings, selectedTable]);

  // ── Pagination slices ─────────────────────────────────────────
  const totalSummaryPages = Math.max(1, Math.ceil(groups.length / pageSize));
  const safeSummaryPage   = Math.min(summaryPage, totalSummaryPages);
  const summaryPageData   = groups.slice((safeSummaryPage - 1) * pageSize, safeSummaryPage * pageSize);

  const totalDetailPages  = Math.max(1, Math.ceil(detailData.length / pageSize));
  const safeDetailPage    = Math.min(detailPage, totalDetailPages);
  const detailPageData    = detailData.slice((safeDetailPage - 1) * pageSize, safeDetailPage * pageSize);

  const openTable = (name) => { setSelectedTable(name); setDetailPage(1); };

  // ── Checkbox helpers ──────────────────────────────────────────
  const getGroupIds = useCallback((tableName) =>
    mappings.filter(m => m.target_table_name === tableName).map(m => m.id),
  [mappings]);

  const toggle = (id) => setSelectedIds(prev => {
    const next = new Set(prev);
    next.has(id) ? next.delete(id) : next.add(id);
    return next;
  });

  const toggleBatch = (ids, forceOn) => setSelectedIds(prev => {
    const next = new Set(prev);
    ids.forEach(id => forceOn ? next.add(id) : next.delete(id));
    return next;
  });

  // Summary page — select all / header checkbox
  const allSummaryIds = summaryPageData.flatMap(g => getGroupIds(g.target_table_name));
  const allSummaryChecked  = allSummaryIds.length > 0 && allSummaryIds.every(id => selectedIds.has(id));
  const someSummaryChecked = !allSummaryChecked && allSummaryIds.some(id => selectedIds.has(id));
  const toggleAllSummary   = () => toggleBatch(allSummaryIds, !allSummaryChecked);

  // Per-group checkbox state
  const groupChecked       = (tbl) => { const ids = getGroupIds(tbl); return ids.length > 0 && ids.every(id => selectedIds.has(id)); };
  const groupIndeterminate = (tbl) => { const ids = getGroupIds(tbl); const n = ids.filter(id => selectedIds.has(id)).length; return n > 0 && n < ids.length; };
  const toggleGroup        = (tbl) => { const ids = getGroupIds(tbl); toggleBatch(ids, !groupChecked(tbl)); };

  // Detail page — select all / header checkbox
  const allDetailIds = detailPageData.map(m => m.id);
  const allDetailChecked  = allDetailIds.length > 0 && allDetailIds.every(id => selectedIds.has(id));
  const someDetailChecked = !allDetailChecked && allDetailIds.some(id => selectedIds.has(id));
  const toggleAllDetail   = () => toggleBatch(allDetailIds, !allDetailChecked);

  // Trigger bulk delete — clears selection on success
  const handleBulkDelete = async () => {
    const ids = [...selectedIds];
    const ok  = await onBulkDelete(ids);
    if (ok) setSelectedIds(new Set());
  };

  // ── Delete-selected bar ───────────────────────────────────────
  const DeleteBar = () => selectedIds.size === 0 ? null : (
    <button className="btn btn-danger btn-sm" onClick={handleBulkDelete}>
      🗑️ Delete Selected ({selectedIds.size})
    </button>
  );

  // ────────────────────────────────────────────────────────────
  // SUMMARY VIEW
  // ────────────────────────────────────────────────────────────
  if (!selectedTable) {
    return (
      <div className="table-card">
        <div className="table-header-row">
          <span className="table-title">
            Target Tables
            <span className="row-count">
              ({groups.length} {groups.length === 1 ? 'table' : 'tables'}, {mappings.length} mappings)
            </span>
          </span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <DeleteBar />
            <span style={{ fontSize: '.8rem', color: '#64748b' }}>Rows per page:</span>
            <select
              className="page-size-select"
              value={pageSize}
              onChange={e => { setPageSize(Number(e.target.value)); setSummaryPage(1); }}
            >
              {PAGE_SIZES.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
        </div>

        <div className="table-scroll">
          <table className="sttm-table">
            <thead>
              <tr>
                <th style={{ width: 36, textAlign: 'center' }}>
                  <Checkbox
                    checked={allSummaryChecked}
                    indeterminate={someSummaryChecked}
                    onChange={toggleAllSummary}
                  />
                </th>
                <th style={{ width: 40 }}>#</th>
                <th style={{ minWidth: 240 }}>Target Table Name</th>
                <th style={{ width: 120, textAlign: 'center' }}># Mappings</th>
                <th style={{ width: 130, textAlign: 'center' }}>Source Tables</th>
                <th style={{ minWidth: 220 }}>Mapping Types</th>
                <th style={{ minWidth: 180 }}>Status Breakdown</th>
                <th style={{ width: 220, textAlign: 'center' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {summaryPageData.length === 0 ? (
                <tr>
                  <td colSpan={8}>
                    <div className="empty-state">
                      <div className="empty-icon">📋</div>
                      <h3>No mappings found</h3>
                      <p>Add your first mapping or adjust the filters.</p>
                    </div>
                  </td>
                </tr>
              ) : (
                summaryPageData.map((g, idx) => (
                  <tr
                    key={g.target_table_name}
                    className={`row-clickable${selectedIds.size > 0 && groupChecked(g.target_table_name) ? ' row-selected' : ''}`}
                    onClick={() => openTable(g.target_table_name)}
                  >
                    <td style={{ textAlign: 'center' }} onClick={e => e.stopPropagation()}>
                      <Checkbox
                        checked={groupChecked(g.target_table_name)}
                        indeterminate={groupIndeterminate(g.target_table_name)}
                        onChange={() => toggleGroup(g.target_table_name)}
                      />
                    </td>
                    <td className="number">{(safeSummaryPage - 1) * pageSize + idx + 1}</td>
                    <td>
                      <span className="tbl-name-link">
                        <span className="tbl-icon">⬜</span>
                        <span className="tbl-text">{g.target_table_name}</span>
                        <span className="tbl-arrow">›</span>
                      </span>
                    </td>
                    <td style={{ textAlign: 'center' }}>
                      <span className="count-pill">{g.count}</span>
                    </td>
                    <td style={{ textAlign: 'center' }}>
                      <span className="count-pill secondary">{g.source_tables.size}</span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                        {[...g.mapping_types].map(t => (
                          <span key={t} className={`badge ${MAPPING_TYPE_CLASS[t] || 'badge-hardcoded'}`}>{t}</span>
                        ))}
                        {g.mapping_types.size === 0 && <span style={{ color: '#94a3b8', fontSize: '.78rem' }}>—</span>}
                      </div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                        {g.statuses.Active     > 0 && <span className="badge badge-active">{g.statuses.Active} Active</span>}
                        {g.statuses.Draft      > 0 && <span className="badge badge-draft">{g.statuses.Draft} Draft</span>}
                        {g.statuses.Deprecated > 0 && <span className="badge badge-deprecated">{g.statuses.Deprecated} Dep.</span>}
                      </div>
                    </td>
                    <td style={{ textAlign: 'center' }} onClick={e => e.stopPropagation()}>
                      <div className="tbl-action-group">
                        <button className="btn btn-primary btn-sm" onClick={() => openTable(g.target_table_name)}>View →</button>
                        <button className="btn btn-sm btn-create-tbl" onClick={() => onTableAction(g.target_table_name, 'create_tables')}>🏗 Create Table</button>
                        <button className="btn btn-sm btn-load-data"  onClick={() => onTableAction(g.target_table_name, 'data_load')}>📥 Load Data</button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <Pagination
          current={safeSummaryPage}
          total={totalSummaryPages}
          count={groups.length}
          pageSize={pageSize}
          onPage={setSummaryPage}
        />
      </div>
    );
  }

  // ────────────────────────────────────────────────────────────
  // DETAIL VIEW
  // ────────────────────────────────────────────────────────────
  return (
    <div className="table-card">
      <div className="detail-header">
        <div className="detail-breadcrumb">
          <button className="btn btn-outline btn-sm" onClick={() => setSelectedTable(null)}>
            ← All Tables
          </button>
          <span className="breadcrumb-sep">›</span>
          <span className="breadcrumb-table">⬜ {selectedTable}</span>
          <span className="row-count">
            ({detailData.length} {detailData.length === 1 ? 'mapping' : 'mappings'})
          </span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <DeleteBar />
          <span style={{ fontSize: '.8rem', color: '#64748b' }}>Rows per page:</span>
          <select
            className="page-size-select"
            value={pageSize}
            onChange={e => { setPageSize(Number(e.target.value)); setDetailPage(1); }}
          >
            {PAGE_SIZES.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
      </div>

      <div className="table-scroll">
        <table className="sttm-table">
          <thead>
            <tr>
              <th style={{ width: 36, textAlign: 'center' }}>
                <Checkbox
                  checked={allDetailChecked}
                  indeterminate={someDetailChecked}
                  onChange={toggleAllDetail}
                />
              </th>
              <th style={{ width: 40 }}>#</th>
              {DETAIL_COLS.map(col => (
                <th key={col.key}>{col.label}</th>
              ))}
              <th style={{ width: 126, textAlign: 'center' }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {detailPageData.length === 0 ? (
              <tr>
                <td colSpan={DETAIL_COLS.length + 3}>
                  <div className="empty-state">
                    <div className="empty-icon">📋</div>
                    <h3>No mappings match the current filter</h3>
                    <p>Clear the search or add a new mapping.</p>
                  </div>
                </td>
              </tr>
            ) : (
              detailPageData.map((m, idx) => (
                <tr key={m.id} className={selectedIds.has(m.id) ? 'row-selected' : ''}>
                  <td style={{ textAlign: 'center' }}>
                    <Checkbox
                      checked={selectedIds.has(m.id)}
                      onChange={() => toggle(m.id)}
                    />
                  </td>
                  <td className="number">{(safeDetailPage - 1) * pageSize + idx + 1}</td>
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
                    <span className="logic-text" title={m.mapping_logic || ''}>{m.mapping_logic || '—'}</span>
                  </td>
                  <td className="logic">
                    <span className="logic-text" title={m.transformation || ''}>{m.transformation || '—'}</span>
                  </td>
                  <td className="logic">
                    <span className="logic-text" title={m.notes || ''}>{m.notes || '—'}</span>
                  </td>
                  <td>
                    <span className={`badge ${STATUS_CLASS[m.status] || 'badge-draft'}`}>
                      {m.status || 'Active'}
                    </span>
                  </td>
                  <td className="actions">
                    <button
                      className="btn btn-sm btn-icon"
                      onClick={() => onDuplicate(m)}
                      title="Duplicate"
                      style={{ background: '#eff6ff', color: '#1d4ed8', border: '1px solid #bfdbfe', marginRight: 4 }}
                    >⧉</button>
                    <button
                      className="btn btn-outline btn-sm btn-icon"
                      onClick={() => onEdit(m)}
                      title="Edit"
                      style={{ marginRight: 4 }}
                    >✏️</button>
                    <button
                      className="btn btn-sm btn-icon"
                      onClick={() => onDelete(m.id)}
                      title="Delete"
                      style={{ background: '#fee2e2', color: '#991b1b', border: '1px solid #fca5a5' }}
                    >🗑️</button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <Pagination
        current={safeDetailPage}
        total={totalDetailPages}
        count={detailData.length}
        pageSize={pageSize}
        onPage={setDetailPage}
      />
    </div>
  );
}
