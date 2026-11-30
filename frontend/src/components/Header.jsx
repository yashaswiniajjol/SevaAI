import React from 'react';
import { ShieldCheck, Languages, Landmark, ArrowLeft } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';

export default function Header({ language, setLanguage, onBack, canGoBack }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;

  return (
    <header className="header-bar">
      <div className="header-brand">
        <div className="logo-icon">
          <Landmark size={24} className="icon-emblem" />
        </div>
        <div>
          <div className="brand-title-row">
            <h1 className="brand-title">{t.appTitle}</h1>
            <span className="badge-grounded">
              <ShieldCheck size={14} className="badge-icon" /> {t.verifiedRAG}
            </span>
            <span className="badge-gov">{t.officialCitizenServices}</span>
          </div>
          <p className="brand-subtitle">{t.appSubtitle}</p>
        </div>
      </div>

      <div className="header-actions">
        <button
          type="button"
          className="header-back-button"
          onClick={onBack}
          disabled={!canGoBack}
          aria-label={t.backButton}
        >
          <ArrowLeft size={17} />
          <span>{t.backButton}</span>
        </button>
        <div className="language-selector">
          <Languages size={18} className="lang-icon" />
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="lang-select"
            aria-label={t.selectLanguage}
          >
            <option value="en">English (English)</option>
            <option value="kn">ಕನ್ನಡ (Kannada)</option>
            <option value="hi">हिंदी (Hindi)</option>
            <option value="ta">தமிழ் (Tamil)</option>
            <option value="te">తెలుగు (Telugu)</option>
            <option value="ml">മലയാളം (Malayalam)</option>
            <option value="mr">मराठी (Marathi)</option>
            <option value="pa">ਪੰਜਾਬੀ (Punjabi)</option>
          </select>
        </div>
      </div>
    </header>
  );
}
