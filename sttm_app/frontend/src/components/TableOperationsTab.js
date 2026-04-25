import React, { useState, useEffect, useRef, useCallback } from 'react';

const API = '/api';

/** Fetch wrapper that always tries to parse JSON and surfaces proxy/HTML errors cleanly. */
async function fetchJson(url, opts) {
  let res;
  try {
    res = await fetch(url, opts);
  } catch (networkErr) {
    throw new Error(`Network error: ${networkErr.message}`);
  }
  const text = await res.text();
  try {
    const json = JSON.parse(text);
    if (!res.ok && !json.error) throw new Error(`HTTP ${res.status}`);
    return json;
  } catch {
    // Response was HTML / proxy error text
    const snippet = text.replace(/<[^>]+>/g, '').trim().slice(0, 120);
    throw new Error(snippet || `HTTP ${res.status}`);
  }
}

export default function TableOperationsTab({ onNotify, onMappingsChanged }) {
  // ── Shared table list ──────────────────────────────────────────
  const [tables,        setTables]        = useState([]);
  const [tablesLoading, setTablesLoading] = useState(true);

  // Snowflake existing tables (null = not yet fetched)
  const [sfTables,  setSfTables]  = useState(null);
  const [sfLoading, setSfLoading] = useState(false);

  // ── Create section ─────────────────────────────────────────────
  const [createMode,   setCreateMode]   = useState('generate');
  const [selectedTbls, setSelectedTbls] = useState(new Set());
  const [ddlSql,       setDdlSql]       = useState('');
  const [ddlFile,      setDdlFile]      = useState(null);
  const [genLoading,   setGenLoading]   = useState(false);
  const [execLoading,  setExecLoading]  = useState(false);
  const [execResults,  setExecResults]  = useState(null);

  // ── Load Stage section ─────────────────────────────────────────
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

  // ── Import STTM section ────────────────────────────────────────
  const [importFile,    setImportFile]    = useState(null);
  const [importLoading, setImportLoading] = useState(false);
  const [importResult,  setImportResult]  = useState(null);

  const ddlFileRef    = useRef(null);
  const loadFileRef   = useRef(null);
  const importFileRef = useRef(null);
  const selectAllRef  = useRef(null);

  // ── Data fetching ──────────────────────────────────────────────
  const fetchTables = useCallback(async () => {
    setTablesLoading(true);
    try {
      const data = await fetchJson(`${API}/tables`);
      setTables(Array.isArray(data) ? data : []);
    } catch (err) {
      onNotify(`Failed to load tables: ${err.message}`, 'error');
    } finally {
      setTablesLoading(false);
    }
  }, [onNotify]);

  const fetchSnowflakeTables = useCallback(async () => {
    setSfLoading(true);
    try {
      const data = await fetchJson(`${API}/snowflake/tables`);
      const list = data.tables || [];
      setSfTables(list);
      if (data.error) {
        onNotify(`Snowflake check failed: ${data.error}`, 'error');
      } else {
        onNotify(`${list.length} existing table${list.length !== 1 ? 's' : ''} found in Snowflake`, 'info');
      }
    } catch (err) {
      onNotify(`Snowflake check failed: ${err.message}`, 'error');
      setSfTables([]);
    } finally {
      setSfLoading(false);
    }
  }, [onNotify]);

  useEffect(() => { fetchTables(); }, [fetchTables]);

  // ── Derived: tables not yet in Snowflake ──────────────────────
  const sfSet = sfTables ? new Set(sfTables.map(n => n.toUpperCase())) : null;
  const visibleTables = sfSet
    ? tables.filter(t => !sfSet.has(t.table_name.toUpperCase()))
    : tables;

  // Keep indeterminate on select-all checkbox
  useEffect(() => {
    const el = selectAllRef.current;
    if (!el) return;
    el.indeterminate = selectedTbls.size > 0 && selectedTbls.size < visibleTables.length;
  }, [selectedTbls, visibleTables]);

  const allSelected = visibleTables.length > 0 && selectedTbls.size === visibleTables.length;
  const toggleAll   = () => setSelectedTbls(
    allSelected ? new Set() : new Set(visibleTables.map(t => t.table_name))
  );
  const toggleTable = (name) => {
    const next = new Set(selectedTbls);
    next.has(name) ? next.delete(name) : next.add(name);
    setSelectedTbls(next);
  };

  // ── Generate DDL ───────────────────────────────────────────────
  const handleGenerate = async () => {
    if (!selectedTbls.size) { onNotify('Select at least one table', 'error'); return; }
    setGenLoading(true);
    try {
      const data = await fetchJson(`${API}/execute/preview`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'create_tables', tables: [...selectedTbls] }),
      });
      setDdlSql(data.map(r => r.sql).join('\n\n'));
      setExecResults(null);
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setGenLoading(false);
    }
  };

  // ── Upload DDL file ────────────────────────────────────────────
  const handleDdlFileChange = (file) => {
    if (!file) return;
    setDdlFile(file);
    const reader = new FileReader();
    reader.onload = (e) => { setDdlSql(e.target.result || ''); setExecResults(null); };
    reader.readAsText(file);
  };

  // ── Execute DDL ────────────────────────────────────────────────
  const handleExecuteDdl = async () => {
    if (!ddlSql.trim()) { onNotify('DDL editor is empty', 'error'); return; }
    setExecLoading(true);
    setExecResults(null);
    try {
      const data = await fetchJson(`${API}/execute/run-sql`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sql: ddlSql }),
      });
      setExecResults(data);
      const msg =
        data.status === 'success' ? `${data.total} statement${data.total !== 1 ? 's' : ''} executed`
        : data.status === 'partial' ? `${data.total - data.failed} succeeded, ${data.failed} failed`
        : data.error || 'Execution failed';
      onNotify(msg, data.status === 'success' ? 'success' : 'error');
      if (sfTables !== null) fetchSnowflakeTables();
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setExecLoading(false);
    }
  };

  // ── Stage load ─────────────────────────────────────────────────
  const handleLoad = async () => {
    if (!loadTable)                                  { onNotify('Select a target table', 'error');     return; }
    if (sourceType === 'local' && !loadFile)         { onNotify('Select a file to upload', 'error');   return; }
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
    if (sourceType === 'local' && loadFile) fd.append('file', loadFile);
    if (sourceType === 'stage')             fd.append('stage_path', stagePath.trim());

    try {
      const data = await fetchJson(`${API}/execute/stage-load`, { method: 'POST', body: fd });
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

  // ── Import STTM ────────────────────────────────────────────────
  const handleImport = async () => {
    if (!importFile) { onNotify('Select an STTM file to import', 'error'); return; }
    setImportLoading(true);
    setImportResult(null);
    const fd = new FormData();
    fd.append('file', importFile);
    try {
      const data = await fetchJson(`${API}/mappings/import`, { method: 'POST', body: fd });
      if (data.error) throw new Error(data.error);
      setImportResult({ success: true, message: data.message });
      onNotify(data.message, 'success');
      setImportFile(null);
      fetchTables();           // refresh table list to reflect new mappings
      if (onMappingsChanged) onMappingsChanged();
    } catch (err) {
      setImportResult({ success: false, message: err.message });
      onNotify(err.message, 'error');
    } finally {
      setImportLoading(false);
    }
  };

  // ── Render ─────────────────────────────────────────────────────
  return (
    <div className="ops-tab">
      <div className="ops-panels">

        {/* ═══════════════════ CREATE TABLES ═══════════════════ */}
        <div className="ops-panel">
          <div className="ops-panel-header">
            <span className="ops-panel-icon">🏗</span>
            <div>
              <div className="ops-panel-title">Create Tables</div>
              <div className="ops-panel-sub">Upload a DDL script or auto-generate from STTM mappings</div>
            </div>
          </div>

          {/* Mode toggle */}
          <div className="ops-source-group">
            {[
              { val: 'generate', icon: '⚡', label: 'Generate from STTM' },
              { val: 'upload',   icon: '📄', label: 'Upload DDL File' },
            ].map(({ val, icon, label }) => (
              <label key={val} className={`ops-source-btn ${createMode === val ? 'active' : ''}`}>
                <input
                  type="radio" name="createMode" value={val}
                  checked={createMode === val}
                  onChange={() => { setCreateMode(val); setDdlSql(''); setDdlFile(null); setExecResults(null); }}
                />
                {icon} {label}
              </label>
            ))}
          </div>

          {/* ─── Generate from STTM ─── */}
          {createMode === 'generate' && (
            <div className="ops-generate-section">
              <div className="ops-sf-toolbar">
                <span className="ops-sf-status">
                  {sfSet === null
                    ? 'Showing all STTM tables'
                    : `${visibleTables.length} new · ${sfTables.length} already in Snowflake`}
                </span>
                <button className="btn btn-outline btn-sm" disabled={sfLoading} onClick={fetchSnowflakeTables}>
                  {sfLoading ? '⏳' : '🔄'} {sfSet === null ? 'Check Snowflake' : 'Refresh'}
                </button>
              </div>

              {tablesLoading ? (
                <div className="loading-wrap"><div className="spinner" /> Loading…</div>
              ) : visibleTables.length === 0 ? (
                <div className="ops-empty">
                  {sfSet !== null
                    ? 'All STTM tables already exist in Snowflake.'
                    : 'No target tables found. Import an STTM first.'}
                </div>
              ) : (
                <div className="ops-table-list">
                  <div className="ops-list-header">
                    <label className="ops-check-label">
                      <input type="checkbox" ref={selectAllRef} checked={allSelected} onChange={toggleAll} />
                      <span>Table Name</span>
                    </label>
                    <span className="ops-col-count">Active / Total</span>
                  </div>
                  <div className="ops-list-scroll">
                    {visibleTables.map(t => (
                      <div
                        key={t.table_name}
                        className={`ops-list-row ${selectedTbls.has(t.table_name) ? 'selected' : ''}`}
                        onClick={() => toggleTable(t.table_name)}
                      >
                        <label className="ops-check-label" onClick={e => e.stopPropagation()}>
                          <input
                            type="checkbox"
                            checked={selectedTbls.has(t.table_name)}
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
              )}

              <button
                className="btn btn-outline"
                disabled={!selectedTbls.size || genLoading}
                onClick={handleGenerate}
              >
                {genLoading ? '⏳ Generating…' : `⚡ Generate DDL${selectedTbls.size ? ` (${selectedTbls.size})` : ''}`}
              </button>
            </div>
          )}

          {/* ─── Upload DDL file ─── */}
          {createMode === 'upload' && (
            <div
              className={`ops-drop-zone ${ddlFile ? 'has-file' : ''}`}
              onDragOver={e => e.preventDefault()}
              onDrop={e => { e.preventDefault(); handleDdlFileChange(e.dataTransfer.files[0]); }}
              onClick={() => ddlFileRef.current?.click()}
            >
              <input
                ref={ddlFileRef} type="file" style={{ display: 'none' }} accept=".sql,.txt"
                onChange={e => handleDdlFileChange(e.target.files[0])}
              />
              {ddlFile ? (
                <div className="ops-file-info">
                  <span className="ops-file-icon">📄</span>
                  <span className="ops-file-name">{ddlFile.name}</span>
                  <button
                    className="btn btn-icon btn-outline" style={{ marginLeft: 'auto' }}
                    onClick={e => { e.stopPropagation(); setDdlFile(null); setDdlSql(''); }}
                  >✕</button>
                </div>
              ) : (
                <div className="ops-drop-hint">
                  <span style={{ fontSize: '1.8rem' }}>📄</span>
                  <span>Drag & drop or click to upload DDL</span>
                  <span className="ops-drop-sub">.sql · .txt</span>
                </div>
              )}
            </div>
          )}

          {/* ─── DDL Editor ─── */}
          {(ddlSql || createMode === 'upload') && (
            <div className="ops-ddl-wrap">
              <div className="ops-ddl-header">
                <span className="ops-ddl-title">DDL Editor</span>
                <span className="ops-ddl-hint">Review and edit before executing</span>
                {ddlSql && (
                  <button className="btn btn-outline btn-sm" onClick={() => { setDdlSql(''); setExecResults(null); }}>
                    ✕ Clear
                  </button>
                )}
              </div>
              <textarea
                className="ops-ddl-editor"
                value={ddlSql}
                placeholder={'-- DDL will appear here after generating or uploading\n-- You can also type or paste SQL directly'}
                onChange={e => { setDdlSql(e.target.value); setExecResults(null); }}
                spellCheck={false}
              />
            </div>
          )}

          {/* ─── Execute DDL button ─── */}
          {(ddlSql || createMode === 'upload') && (
            <button className="btn btn-create-tbl" disabled={!ddlSql.trim() || execLoading} onClick={handleExecuteDdl}>
              {execLoading ? '⏳ Executing DDL…' : '🏗 Execute DDL in Snowflake'}
            </button>
          )}

          {/* ─── Execution results ─── */}
          {execResults && (
            <div className="ops-results">
              <div className="ops-results-summary">
                <span className={`badge ${execResults.status === 'success' ? 'badge-active' : execResults.status === 'partial' ? 'badge-draft' : 'badge-deprecated'}`}>
                  {execResults.status}
                </span>
                <span className="ops-results-info">
                  {execResults.total} statement{execResults.total !== 1 ? 's' : ''}
                  {execResults.failed > 0 && ` · ${execResults.failed} failed`}
                </span>
              </div>
              {(execResults.results || []).map((r, i) => (
                <div key={i} className={`exec-result-card ${r.status}`}>
                  <div className="exec-result-row">
                    <span className={`exec-status-dot ${r.status}`}>{r.status === 'success' ? '✓' : '✗'}</span>
                    <code className="ops-stmt-preview">
                      {r.sql?.trim().split('\n')[0]?.substring(0, 70)}{(r.sql?.length > 70 ? '…' : '')}
                    </code>
                    <span className={`badge ${r.status === 'success' ? 'badge-active' : 'badge-deprecated'}`}>{r.status}</span>
                  </div>
                  {r.error && <div className="exec-error-msg">{r.error}</div>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* ═══════════════════ LOAD STAGE DATA ═══════════════════ */}
        <div className="ops-panel">
          <div className="ops-panel-header">
            <span className="ops-panel-icon">📥</span>
            <div>
              <div className="ops-panel-title">Load Stage Data</div>
              <div className="ops-panel-sub">Upload a local file or load from Snowflake stage / cloud storage</div>
            </div>
          </div>

          <div className="ops-field">
            <label className="ops-label">Target Table <span style={{ color: '#dc2626' }}>*</span></label>
            <select className="ops-select" value={loadTable} onChange={e => setLoadTable(e.target.value)}>
              <option value="">— Select table —</option>
              {tables.map(t => <option key={t.table_name} value={t.table_name}>{t.table_name}</option>)}
            </select>
          </div>

          <div className="ops-field">
            <label className="ops-label">Data Source</label>
            <div className="ops-source-group">
              {[{ val: 'local', icon: '📁', label: 'Local File' }, { val: 'stage', icon: '☁️', label: 'Stage / URL' }].map(({ val, icon, label }) => (
                <label key={val} className={`ops-source-btn ${sourceType === val ? 'active' : ''}`}>
                  <input type="radio" name="sourceType" value={val} checked={sourceType === val}
                    onChange={() => { setSourceType(val); setLoadResult(null); }} />
                  {icon} {label}
                </label>
              ))}
            </div>
          </div>

          {sourceType === 'local' && (
            <div
              className={`ops-drop-zone ${loadFile ? 'has-file' : ''}`}
              onDragOver={e => e.preventDefault()}
              onDrop={e => { e.preventDefault(); setLoadFile(e.dataTransfer.files[0] || null); }}
              onClick={() => loadFileRef.current?.click()}
            >
              <input ref={loadFileRef} type="file" style={{ display: 'none' }} accept=".csv,.json,.parquet,.orc,.avro,.txt"
                onChange={e => setLoadFile(e.target.files[0] || null)} />
              {loadFile ? (
                <div className="ops-file-info">
                  <span className="ops-file-icon">📄</span>
                  <span className="ops-file-name">{loadFile.name}</span>
                  <button className="btn btn-icon btn-outline" style={{ marginLeft: 'auto' }}
                    onClick={e => { e.stopPropagation(); setLoadFile(null); }}>✕</button>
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

          {sourceType === 'stage' && (
            <div className="ops-field">
              <label className="ops-label">Stage Path or URL</label>
              <input className="ops-input" placeholder="@MY_STAGE/path/  or  s3://bucket/prefix/"
                value={stagePath} onChange={e => setStagePath(e.target.value)} />
              <span className="ops-hint">Snowflake internal/named stage or external URL</span>
            </div>
          )}

          <div className="ops-field">
            <label className="ops-label">File Format</label>
            <div className="ops-fmt-group">
              {['CSV', 'JSON', 'PARQUET', 'ORC', 'AVRO'].map(fmt => (
                <button key={fmt} className={`ops-fmt-btn ${fileFormat === fmt ? 'active' : ''}`} onClick={() => setFileFormat(fmt)}>{fmt}</button>
              ))}
            </div>
          </div>

          {fileFormat === 'CSV' && (
            <div className="ops-csv-opts">
              <div className="ops-field ops-field-sm">
                <label className="ops-label">Delimiter</label>
                <input className="ops-input ops-input-xs" value={delimiter} maxLength={5} onChange={e => setDelimiter(e.target.value)} />
              </div>
              <div className="ops-field ops-field-sm" style={{ justifyContent: 'flex-end' }}>
                <label className="ops-check-label" style={{ paddingBottom: 4 }}>
                  <input type="checkbox" checked={skipHeader} onChange={e => setSkipHeader(e.target.checked)} />
                  <span>Skip header row</span>
                </label>
              </div>
            </div>
          )}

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
              <label className="ops-check-label" style={{ paddingBottom: 6 }}>
                <input type="checkbox" checked={purge} onChange={e => setPurge(e.target.checked)} />
                <span>Purge after load</span>
              </label>
            </div>
          </div>

          <button className="btn btn-load-data" style={{ width: '100%', justifyContent: 'center' }}
            disabled={loadLoading || !loadTable} onClick={handleLoad}>
            {loadLoading ? '⏳ Loading data…' : '📥 Load Data into Snowflake'}
          </button>

          {loadResult && (
            <div className={`exec-result-card ${loadResult.status}`}>
              <div className="exec-result-row">
                <span className={`exec-status-dot ${loadResult.status}`}>{loadResult.status === 'success' ? '✓' : '✗'}</span>
                <span className="exec-result-tbl">{loadTable}</span>
                {loadResult.status === 'success' && <span className="exec-rows-badge">{loadResult.rows_affected} rows</span>}
                <span className={`badge ${loadResult.status === 'success' ? 'badge-active' : 'badge-deprecated'}`}>{loadResult.status}</span>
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

        {/* ═══════════════════ IMPORT STTM (full-width) ════════════ */}
        <div className="ops-panel ops-panel-wide">
          <div className="ops-panel-header">
            <span className="ops-panel-icon">📊</span>
            <div>
              <div className="ops-panel-title">Import STTM</div>
              <div className="ops-panel-sub">
                Upload an Excel (.xlsx) or CSV file containing Source-to-Target mappings.
                Multi-sheet workbooks are processed sheet-by-sheet.
              </div>
            </div>
          </div>

          <div className="ops-import-layout">
            {/* Drop zone */}
            <div
              className={`ops-drop-zone ops-drop-zone-wide ${importFile ? 'has-file' : ''}`}
              onDragOver={e => e.preventDefault()}
              onDrop={e => { e.preventDefault(); setImportFile(e.dataTransfer.files[0] || null); setImportResult(null); }}
              onClick={() => importFileRef.current?.click()}
            >
              <input
                ref={importFileRef} type="file" style={{ display: 'none' }}
                accept=".xlsx,.xls,.csv"
                onChange={e => { setImportFile(e.target.files[0] || null); setImportResult(null); }}
              />
              {importFile ? (
                <div className="ops-file-info">
                  <span className="ops-file-icon">📊</span>
                  <span className="ops-file-name">{importFile.name}</span>
                  <button className="btn btn-icon btn-outline" style={{ marginLeft: 'auto' }}
                    onClick={e => { e.stopPropagation(); setImportFile(null); setImportResult(null); }}>✕</button>
                </div>
              ) : (
                <div className="ops-drop-hint">
                  <span style={{ fontSize: '1.8rem' }}>📊</span>
                  <span>Drag & drop or click to select STTM file</span>
                  <span className="ops-drop-sub">.xlsx · .xls · .csv</span>
                </div>
              )}
            </div>

            {/* Action + result */}
            <div className="ops-import-right">
              <button
                className="btn btn-primary"
                style={{ width: '100%', justifyContent: 'center' }}
                disabled={!importFile || importLoading}
                onClick={handleImport}
              >
                {importLoading ? '⏳ Importing…' : '📤 Import STTM Mappings'}
              </button>

              {importResult && (
                <div className={`ops-import-result ${importResult.success ? 'success' : 'error'}`}>
                  <span>{importResult.success ? '✓' : '✗'}</span>
                  <span>{importResult.message}</span>
                </div>
              )}

              <div className="ops-import-tips">
                <div className="ops-tip-title">Expected columns</div>
                <div className="ops-tip-cols">
                  Target_Table_Name · Target_Attribute_Name · Target_Data_Type ·
                  Source_Table_Name · Source_Attribute_Name · Source_Data_Type ·
                  Mapping_Type · Mapping_Logic · Transformation · Notes · Status
                </div>
                <div className="ops-tip-note">
                  Column headers are matched case-insensitively. Extra or missing columns are skipped.
                  Each sheet in a workbook is treated as a separate mapping set.
                </div>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
