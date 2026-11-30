import React, { useEffect, useRef, useState } from 'react';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import Home from './pages/Home';
import Schemes from './pages/Schemes';
import Eligibility from './pages/Eligibility';
import Documents from './pages/Documents';
import NearbyServices from './pages/NearbyServices';
import Admin from './pages/Admin';
import { fetchInterfaceTranslations } from './services/api';
import { UI_TRANSLATIONS, UI_TRANSLATION_WARNINGS } from './services/translations';
import './index.css';

export default function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [canGoBack, setCanGoBack] = useState(false);
  const [language, setLanguage] = useState('en');
  const [selectedSchemeForEligibility, setSelectedSchemeForEligibility] = useState(null);
  const navigationHistory = useRef(['chat']);
  const [, setUiTranslationVersion] = useState(0);
  const isDynamicLanguage = ['te', 'ml', 'mr', 'pa'].includes(language);
  const uiTranslationWarnings = UI_TRANSLATION_WARNINGS[language] || [];
  const uiTranslationLoading = isDynamicLanguage
    && !UI_TRANSLATIONS[language]
    && uiTranslationWarnings.length === 0;

  useEffect(() => {
    if (!isDynamicLanguage || UI_TRANSLATIONS[language]) return undefined;

    let active = true;
    fetchInterfaceTranslations(language, UI_TRANSLATIONS.en)
      .then((result) => {
        if (!active) return;
        UI_TRANSLATIONS[language] = result.translations;
        UI_TRANSLATION_WARNINGS[language] = result.translation_warnings || [];
        setUiTranslationVersion((version) => version + 1);
      })
      .catch((error) => {
        console.error('Could not translate interface labels:', error);
        if (active) {
          UI_TRANSLATION_WARNINGS[language] = [
            UI_TRANSLATION_WARNINGS.fallback[language]
          ];
          setUiTranslationVersion((version) => version + 1);
        }
      });

    return () => {
      active = false;
    };
  }, [isDynamicLanguage, language]);

  const navigateToTab = (tab) => {
    const history = navigationHistory.current;
    if (history[history.length - 1] === tab) return;
    history.push(tab);
    setCanGoBack(true);
    setActiveTab(tab);
  };

  const handleBack = () => {
    const history = navigationHistory.current;
    if (history.length <= 1) return;
    history.pop();
    setActiveTab(history[history.length - 1]);
    setCanGoBack(history.length > 1);
  };

  const handleNavigateEligibility = (scheme) => {
    setSelectedSchemeForEligibility(scheme);
    navigateToTab('eligibility');
  };

  return (
    <div className="app-shell">
      <Header
        language={language}
        setLanguage={setLanguage}
        onBack={handleBack}
        canGoBack={canGoBack}
      />
      {uiTranslationLoading && (
        <div className="translation-warning" role="status" aria-live="polite">
          {UI_TRANSLATION_WARNINGS.loading[language] || UI_TRANSLATIONS.en.interfaceTranslating}
        </div>
      )}
      {uiTranslationWarnings.length > 0 && (
        <div className="translation-warning" role="status" aria-live="polite">
          {[...new Set(uiTranslationWarnings)].join(' ')}
        </div>
      )}

      <div className="main-layout">
        <Sidebar
          activeTab={activeTab}
          setActiveTab={navigateToTab}
          language={language}
        />

        <main className="content-area">
          {activeTab === 'chat' && (
            <Home language={language} setLanguage={setLanguage} />
          )}
          {activeTab === 'schemes' && (
            <Schemes
              language={language}
              onNavigateEligibility={handleNavigateEligibility}
            />
          )}
          {activeTab === 'eligibility' && (
            <Eligibility
              language={language}
              preselectedScheme={selectedSchemeForEligibility}
            />
          )}
          {activeTab === 'documents' && (
            <Documents language={language} />
          )}
          {activeTab === 'nearby' && (
            <NearbyServices language={language} />
          )}
          {activeTab === 'admin' && (
            <Admin language={language} />
          )}
        </main>
      </div>
    </div>
  );
}
