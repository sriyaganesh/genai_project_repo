import React, { useState, useEffect } from 'react';

export default function TableActionModal({
  tableName, action, snowflakeConfigured,
  onClose, onNotify, onOpenSnowflakeConfig,
}) {
  const [sql,     setSql]     = useState('');
  const [result,  setResult]  = useState(null);   // { status, rows_affected, error }
  const [loading, setLoading] = useState(false);
  const [phase,   setPhase]   = useState('preview'); // preview | result

  const isCreate = action === 'create_tables';
  const title    = isCreate
    ? `🏗 Create Table — ${tableName}`
    : `📥 Load Data — ${tableName}`;

  useEffect(() => {
    const fn = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', fn);
    return () => document.removeEventListener('keydown', fn);
  }, [onClose]);

  // Fetch SQL preview on open
  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const res  = await fetch('/api/execute/preview', {
          method:  'POST',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify({ action, tables: [tableName] }),
        });
        const data = await res.json();
        setSql(data[0]?.sql || '-- No SQL generated');
      } catch (err) {
        setSql(`-- Error generating SQL: ${err.message}`);
      } finally {
        setLoading(false);
      }
    })();
  }, [tableName, action]);

  const handleExecute = async () => {
    if (!snowflakeConfigured) {
      onNotify('Please configure Snowflake connection first.', 'error');
      return;
    }
    setLoading(true);
    try {
      const res  = await fetch('/api/execute/run', {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ action, tables: [tableName] }),
      });
      const data = await res.json();
      const r    = data[0] || {};
      setResult(r);
      setPhase('result');
      onNotify(
        r.status === 'success'
          ? `${isCreate ? 'Table created' : 'Data loaded'}: ${tableName}`
          : `Failed: ${r.error}`,
        r.status === 'success' ? 'success' : 'error',
      );
    } catch (err) {
      onNotify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal" style={{ maxWidth: 780 }}>

        {/* Header */}
        <div className="modal-header" style={{
          background: isCreate
            ? 'linear-gradient(135deg,#0f172a,#166534)'
            : 'linear-gradient(135deg,#0f172a,#1d4ed8)',
        }}>
          <span className="modal-title">{title}</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        <div className="modal-body">

          {/* Snowflake status bar */}
          <div className={`sf-status-bar ${snowflakeConfigured ? 'ok' : 'warn'}`}>
            {snowflakeConfigured ? (
              <>❄️ <strong>Snowflake connected</strong> — execution will run on the configured account.</>
            ) : (
              <>
                ⚠ <strong>Snowflake not configured.</strong>{' '}
                <button className="btn-link" onClick={onOpenSnowflakeConfig}>
                  Configure now →
                </button>
              </>
            )}
          </div>

          {/* SQL Preview */}
          {phase === 'preview' && (
            <div>
              <div className="exec-section-title" style={{ marginBottom: 8 }}>
                Generated SQL
                <span style={{ fontSize: '.78rem', fontWeight: 400, color: '#94a3b8' }}>
                  Review before executing
                </span>
              </div>
              {loading ? (
                <div className="loading-wrap"><div className="spinner" /> Generating SQL…</div>
              ) : (
                <pre className="exec-sql-code" style={{ borderRadius: 8, maxHeight: 340, overflowY: 'auto' }}>
                  {sql}
                </pre>
              )}
            </div>
          )}

          {/* Result */}
          {phase === 'result' && result && (
            <div>
              <div className="exec-section-title" style={{ marginBottom: 10 }}>Execution Result</div>
              <div className={`exec-result-card ${result.status}`} style={{ borderRadius: 8 }}>
                <div className="exec-result-row">
                  <span className={`exec-status-dot ${result.status}`}>
                    {result.status === 'success' ? '✓' : '✗'}
                  </span>
                  <span className="exec-result-tbl">{tableName}</span>
                  {result.status === 'success' && result.rows_affected > 0 && (
                    <span className="exec-rows-badge">{result.rows_affected} rows</span>
                  )}
                  <span className={`badge ${result.status === 'success' ? 'badge-active' : 'badge-deprecated'}`}>
                    {result.status}
                  </span>
                </div>
                {result.error && <div className="exec-error-msg">{result.error}</div>}
                <details className="exec-sql-details">
                  <summary>View SQL</summary>
                  <pre className="exec-sql-code">{result.sql}</pre>
                </details>
              </div>
            </div>
          )}

        </div>

        {/* Footer */}
        <div className="modal-footer">
          <button className="btn btn-outline" onClick={onClose}>
            {phase === 'result' ? 'Close' : 'Cancel'}
          </button>
          {phase === 'preview' && (
            <button
              className={`btn ${isCreate ? 'btn-create-tbl' : 'btn-load-data'}`}
              onClick={handleExecute}
              disabled={loading || !sql || sql.startsWith('--')}
            >
              {loading ? '⏳ Executing…'
                : isCreate ? '🏗 Create Table in Snowflake'
                : '📥 Load Data into Snowflake'}
            </button>
          )}
          {phase === 'result' && result?.status === 'failed' && (
            <button className="btn btn-outline" onClick={() => setPhase('preview')}>
              ← Back to SQL
            </button>
          )}
        </div>

      </div>
    </div>
  );
}
