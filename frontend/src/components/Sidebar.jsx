import React from 'react';
import { MessageSquare, Search, CheckCircle2, FileText, MapPin, Database } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';

export default function Sidebar({ activeTab, setActiveTab, language }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;

  const navItems = [
    { id: 'chat', label: t.navHome, icon: MessageSquare },
    { id: 'schemes', label: t.navSchemes, icon: Search },
    { id: 'eligibility', label: t.navEligibility, icon: CheckCircle2 },
    { id: 'documents', label: t.navDocuments, icon: FileText },
    { id: 'nearby', label: t.navNearby, icon: MapPin },
    { id: 'admin', label: t.navAdmin, icon: Database },
  ];

  return (
    <aside className="sidebar">
      <nav className="nav-menu">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`nav-item ${isActive ? 'active' : ''}`}
            >
              <Icon size={20} className="nav-icon" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <div className="system-status-card">
          <div className="status-dot online"></div>
          <div>
            <div className="status-title">{t.officialSources}</div>
            <div className="status-desc">{t.antiHallucination}</div>
          </div>
        </div>
      </div>
    </aside>
  );
}
