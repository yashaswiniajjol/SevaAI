import React, { useState, useEffect } from 'react';
import SchemeCard from '../components/SchemeCard';
import { fetchSchemes } from '../services/api';
import { Search, Filter, RefreshCw, AlertCircle } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';

export default function Schemes({ language, onNavigateEligibility }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const [schemes, setSchemes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');

  const categoryLabels = {
    all: t.allCategories,
    Agriculture: t.categoryAgriculture || 'Agriculture',
    Education: t.categoryEducation || 'Education',
    'Women Welfare': t.categoryWomenWelfare || 'Women Welfare',
    Health: t.categoryHealth || 'Health',
  };

  const loadSchemes = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await fetchSchemes({ category, search, status: 'approved', language });
      setSchemes(Array.isArray(data) ? data : []);
    } catch (e) {
      console.error('Error fetching schemes:', e);
      setError(t.loadError || 'Could not load schemes. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSchemes();
  }, [category, language]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    loadSchemes();
  };

  return (
    <div className="page-container page-padded">
      <div className="page-header">
        <h2>{t.schemesPageHeader}</h2>
        <p>{t.schemesPageSub}</p>
      </div>

      <div className="search-filter-row">
        <form onSubmit={handleSearchSubmit} className="search-box">
          <Search size={18} className="search-icon" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t.searchPlaceholder}
            className="search-input"
          />
          <button type="submit" className="btn-primary">{t.send}</button>
        </form>

        <div className="filter-dropdown">
          <Filter size={18} />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="select-field"
            aria-label={t.filterCategory}
          >
            <option value="all">{categoryLabels.all}</option>
            <option value="Agriculture">{categoryLabels.Agriculture}</option>
            <option value="Education">{categoryLabels.Education}</option>
            <option value="Women Welfare">{categoryLabels['Women Welfare']}</option>
            <option value="Health">{categoryLabels.Health}</option>
          </select>
        </div>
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
        <div className="schemes-grid">
          {schemes.map((scheme) => (
            <SchemeCard
              key={scheme.id}
              scheme={scheme}
              onCheckEligibility={() => onNavigateEligibility && onNavigateEligibility(scheme)}
              language={language}
            />
          ))}
        </div>
      )}
    </div>
  );
}
