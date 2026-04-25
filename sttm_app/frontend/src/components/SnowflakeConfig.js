import React, { useState, useEffect } from 'react';

const DEFAULTS = {
  account: '', warehouse: '', database: 'sf_db', schema: 'public', role: '',
};

export default function SnowflakeConfig({ onClose, onNotify, onSaved }) {
  const [form,      setForm]      = useState(DEFAULTS);
  const [envStatus, setEnvStatus] = useState({ has_env_creds: false, env_user: '' });
  const [testing,   setTesting]   = useState(false);
  const [saving,    setSaving]    = useState(false);
  const [testMsg,   setTestMsg]   = useState(null); // { ok, text }

  useEffect(() => {
    fetch('/api/snowflake/config')
      .then(r => r.json())
      .then(d => {
        setForm({
          account:   d.account   || '',
          warehouse: d.warehouse || '',
          database:  d.database  || 'sf_db',
          schema:    d.schema    || 'public',
          role:      d.role      || '',
        });
        setEnvStatus({ has_env_creds: d.has_env_creds, env_user: d.env_user || '' });
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const fn = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', fn);
    return () => document.removeEventListener('keydown', fn);
  }, [onClose]);

  const set = (k, v) => { setForm(prev => ({ ...prev, [k]: v })); setTestMsg(null); };

  const handleTest = async () => {
    setTesting(true); setTestMsg(null);
    try {
      const res  = await fetch('/api/snowflake/test', {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(form),
      });
      const data = await res.json();
      setTestMsg({ ok: data.success, text: data.message });
    } catch (err) {
      setTestMsg({ ok: false, text: err.message });
    } finally { setTesting(false); }
  };

  const handleSave = async () => {
    if (!form.account || !form.warehouse) {
      setTestMsg({ ok: false, text: 'Account and Warehouse are required.' });
      return;
    }
    setSaving(true);
    try {
      const res = await fetch('/api/snowflake/config', {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(form),
      });
      if (!res.ok) throw new Error('Save failed');
      onNotify('Snowflake configuration saved');
      onSaved();
      onClose();
    } catch (err) {
      onNotify(err.message, 'error');
    } finally { setSaving(false); }
  };

  return (
    <div className="modal-backdrop" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal" style={{ maxWidth: 560 }}>

        <div className="modal-header" style={{ background: 'linear-gradient(135deg,#0f172a,#1e6b9e)' }}>
          <span className="modal-title">❄️ Snowflake Connection</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        <div className="modal-body">

          {/* .env credential status */}
          <div className={`sf-env-badge ${envStatus.has_env_creds ? 'ok' : 'warn'}`}>
            {envStatus.has_env_creds ? (
              <>
                🔑 <strong>Credentials loaded from .env</strong>
                <span style={{ marginLeft: 8, opacity: .8 }}>
                  User: <code>{envStatus.env_user}</code>
                </span>
              </>
            ) : (
              <>
                ⚠ <strong>Credentials not found.</strong>
                {' '}Set <code>SNOWFLAKE_USER</code> and <code>SNOWFLAKE_PASSWORD</code>
                {' '}in <code>backend/.env</code> and restart the server.
              </>
            )}
          </div>

          {/* Account */}
          <div className="form-section-title" style={{ marginTop: 16 }}>Account</div>
          <div className="form-grid" style={{ marginBottom: 16 }}>
            <div className="form-group full">
              <label htmlFor="account">
                Account Identifier <span className="required">*</span>
              </label>
              <input
                id="account" type="text"
                value={form.account}
                onChange={e => set('account', e.target.value)}
                placeholder="e.g.  xy12345.us-east-1  or  orgname-accountname"
              />
              <span style={{ fontSize: '.74rem', color: '#94a3b8' }}>
                Snowflake ▶ Admin ▶ Accounts — copy the Account Identifier
              </span>
            </div>
            <div className="form-group">
              <label htmlFor="warehouse">Warehouse <span className="required">*</span></label>
              <input id="warehouse" type="text"
                value={form.warehouse} onChange={e => set('warehouse', e.target.value)}
                placeholder="COMPUTE_WH" />
            </div>
            <div className="form-group">
              <label htmlFor="role">Role <span style={{ color:'#94a3b8', fontWeight:400 }}>(optional)</span></label>
              <input id="role" type="text"
                value={form.role} onChange={e => set('role', e.target.value)}
                placeholder="SYSADMIN" />
            </div>
          </div>

          {/* Target DB — pre-filled, editable */}
          <div className="form-section-title">Target Database</div>
          <div className="form-grid" style={{ marginBottom: 16 }}>
            <div className="form-group">
              <label htmlFor="database">Database</label>
              <input id="database" type="text"
                value={form.database} onChange={e => set('database', e.target.value)}
                placeholder="sf_db" />
            </div>
            <div className="form-group">
              <label htmlFor="schema">Schema</label>
              <input id="schema" type="text"
                value={form.schema} onChange={e => set('schema', e.target.value)}
                placeholder="public" />
            </div>
          </div>

          {/* Test result */}
          {testMsg && (
            <div className={`sf-test-result ${testMsg.ok ? 'ok' : 'fail'}`}>
              {testMsg.ok ? '✓' : '✗'} {testMsg.text}
            </div>
          )}
        </div>

        <div className="modal-footer">
          <button className="btn btn-outline" onClick={onClose}>Cancel</button>
          <button className="btn btn-outline" onClick={handleTest}
            disabled={testing || !form.account}>
            {testing ? '⏳ Testing…' : '🔌 Test Connection'}
          </button>
          <button className="btn btn-primary" onClick={handleSave} disabled={saving}>
            {saving ? 'Saving…' : 'Save'}
          </button>
        </div>
      </div>
    </div>
  );
}
