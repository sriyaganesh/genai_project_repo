import React, { useState, useEffect, useCallback } from 'react';
import STTMTable from './components/STTMTable';
import STTMForm from './components/STTMForm';
import FilterBar from './components/FilterBar';
import TableActionModal from './components/TableActionModal';
import TableOperationsTab from './components/TableOperationsTab';

const API = '/api';

export default function App() {
  const [activeTab,       setActiveTab]       = useState('operations');
  const [mappings,        setMappings]        = useState([]);
  const [stats,           setStats]           = useState({});
  const [loading,         setLoading]         = useState(true);
  const [error,           setError]           = useState(null);
  const [showForm,        setShowForm]        = useState(false);
  const [tableAction,     setTableAction]     = useState(null); // { table, action }
  const [editingMapping,  setEditingMapping]  = useState(null);
  const [filters,         setFilters]         = useState({ search: '', mapping_type: '', status: '' });
  const [toast,           setToast]           = useState(null);

  const notify = (message, type = 'success') => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 3500);
  };

  const fetchStats = useCallback(async () => {
    try {
      const res = await fetch(`${API}/stats`);
      if (res.ok) setStats(await res.json());
    } catch (_) {}
  }, []);

  const fetchMappings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (filters.search)       params.append('search',       filters.search);
      if (filters.mapping_type) params.append('mapping_type', filters.mapping_type);
      if (filters.status)       params.append('status',       filters.status);

      const res = await fetch(`${API}/mappings?${params}`);
      if (!res.ok) throw new Error(`Server error: ${res.status}`);
      setMappings(await res.json());
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    fetchMappings();
    fetchStats();
  }, [fetchMappings, fetchStats]);

  const handleAddNew    = ()  => { setEditingMapping(null); setShowForm(true); };
  const handleEdit      = (m) => { setEditingMapping(m);    setShowForm(true); };
  const handleTableAction = (tableName, action) => setTableAction({ table: tableName, action });

  const handleDuplicate = async (m) => {
    const { id, created_at, updated_at, ...data } = m;
    try {
      const res = await fetch(`${API}/mappings`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(data),
      });
      if (!res.ok) throw new Error('Duplicate failed');
      notify('Mapping duplicated');
      fetchMappings(); fetchStats();
    } catch (err) { notify(err.message, 'error'); }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this mapping?')) return;
    try {
      const res = await fetch(`${API}/mappings/${id}`, { method: 'DELETE' });
      if (!res.ok) throw new Error('Delete failed');
      notify('Mapping deleted');
      fetchMappings(); fetchStats();
    } catch (err) { notify(err.message, 'error'); }
  };

  const handleBulkDelete = async (ids) => {
    if (!window.confirm(`Delete ${ids.length} selected mapping${ids.length !== 1 ? 's' : ''}?`)) return false;
    try {
      const res  = await fetch(`${API}/mappings/bulk-delete`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ ids }),
      });
      if (!res.ok) throw new Error('Bulk delete failed');
      const data = await res.json();
      notify(data.message);
      fetchMappings(); fetchStats();
      return true;
    } catch (err) { notify(err.message, 'error'); return false; }
  };

  const handleSave = async (formData) => {
    try {
      const url    = editingMapping ? `${API}/mappings/${editingMapping.id}` : `${API}/mappings`;
      const method = editingMapping ? 'PUT' : 'POST';
      const res = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(formData),
      });
      if (!res.ok) { const e = await res.json(); throw new Error(e.error || 'Save failed'); }
      notify(editingMapping ? 'Mapping updated' : 'Mapping created');
      setShowForm(false);
      fetchMappings(); fetchStats();
    } catch (err) { notify(err.message, 'error'); }
  };

  const handleExport = async () => {
    try {
      notify('Preparing download…', 'info');
      const res  = await fetch(`${API}/mappings/export`);
      if (!res.ok) throw new Error('Export failed');
      const blob = await res.blob();
      const url  = URL.createObjectURL(blob);
      const a    = document.createElement('a');
      a.href = url; a.download = 'STTM_Mappings.xlsx';
      document.body.appendChild(a); a.click();
      document.body.removeChild(a); URL.revokeObjectURL(url);
      notify('Downloaded STTM_Mappings.xlsx');
    } catch (err) { notify(err.message, 'error'); }
  };

  const handleImport = async (file) => {
    const fd = new FormData(); fd.append('file', file);
    try {
      const res  = await fetch(`${API}/mappings/import`, { method: 'POST', body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Import failed');
      notify(data.message, 'success');
      fetchMappings(); fetchStats();
    } catch (err) { notify(err.message, 'error'); }
  };

  return (
    <div className="app">
      {/* Header */}
      <header className="app-header">
        <div className="header-inner">
          <div className="header-brand">
            <div className="brand-icon">⟷</div>
            <div>
              <div className="brand-title">STTM Manager</div>
              <div className="brand-sub">Source to Target Mapping</div>
            </div>
          </div>
          <div className="header-stats">
            <div className="stat-card">
              <span className="stat-num">{stats.total ?? 0}</span>
              <span className="stat-lbl">Total</span>
            </div>
            <div className="stat-card">
              <span className="stat-num">{stats.active ?? 0}</span>
              <span className="stat-lbl">Active</span>
            </div>
            <div className="stat-card">
              <span className="stat-num">{stats.draft ?? 0}</span>
              <span className="stat-lbl">Draft</span>
            </div>
            <div className="stat-card">
              <span className="stat-num">{stats.target_tables ?? 0}</span>
              <span className="stat-lbl">Tgt Tables</span>
            </div>
            <div className="stat-card">
              <span className="stat-num">{stats.source_tables ?? 0}</span>
              <span className="stat-lbl">Src Tables</span>
            </div>
          </div>
        </div>
      </header>

      {toast && <div className={`toast ${toast.type}`}>{toast.message}</div>}

      {/* Tab navigation */}
      <nav className="app-nav-tabs">
        <div className="app-nav-inner">
          <button
            className={`app-nav-tab ${activeTab === 'operations' ? 'active' : ''}`}
            onClick={() => setActiveTab('operations')}
          >
            ⚡ Table Operations
          </button>
          <button
            className={`app-nav-tab ${activeTab === 'mappings' ? 'active' : ''}`}
            onClick={() => setActiveTab('mappings')}
          >
            🗂 STTM Mappings
          </button>
        </div>
      </nav>

      <main className="app-main">
        {activeTab === 'operations' ? (
          <TableOperationsTab onNotify={notify} onMappingsChanged={fetchMappings} />
        ) : (
          <>
            <FilterBar
              filters={filters}
              onFilterChange={setFilters}
              onAddNew={handleAddNew}
              onExport={handleExport}
              onImport={handleImport}
            />

            {loading ? (
              <div className="loading-wrap"><div className="spinner" /> Loading mappings…</div>
            ) : error ? (
              <div className="error-box">⚠ {error}</div>
            ) : (
              <STTMTable
                mappings={mappings}
                onEdit={handleEdit}
                onDelete={handleDelete}
                onDuplicate={handleDuplicate}
                onTableAction={handleTableAction}
                onBulkDelete={handleBulkDelete}
              />
            )}
          </>
        )}
      </main>

      {/* Add / Edit mapping */}
      {showForm && (
        <STTMForm
          mapping={editingMapping}
          onSave={handleSave}
          onClose={() => setShowForm(false)}
        />
      )}

      {/* Per-table create / load modal */}
      {tableAction && (
        <TableActionModal
          tableName={tableAction.table}
          action={tableAction.action}
          onClose={() => setTableAction(null)}
          onNotify={notify}
        />
      )}
    </div>
  );
}
