import React, { useState, useMemo, useEffect } from 'react';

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

function SortIcon({ sortState, col }) {
  if (!col.sortable) return null;
  if (sortState.key !== col.key) return <span className="sort-icon">⇅</span>;
  return <span className="sort-icon">{sortState.dir === 'asc' ? '↑' : '↓'}</span>;
}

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

export default function STTMTable({ mappings, onEdit, onDelete, onDuplicate }) {
  const [selectedTable, setSelectedTable] = useState(null);

  // Summary view state
  const [summarySort, setSummarySort] = useState({ key: 'target_table_name', dir: 'asc' });
  const [summaryPage, setSummaryPage]   = useState(1);

  // Detail view state
  const [detailSort, setDetailSort]   = useState({ key: 'target_attribute_name', dir: 'asc' });
  const [detailPage, setDetailPage]   = useState(1);
  const [pageSize,   setPageSize]     = useState(25);

  // If the selected table disappears from filtered data, return to summary
  useEffect(() => {
    if (selectedTable && !mappings.some(m => m.target_table_name === selectedTable)) {
      setSelectedTable(null);
    }
  }, [mappings, selectedTable]);

  // ── Group mappings by target table ────────────────────────────
  const grouped = useMemo(() => {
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
      if (m.mapping_type) map[tbl].mapping_types.add(m.mapping_type);
      const s = m.status || 'Active';
      map[tbl].statuses[s] = (map[tbl].statuses[s] || 0) + 1;
    });
    return Object.values(map);
  }, [mappings]);

  const sortedGroups = useMemo(() => {
    const data = [...grouped];
    data.sort((a, b) => {
      let av, bv;
      if (summarySort.key === 'count') {
        av = a.count; bv = b.count;
      } else if (summarySort.key === 'source_count') {
        av = a.source_tables.size; bv = b.source_tables.size;
      } else {
        av = a.target_table_name.toLowerCase();
        bv = b.target_table_name.toLowerCase();
      }
      if (av < bv) return summarySort.dir === 'asc' ? -1 :  1;
      if (av > bv) return summarySort.dir === 'asc' ?  1 : -1;
      return 0;
    });
    return data;
  }, [grouped, summarySort]);

  // ── Detail data (sorted) ──────────────────────────────────────
  const detailData = useMemo(() => {
    if (!selectedTable) return [];
    const rows = mappings.filter(m => m.target_table_name === selectedTable);
    return [...rows].sort((a, b) => {
      const av = (a[detailSort.key] || '').toString().toLowerCase();
      const bv = (b[detailSort.key] || '').toString().toLowerCase();
      if (av < bv) return detailSort.dir === 'asc' ? -1 :  1;
      if (av > bv) return detailSort.dir === 'asc' ?  1 : -1;
      return 0;
    });
  }, [mappings, selectedTable, detailSort]);

  // ── Pagination slices ─────────────────────────────────────────
  const totalSummaryPages = Math.max(1, Math.ceil(sortedGroups.length / pageSize));
  const safeSummaryPage   = Math.min(summaryPage, totalSummaryPages);
  const summaryPageData   = sortedGroups.slice((safeSummaryPage - 1) * pageSize, safeSummaryPage * pageSize);

  const totalDetailPages  = Math.max(1, Math.ceil(detailData.length / pageSize));
  const safeDetailPage    = Math.min(detailPage, totalDetailPages);
  const detailPageData    = detailData.slice((safeDetailPage - 1) * pageSize, safeDetailPage * pageSize);

  const openTable = (name) => { setSelectedTable(name); setDetailPage(1); };

  // ────────────────────────────────────────────────────────────
  // SUMMARY VIEW — one row per target table
  // ────────────────────────────────────────────────────────────
  if (!selectedTable) {
    const handleSummarySort = (key) => {
      setSummarySort(prev => prev.key === key
        ? { key, dir: prev.dir === 'asc' ? 'desc' : 'asc' }
        : { key, dir: 'asc' });
      setSummaryPage(1);
    };

    const summaryCol = (key, label) => ({
      onClick: () => handleSummarySort(key),
      className: summarySort.key === key ? 'sorted' : '',
      style: { cursor: 'pointer' },
      children: <>{label} <SortIcon sortState={summarySort} col={{ key, sortable: true }} /></>,
    });

    return (
      <div className="table-card">
        <div className="table-header-row">
          <span className="table-title">
            Target Tables
            <span className="row-count">
              ({sortedGroups.length} {sortedGroups.length === 1 ? 'table' : 'tables'}, {mappings.length} mappings)
            </span>
          </span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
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
                <th style={{ width: 40 }}>#</th>
                <th {...summaryCol('target_table_name', 'Target Table Name')} style={{ cursor: 'pointer', minWidth: 240 }} />
                <th {...summaryCol('count', '# Mappings')} style={{ cursor: 'pointer', width: 120, textAlign: 'center' }} />
                <th {...summaryCol('source_count', 'Source Tables')} style={{ cursor: 'pointer', width: 130, textAlign: 'center' }} />
                <th style={{ minWidth: 220 }}>Mapping Types</th>
                <th style={{ minWidth: 180 }}>Status Breakdown</th>
                <th style={{ width: 110, textAlign: 'center' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {summaryPageData.length === 0 ? (
                <tr>
                  <td colSpan={7}>
                    <div className="empty-state">
                      <div className="empty-icon">📋</div>
                      <h3>No mappings found</h3>
                      <p>Add your first mapping or adjust the filters.</p>
                    </div>
                  </td>
                </tr>
              ) : (
                summaryPageData.map((g, idx) => (
                  <tr key={g.target_table_name} className="row-clickable" onClick={() => openTable(g.target_table_name)}>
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
                      <button className="btn btn-primary btn-sm" onClick={() => openTable(g.target_table_name)}>
                        View →
                      </button>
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
          count={sortedGroups.length}
          pageSize={pageSize}
          onPage={setSummaryPage}
        />
      </div>
    );
  }

  // ────────────────────────────────────────────────────────────
  // DETAIL VIEW — mappings for the selected target table
  // ────────────────────────────────────────────────────────────
  const handleDetailSort = (key) => {
    setDetailSort(prev => prev.key === key
      ? { key, dir: prev.dir === 'asc' ? 'desc' : 'asc' }
      : { key, dir: 'asc' });
    setDetailPage(1);
  };

  return (
    <div className="table-card">
      {/* Breadcrumb header */}
      <div className="detail-header">
        <div className="detail-breadcrumb">
          <button className="btn btn-outline btn-sm" onClick={() => setSelectedTable(null)}>
            ← All Tables
          </button>
          <span className="breadcrumb-sep">›</span>
          <span className="breadcrumb-table">⬜ {selectedTable}</span>
          <span className="row-count">({detailData.length} {detailData.length === 1 ? 'mapping' : 'mappings'})</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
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
              <th style={{ width: 40 }}>#</th>
              {DETAIL_COLS.map(col => (
                <th
                  key={col.key}
                  className={detailSort.key === col.key ? 'sorted' : ''}
                  onClick={() => col.sortable && handleDetailSort(col.key)}
                  style={{ cursor: col.sortable ? 'pointer' : 'default' }}
                >
                  {col.label} <SortIcon sortState={detailSort} col={col} />
                </th>
              ))}
              <th style={{ width: 126, textAlign: 'center' }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {detailPageData.length === 0 ? (
              <tr>
                <td colSpan={DETAIL_COLS.length + 2}>
                  <div className="empty-state">
                    <div className="empty-icon">📋</div>
                    <h3>No mappings match the current filter</h3>
                    <p>Clear the search or add a new mapping.</p>
                  </div>
                </td>
              </tr>
            ) : (
              detailPageData.map((m, idx) => (
                <tr key={m.id}>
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
                    <span className="logic-text" title={m.mapping_logic || ''}>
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
                      onClick={() => onDuplicate(m)}
                      title="Duplicate this mapping"
                      style={{ background: '#eff6ff', color: '#1d4ed8', border: '1px solid #bfdbfe', marginRight: 4 }}
                    >
                      ⧉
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
