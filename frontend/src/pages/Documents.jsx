import React, { useState, useEffect } from 'react';
import { fetchSchemes } from '../services/api';
import { FileCheck, ShieldCheck, Search, AlertCircle, RefreshCw } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';

export default function Documents({ language }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const [schemes, setSchemes] = useState([]);
  const [selectedScheme, setSelectedScheme] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [searchFilter, setSearchFilter] = useState('');

  const loadSchemes = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await fetchSchemes({ status: 'approved', language });
      const safeData = Array.isArray(data) ? data : [];
      setSchemes(safeData);
      if (safeData.length > 0) {
        setSelectedScheme((prev) => {
          const found = safeData.find((s) => s.id === prev?.id);
          return found || safeData[0];
        });
      } else {
        setSelectedScheme(null);
      }
    } catch (e) {
      console.error('Error fetching schemes for documents checklist:', e);
      setError(t.loadError || 'Could not load schemes. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSchemes();
  }, [language]);

  const filteredSchemes = schemes.filter((s) => {
    if (!searchFilter.trim()) return true;
    const term = searchFilter.toLowerCase();
    return (
      (s.name && s.name.toLowerCase().includes(term)) ||
      (s.category && s.category.toLowerCase().includes(term)) ||
      (s.department && s.department.toLowerCase().includes(term))
    );
  });
  const translationWarnings = Array.isArray(selectedScheme?.translation_warnings)
    ? [...new Set(selectedScheme.translation_warnings.filter((warning) => typeof warning === 'string' && warning.trim()))]
    : [];
  const rawDocuments = selectedScheme?.documents;
  const documentEntries = Array.isArray(rawDocuments)
    ? rawDocuments
    : typeof rawDocuments === 'string' ? [rawDocuments] : [];
  const listedDocuments = documentEntries.filter((doc) => typeof doc === 'string' && doc.trim());
  const hasInvalidDocumentEntries = (
    (Array.isArray(rawDocuments) && rawDocuments.some((doc) => typeof doc !== 'string'))
    || (rawDocuments !== undefined && rawDocuments !== null && !Array.isArray(rawDocuments) && typeof rawDocuments !== 'string')
  );

  return (
    <div className="page-container page-padded">
      <div className="page-header">
        <h2>{t.documentsPageHeader}</h2>
        <p>{t.documentsPageSub}</p>
      </div>

      {loading ? (
        <div className="loading-container">
          <RefreshCw className="spin" size={32} />
          <p>{t.loadingSchemes}</p>
        </div>
      ) : error ? (
        <div className="error-state-card" style={{ padding: '24px', textAlign: 'center', background: '#fee2e2', borderRadius: '8px', border: '1px solid #f87171', margin: '20px 0' }}>
          <AlertCircle size={32} style={{ color: '#dc2626', marginBottom: '8px' }} />
          <p style={{ color: '#991b1b', fontWeight: 600, marginBottom: '12px' }}>{error}</p>
          <button type="button" onClick={loadSchemes} className="btn-primary" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
            <RefreshCw size={16} /> {t.retry}
          </button>
        </div>
      ) : schemes.length === 0 ? (
        <div className="empty-state">
          <p>{t.emptySchemes}</p>
        </div>
      ) : (
        <div className="documents-layout">
          <div className="scheme-selector-sidebar">
            <h3>{t.selectSchemeLabel}</h3>

            <div className="doc-search-box" style={{ marginBottom: '12px', position: 'relative' }}>
              <input
                type="text"
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                placeholder={t.searchSchemes || 'Search schemes...'}
                className="input-field"
                style={{ paddingLeft: '32px', width: '100%', boxSizing: 'border-box' }}
              />
              <Search size={16} style={{ position: 'absolute', left: '10px', top: '12px', color: '#64748b' }} />
            </div>

            <div className="scheme-selector-list">
              {filteredSchemes.map((s) => (
                <button
                  key={s.id}
                  onClick={() => setSelectedScheme(s)}
                  className={`scheme-select-card ${selectedScheme?.id === s.id ? 'active' : ''}`}
                >
                  <div className="scheme-select-title">{s.name}</div>
                  <div className="scheme-select-cat">{s.category}</div>
                </button>
              ))}
              {filteredSchemes.length === 0 && (
                <p style={{ fontSize: '0.85rem', color: '#64748b', padding: '12px' }}>{t.emptySchemes}</p>
              )}
            </div>
          </div>

          <div className="checklist-main-panel">
            {selectedScheme ? (
              <div className="doc-checklist-card">
                <div className="doc-header">
                  <div>
                    <span className="cat-badge">{selectedScheme.category}</span>
                    <h3>{selectedScheme.name}</h3>
                    <div className="dept-name">{selectedScheme.department}</div>
                  </div>
                  {selectedScheme.verification_status === 'approved' && (
                    <div className="verified-pill">
                      <ShieldCheck size={16} /> {t.verifiedSource}
                    </div>
                  )}
                </div>

                {translationWarnings.length > 0 && (
                  <div className="translation-warning" role="status" aria-live="polite">
                    {translationWarnings.join(' ') || t.translationWarning}
                  </div>
                )}

                <div className="checklist-section">
                  <h4>{t.mandatoryDocsLabel} ({listedDocuments.length})</h4>
                  <div className="doc-items-grid">
                    {[...new Set(listedDocuments)].map((doc, idx) => (
                      <div key={idx} className="doc-item-box">
                        <FileCheck className="doc-icon" size={20} />
                        <div className="doc-text">{doc}</div>
                      </div>
                    ))}
                    {listedDocuments.length === 0 && (
                      <p style={{ color: '#64748b', fontStyle: 'italic' }}>
                        {t.noDocumentsAvailable}
                      </p>
                    )}
                  </div>
                  {hasInvalidDocumentEntries && (
                    <p style={{ color: '#64748b', fontSize: '0.85rem' }}>{t.invalidDocumentEntries}</p>
                  )}
                  <p style={{ color: '#64748b', fontSize: '0.85rem' }}>{t.documentsListedNote}</p>
                </div>

                <div className="application-mode-box">
                  <h4>{t.appMethodLabel}</h4>
                  <p><strong>{t.modeLabel}:</strong> {selectedScheme.application_mode || 'Online & Offline'}</p>
                  {selectedScheme.official_source_url && (
                    <p>
                      <strong>{t.portalUrlLabel}:</strong>{' '}
                      <a href={selectedScheme.official_source_url} target="_blank" rel="noreferrer">
                        {selectedScheme.official_source_url}
                      </a>
                    </p>
                  )}
                  {selectedScheme.application_steps && (
                    <div className="steps-snippet">
                      <strong>{t.procedureOverviewLabel}:</strong>
                      <p>{selectedScheme.application_steps}</p>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="empty-state">{t.emptySchemes}</div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
