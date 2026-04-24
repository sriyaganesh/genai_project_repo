import React, { useState, useMemo, useEffect, useCallback } from 'react';

const TABS = [
  { id: 'create_tables', label: '🏗 Create Tables', desc: 'Generates CREATE TABLE IF NOT EXISTS statements from target table definitions and executes them in the execution database.' },
  { id: 'data_load',     label: '📥 Load Data',     desc: 'Generates INSERT … SELECT statements using the mapping logic for each column and executes them against the execution database.' },
  { id: 'history',       label: '🕒 History',        desc: 'Execution history — all Create Tables and Load Data runs.' },
];

export default function ExecutePanel({ mappings, onClose, onNotify }) {
  const [activeTab,      setActiveTab]      = useState('create_tables');
  const [selectedTables, setSelectedTables] = useState(new Set());
  const [preview,        setPreview]        = useState([]);
  const [results,        setResults]        = useState([]);
  const [logs,           setLogs]           = useState([]);
  const [loading,        setLoading]        = useState(false);
  const [phase,          setPhase]          = useState('select'); // select | preview | results

  // Unique active target tables from the current mapping list
  const tables = useMemo(() => {
    const s = new Set(
      mappings
        .filter(m => m.status === 'Active' && m.target_table_name)
        .map(m => m.target_table_name)
    );
    return [...s].sort();
  }, [mappings]);

  // Count active columns per table
  const colCount = useMemo(() => {
    const map = {};
    mappings.forEach(m => {
      if (m.status === 'Active' && m.target_table_name) {
        map[m.target_table_name] = (map[m.target_table_name] || 0) + 1;
      }
    });
    return map;
  }, [mappings]);

  // Select all by default
  useEffect(() => {
    setSelectedTables(new Set(tables));
  }, [tables]);

  const fetchLogs = useCallback(async () => {
    try {
      const res  = await fetch('/api/execute/logs');
      const data = await res.json();
      setLogs(data);
    } catch (_) {}
  }, []);

  useEffect(() => {
    if (activeTab === 'history') fetchLogs();
  }, [activeTab, fetchLogs]);

  const switchTab = (id) => {
    setActiveTab(id);
    setPhase('select');
    setPreview([]);
    setResults([]);
  };

  const toggleTable = (name) =>
    setSelectedTables(prev => {
      const next = new Set(prev);
      next.has(name) ? next.delete(name) : next.add(name);
      return next;
    });

  const handlePreview = async () => {
    setLoading(true);
    try {
      const res  = await fetch('/api/execute/preview', {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ action: activeTab, tables: [...selectedTables] }),
      });
      if (!res.ok) throw new Error('Preview failed');
      setPreview(await res.json());
      setPhase('preview');
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleExecute = async () => {
    setLoading(true);
    try {
      const res  = await fetch('/api/execute/run', {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ action: activeTab, tables: [...selectedTables] }),
      });
      if (!res.ok) throw new Error('Execution failed');
      const data   = await res.json();
      const failed = data.filter(r => r.status === 'failed').length;
      setResults(data);
      setPhase('results');
      onNotify(
        failed
          ? `Completed with ${failed} failure(s) — check results for details`
          : `Successfully executed ${data.length} table(s)`,
        failed ? 'error' : 'success'
      );
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  const reset = () => { setPhase('select'); setPreview([]); setResults([]); };

  // ── helpers ────────────────────────────────────────────────
  const actionLabel = activeTab === 'create_tables' ? 'Create Tables' : 'Load Data';

  return (
    <div className="modal-backdrop" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal modal-xl">

        {/* Header */}
        <div className="modal-header">
          <span className="modal-title">⚡ Execute Actions</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {/* Tabs */}
        <div className="exec-tabs">
          {TABS.map(t => (
            <button
              key={t.id}
              className={`exec-tab ${activeTab === t.id ? 'active' : ''}`}
              onClick={() => switchTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Body */}
        <div className="modal-body exec-body">

          {/* Description */}
          <p className="exec-desc">
            {TABS.find(t => t.id === activeTab)?.desc}
          </p>

          {/* ── HISTORY TAB ── */}
          {activeTab === 'history' && (
            <div>
              <div className="exec-section-title" style={{ marginBottom: 12 }}>
                Recent Executions
                <button className="btn btn-outline btn-sm" onClick={fetchLogs}>↻ Refresh</button>
              </div>
              {logs.length === 0 ? (
                <div className="exec-empty">No executions yet.</div>
              ) : (
                <div className="exec-log-table-wrap">
                  <table className="exec-log-table">
                    <thead>
                      <tr>
                        <th>Time</th>
                        <th>Action</th>
                        <th>Table</th>
                        <th>Status</th>
                        <th>Rows</th>
                        <th>Error</th>
                      </tr>
                    </thead>
                    <tbody>
                      {logs.map(l => (
                        <tr key={l.id}>
                          <td className="log-time">{new Date(l.executed_at).toLocaleString()}</td>
                          <td>
                            <span className={`badge ${l.action === 'create_tables' ? 'badge-lookup' : 'badge-direct'}`}>
                              {l.action === 'create_tables' ? '🏗 Create' : '📥 Load'}
                            </span>
                          </td>
                          <td className="log-table">{l.target_table}</td>
                          <td>
                            <span className={`badge ${l.status === 'success' ? 'badge-active' : 'badge-deprecated'}`}>
                              {l.status === 'success' ? '✓ success' : '✗ failed'}
                            </span>
                          </td>
                          <td style={{ textAlign: 'center' }}>{l.rows_affected ?? '—'}</td>
                          <td className="log-error">{l.error_message || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* ── CREATE TABLES / DATA LOAD TABS ── */}
          {activeTab !== 'history' && (
            <>
              {/* Table selection */}
              {(phase === 'select' || phase === 'preview') && (
                <div className="exec-section">
                  <div className="exec-section-title">
                    Select Target Tables
                    <div style={{ display: 'flex', gap: 6 }}>
                      <button className="btn btn-outline btn-sm" onClick={() => setSelectedTables(new Set(tables))}>All</button>
                      <button className="btn btn-outline btn-sm" onClick={() => setSelectedTables(new Set())}>None</button>
                    </div>
                  </div>
                  {tables.length === 0 ? (
                    <div className="exec-empty">No active mappings found. Add mappings with status "Active" first.</div>
                  ) : (
                    <div className="exec-table-list">
                      {tables.map(tbl => (
                        <label key={tbl} className={`exec-table-item ${selectedTables.has(tbl) ? 'selected' : ''}`}>
                          <input
                            type="checkbox"
                            checked={selectedTables.has(tbl)}
                            onChange={() => toggleTable(tbl)}
                          />
                          <span className="exec-tbl-name">{tbl}</span>
                          <span className="exec-tbl-cols">{colCount[tbl] || 0} cols</span>
                        </label>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* SQL Preview */}
              {phase === 'preview' && preview.length > 0 && (
                <div className="exec-section">
                  <div className="exec-section-title">SQL Preview ({preview.length} tables)</div>
                  <div className="exec-sql-list">
                    {preview.map(p => (
                      <details key={p.table} className="exec-sql-block" open>
                        <summary className="exec-sql-summary">
                          <span className="exec-sql-tbl">📄 {p.table}</span>
                          <span className="exec-sql-meta">{p.column_count} columns</span>
                        </summary>
                        <pre className="exec-sql-code">{p.sql}</pre>
                      </details>
                    ))}
                  </div>
                </div>
              )}

              {/* Results */}
              {phase === 'results' && results.length > 0 && (
                <div className="exec-section">
                  <div className="exec-section-title">
                    Execution Results
                    <span style={{ fontWeight: 400, color: '#64748b', fontSize: '.82rem' }}>
                      {results.filter(r => r.status === 'success').length}/{results.length} succeeded
                    </span>
                  </div>
                  <div className="exec-results-list">
                    {results.map(r => (
                      <div key={r.table} className={`exec-result-card ${r.status}`}>
                        <div className="exec-result-row">
                          <span className={`exec-status-dot ${r.status}`}>
                            {r.status === 'success' ? '✓' : '✗'}
                          </span>
                          <span className="exec-result-tbl">{r.table}</span>
                          {r.status === 'success' && r.rows_affected > 0 && (
                            <span className="exec-rows-badge">{r.rows_affected} rows</span>
                          )}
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
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer */}
        <div className="modal-footer">
          <button className="btn btn-outline" onClick={onClose}>Close</button>

          {activeTab !== 'history' && phase !== 'results' && (
            <>
              <button
                className="btn btn-outline"
                onClick={handlePreview}
                disabled={loading || selectedTables.size === 0}
              >
                {loading && phase === 'select' ? '⏳ Loading…' : '👁 Preview SQL'}
              </button>
              <button
                className={`btn ${activeTab === 'create_tables' ? 'btn-success' : 'btn-primary'}`}
                onClick={handleExecute}
                disabled={loading || selectedTables.size === 0}
              >
                {loading && phase === 'preview'
                  ? '⏳ Executing…'
                  : activeTab === 'create_tables' ? '🏗 Create Tables' : '📥 Load Data'}
              </button>
            </>
          )}

          {activeTab !== 'history' && phase === 'results' && (
            <button className="btn btn-outline" onClick={reset}>← Back</button>
          )}
        </div>

      </div>
    </div>
  );
}
