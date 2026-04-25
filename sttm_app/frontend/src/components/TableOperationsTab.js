import React, { useState, useEffect, useRef, useCallback } from 'react';

const API = '/api';

export default function TableOperationsTab({ onNotify }) {
  // ── Shared table list ───────────────────────────────────────────
  const [tables,        setTables]        = useState([]);
  const [tablesLoading, setTablesLoading] = useState(true);

  // ── Create Tables section ───────────────────────────────────────
  const [selectedTables, setSelectedTables] = useState(new Set());
  const [createLoading,  setCreateLoading]  = useState(false);
  const [previewSql,     setPreviewSql]     = useState([]);
  const [showPreview,    setShowPreview]    = useState(false);
  const [createResults,  setCreateResults]  = useState([]);

  // ── Load Stage Data section ─────────────────────────────────────
  const [loadTable,   setLoadTable]   = useState('');
  const [sourceType,  setSourceType]  = useState('local');
  const [stagePath,   setStagePath]   = useState('');
  const [loadFile,    setLoadFile]    = useState(null);
  const [fileFormat,  setFileFormat]  = useState('CSV');
  const [delimiter,   setDelimiter]   = useState(',');
  const [skipHeader,  setSkipHeader]  = useState(true);
  const [onError,     setOnError]     = useState('ABORT_STATEMENT');
  const [purge,       setPurge]       = useState(false);
  const [loadLoading, setLoadLoading] = useState(false);
  const [loadResult,  setLoadResult]  = useState(null);

  const fileInputRef = useRef(null);
  const selectAllRef = useRef(null);

  const fetchTables = useCallback(async () => {
    setTablesLoading(true);
    try {
      const res = await fetch(`${API}/tables`);
      setTables(await res.json());
    } catch {
      onNotify('Failed to load tables', 'error');
    } finally {
      setTablesLoading(false);
    }
  }, [onNotify]);

  useEffect(() => { fetchTables(); }, [fetchTables]);

  // Keep indeterminate state on the select-all checkbox
  useEffect(() => {
    const el = selectAllRef.current;
    if (!el) return;
    el.indeterminate = selectedTables.size > 0 && selectedTables.size < tables.length;
  }, [selectedTables, tables]);

  // ── Create helpers ──────────────────────────────────────────────
  const allSelected  = tables.length > 0 && selectedTables.size === tables.length;

  const toggleAll = () => {
    setSelectedTables(allSelected ? new Set() : new Set(tables.map(t => t.table_name)));
  };

  const toggleTable = (name) => {
    const next = new Set(selectedTables);
    next.has(name) ? next.delete(name) : next.add(name);
    setSelectedTables(next);
  };

  const handlePreview = async () => {
    if (!selectedTables.size) return;
    setCreateLoading(true);
    try {
      const res  = await fetch(`${API}/execute/preview`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ action: 'create_tables', tables: [...selectedTables] }),
      });
      setPreviewSql(await res.json());
      setShowPreview(true);
      setCreateResults([]);
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setCreateLoading(false);
    }
  };

  const handleCreate = async () => {
    if (!selectedTables.size) return;
    setCreateLoading(true);
    setCreateResults([]);
    setShowPreview(false);
    try {
      const res  = await fetch(`${API}/execute/run`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ action: 'create_tables', tables: [...selectedTables] }),
      });
      const data = await res.json();
      setCreateResults(data);
      const failed = data.filter(r => r.status === 'failed').length;
      onNotify(
        failed === 0
          ? `${data.length} table${data.length !== 1 ? 's' : ''} created`
          : `${data.length - failed} created, ${failed} failed`,
        failed === 0 ? 'success' : 'error',
      );
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setCreateLoading(false);
    }
  };

  // ── Load helpers ────────────────────────────────────────────────
  const handleLoad = async () => {
    if (!loadTable)                             { onNotify('Select a target table', 'error');       return; }
    if (sourceType === 'local' && !loadFile)    { onNotify('Select a file to upload', 'error');     return; }
    if (sourceType === 'stage' && !stagePath.trim()) { onNotify('Enter a stage or URL path', 'error'); return; }

    setLoadLoading(true);
    setLoadResult(null);

    const fd = new FormData();
    fd.append('table_name',  loadTable);
    fd.append('source_type', sourceType);
    fd.append('file_format', fileFormat);
    fd.append('delimiter',   delimiter);
    fd.append('skip_header', skipHeader ? '1' : '0');
    fd.append('on_error',    onError);
    fd.append('purge',       purge ? 'true' : 'false');
    if (sourceType === 'local' && loadFile)   fd.append('file', loadFile);
    if (sourceType === 'stage')               fd.append('stage_path', stagePath.trim());

    try {
      const res  = await fetch(`${API}/execute/stage-load`, { method: 'POST', body: fd });
      const data = await res.json();
      setLoadResult(data);
      onNotify(
        data.status === 'success'
          ? `Loaded ${data.rows_affected} rows into ${loadTable}`
          : `Load failed: ${data.error}`,
        data.status === 'success' ? 'success' : 'error',
      );
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setLoadLoading(false);
    }
  };

  // ── Drag & drop ─────────────────────────────────────────────────
  const handleDrop = (e) => {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (f) setLoadFile(f);
  };

  return (
    <div className="ops-tab">
      <div className="ops-panels">

        {/* ══════════════ Create Tables ══════════════ */}
        <div className="ops-panel">
          <div className="ops-panel-header">
            <span className="ops-panel-icon">🏗</span>
            <div>
              <div className="ops-panel-title">Create Tables</div>
              <div className="ops-panel-sub">Generate DDL and create tables in Snowflake</div>
            </div>
          </div>

          {tablesLoading ? (
            <div className="loading-wrap"><div className="spinner" /> Loading…</div>
          ) : tables.length === 0 ? (
            <div className="ops-empty">No target tables found. Import an STTM first.</div>
          ) : (
            <>
              {/* Checklist */}
              <div className="ops-table-list">
                <div className="ops-list-header">
                  <label className="ops-check-label">
                    <input
                      type="checkbox"
                      ref={selectAllRef}
                      checked={allSelected}
                      onChange={toggleAll}
                    />
                    <span>Table Name</span>
                  </label>
                  <span className="ops-col-count">Active / Total</span>
                </div>
                <div className="ops-list-scroll">
                  {tables.map(t => (
                    <div
                      key={t.table_name}
                      className={`ops-list-row ${selectedTables.has(t.table_name) ? 'selected' : ''}`}
                      onClick={() => toggleTable(t.table_name)}
                    >
                      <label className="ops-check-label" onClick={e => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          checked={selectedTables.has(t.table_name)}
                          onChange={() => toggleTable(t.table_name)}
                        />
                        <span className="ops-tbl-name">{t.table_name}</span>
                      </label>
                      <span className="ops-count-pair">
                        <span className="badge badge-active">{t.active_mappings}</span>
                        <span className="ops-total-count">/ {t.total_mappings}</span>
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Action buttons */}
              <div className="ops-actions">
                <button
                  className="btn btn-outline"
                  disabled={!selectedTables.size || createLoading}
                  onClick={handlePreview}
                >
                  👁 Preview DDL
                </button>
                <button
                  className="btn btn-create-tbl"
                  disabled={!selectedTables.size || createLoading}
                  onClick={handleCreate}
                >
                  {createLoading
                    ? '⏳ Creating…'
                    : `🏗 Create${selectedTables.size ? ` (${selectedTables.size})` : ''}`}
                </button>
              </div>

              {/* DDL Preview */}
              {showPreview && previewSql.length > 0 && (
                <div className="ops-preview-box">
                  <div className="ops-preview-hdr">
                    <span>DDL Preview</span>
                    <button className="btn btn-icon btn-outline" onClick={() => setShowPreview(false)}>✕</button>
                  </div>
                  {previewSql.map(r => (
                    <details key={r.table} className="ops-preview-item" open>
                      <summary className="ops-preview-summary">{r.table}</summary>
                      <pre className="exec-sql-code">{r.sql}</pre>
                    </details>
                  ))}
                </div>
              )}

              {/* Create results */}
              {createResults.length > 0 && (
                <div className="ops-results">
                  {createResults.map(r => (
                    <div key={r.table} className={`exec-result-card ${r.status}`}>
                      <div className="exec-result-row">
                        <span className={`exec-status-dot ${r.status}`}>
                          {r.status === 'success' ? '✓' : '✗'}
                        </span>
                        <span className="exec-result-tbl">{r.table}</span>
                        <span className={`badge ${r.status === 'success' ? 'badge-active' : 'badge-deprecated'}`}>
                          {r.status}
                        </span>
                      </div>
                      {r.error && <div className="exec-error-msg">{r.error}</div>}
                      <details className="exec-sql-details">
                        <summary>View SQL</summary>
                        <pre className="exec-sql-code">{r.sql}</pre>
                      </details>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>

        {/* ══════════════ Load Stage Data ══════════════ */}
        <div className="ops-panel">
          <div className="ops-panel-header">
            <span className="ops-panel-icon">📥</span>
            <div>
              <div className="ops-panel-title">Load Stage Data</div>
              <div className="ops-panel-sub">Upload a local file or load from Snowflake stage / cloud storage</div>
            </div>
          </div>

          {/* Target table */}
          <div className="ops-field">
            <label className="ops-label">Target Table <span style={{ color: '#dc2626' }}>*</span></label>
            <select className="ops-select" value={loadTable} onChange={e => setLoadTable(e.target.value)}>
              <option value="">— Select table —</option>
              {tables.map(t => (
                <option key={t.table_name} value={t.table_name}>{t.table_name}</option>
              ))}
            </select>
          </div>

          {/* Source type */}
          <div className="ops-field">
            <label className="ops-label">Data Source</label>
            <div className="ops-source-group">
              {[
                { val: 'local', icon: '📁', label: 'Local File' },
                { val: 'stage', icon: '☁️', label: 'Stage / URL' },
              ].map(({ val, icon, label }) => (
                <label
                  key={val}
                  className={`ops-source-btn ${sourceType === val ? 'active' : ''}`}
                >
                  <input
                    type="radio"
                    name="sourceType"
                    value={val}
                    checked={sourceType === val}
                    onChange={() => { setSourceType(val); setLoadResult(null); }}
                  />
                  {icon} {label}
                </label>
              ))}
            </div>
          </div>

          {/* Local file drop zone */}
          {sourceType === 'local' && (
            <div
              className={`ops-drop-zone ${loadFile ? 'has-file' : ''}`}
              onDragOver={e => e.preventDefault()}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                style={{ display: 'none' }}
                accept=".csv,.json,.parquet,.orc,.avro,.txt"
                onChange={e => setLoadFile(e.target.files[0] || null)}
              />
              {loadFile ? (
                <div className="ops-file-info">
                  <span className="ops-file-icon">📄</span>
                  <span className="ops-file-name">{loadFile.name}</span>
                  <button
                    className="btn btn-icon btn-outline"
                    style={{ marginLeft: 'auto' }}
                    onClick={e => { e.stopPropagation(); setLoadFile(null); }}
                  >
                    ✕
                  </button>
                </div>
              ) : (
                <div className="ops-drop-hint">
                  <span style={{ fontSize: '1.8rem' }}>📂</span>
                  <span>Drag & drop or click to browse</span>
                  <span className="ops-drop-sub">CSV · JSON · Parquet · ORC · AVRO</span>
                </div>
              )}
            </div>
          )}

          {/* Stage / URL path */}
          {sourceType === 'stage' && (
            <div className="ops-field">
              <label className="ops-label">Stage Path or URL</label>
              <input
                className="ops-input"
                placeholder="@MY_STAGE/path/  or  s3://bucket/prefix/"
                value={stagePath}
                onChange={e => setStagePath(e.target.value)}
              />
              <span className="ops-hint">Snowflake internal stage, named stage, or external URL</span>
            </div>
          )}

          {/* File format */}
          <div className="ops-field">
            <label className="ops-label">File Format</label>
            <div className="ops-fmt-group">
              {['CSV', 'JSON', 'PARQUET', 'ORC', 'AVRO'].map(fmt => (
                <button
                  key={fmt}
                  className={`ops-fmt-btn ${fileFormat === fmt ? 'active' : ''}`}
                  onClick={() => setFileFormat(fmt)}
                >
                  {fmt}
                </button>
              ))}
            </div>
          </div>

          {/* CSV options */}
          {fileFormat === 'CSV' && (
            <div className="ops-csv-opts">
              <div className="ops-field ops-field-sm">
                <label className="ops-label">Delimiter</label>
                <input
                  className="ops-input ops-input-xs"
                  value={delimiter}
                  maxLength={5}
                  onChange={e => setDelimiter(e.target.value)}
                />
              </div>
              <div className="ops-field ops-field-sm">
                <label className="ops-check-label" style={{ marginTop: 22 }}>
                  <input
                    type="checkbox"
                    checked={skipHeader}
                    onChange={e => setSkipHeader(e.target.checked)}
                  />
                  <span>Skip header row</span>
                </label>
              </div>
            </div>
          )}

          {/* Load behaviour */}
          <div className="ops-row">
            <div className="ops-field" style={{ flex: 1 }}>
              <label className="ops-label">On Error</label>
              <select className="ops-select" value={onError} onChange={e => setOnError(e.target.value)}>
                <option value="ABORT_STATEMENT">Abort Statement</option>
                <option value="CONTINUE">Continue</option>
                <option value="SKIP_FILE">Skip File</option>
              </select>
            </div>
            <div className="ops-field ops-field-sm" style={{ alignSelf: 'flex-end' }}>
              <label className="ops-check-label" style={{ marginBottom: 6 }}>
                <input type="checkbox" checked={purge} onChange={e => setPurge(e.target.checked)} />
                <span>Purge after load</span>
              </label>
            </div>
          </div>

          {/* Load button */}
          <div className="ops-actions" style={{ marginTop: 4 }}>
            <button
              className="btn btn-load-data"
              style={{ width: '100%', justifyContent: 'center' }}
              disabled={loadLoading || !loadTable}
              onClick={handleLoad}
            >
              {loadLoading ? '⏳ Loading data…' : '📥 Load Data into Snowflake'}
            </button>
          </div>

          {/* Load result */}
          {loadResult && (
            <div className={`exec-result-card ${loadResult.status}`} style={{ marginTop: 14 }}>
              <div className="exec-result-row">
                <span className={`exec-status-dot ${loadResult.status}`}>
                  {loadResult.status === 'success' ? '✓' : '✗'}
                </span>
                <span className="exec-result-tbl">{loadTable}</span>
                {loadResult.status === 'success' && (
                  <span className="exec-rows-badge">{loadResult.rows_affected} rows</span>
                )}
                <span className={`badge ${loadResult.status === 'success' ? 'badge-active' : 'badge-deprecated'}`}>
                  {loadResult.status}
                </span>
              </div>
              {loadResult.error && <div className="exec-error-msg">{loadResult.error}</div>}
              {loadResult.sql && (
                <details className="exec-sql-details">
                  <summary>View SQL</summary>
                  <pre className="exec-sql-code">{loadResult.sql}</pre>
                </details>
              )}
            </div>
          )}
        </div>

      </div>
    </div>
  );
}
