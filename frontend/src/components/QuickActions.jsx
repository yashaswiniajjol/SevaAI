import React from 'react';
import { UI_TRANSLATIONS } from '../services/translations';

export default function QuickActions({ onSelectQuery, language }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const isNewLanguage = ['te', 'ml', 'mr', 'pa'].includes(language);
  const queries = isNewLanguage ? {
    farmer: t.quickQueryFarmer,
    student: t.quickQueryStudent,
    women: t.quickQueryWomen,
    health: t.quickQueryHealth,
    nearby: t.quickQueryNearby
  } : null;

  const actions = [
    { label: t.quickActionFarmer, query: queries?.farmer || (language === 'kn' ? 'ರೈತರ ಯೋಜನೆಗಳು ಯಾವುವು?' : language === 'hi' ? 'किसानों के लिए योजनाएं बताएं' : language === 'ta' ? 'விவசாயிகளுக்கான திட்டங்கள் யாவை?' : 'Find schemes for farmers') },
    { label: t.quickActionStudent, query: queries?.student || (language === 'kn' ? 'ವಿದ್ಯಾರ್ಥಿವೇತನ ಯೋಜನೆ ಹುಡುಕಲು ಸಹಾಯ ಮಾಡಿ' : language === 'hi' ? 'छात्रवृत्ति खोजने में मदद करें' : language === 'ta' ? 'உதவித்தொகை திட்டங்கள் பற்றி கூறுக' : 'Help me find a scholarship') },
    { label: t.quickActionWomen, query: queries?.women || (language === 'kn' ? 'ನನ್ನ ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ' : language === 'hi' ? 'मेरी पात्रता जांचें' : language === 'ta' ? 'எனது தகுதியை சரிபார்க்கவும்' : 'Check my eligibility') },
    { label: t.quickActionHealth, query: queries?.health || (language === 'kn' ? 'ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?' : language === 'hi' ? 'मुझे कौन से दस्तावेज चाहिए?' : language === 'ta' ? 'எனக்கு என்ன ஆவணங்கள் தேவை?' : 'Which documents do I need?') },
    { label: t.quickActionNearby, query: queries?.nearby || (language === 'kn' ? 'ಹತ್ತಿರದ ಸೇವಾ ಕೇಂದ್ರ ಹುಡುಕಿ' : language === 'hi' ? 'नजदीकी सेवा केंद्र खोजें' : language === 'ta' ? 'அருகிலுள்ள சேவை மையம் கண்டறியவும்' : 'Find a nearby service centre') },
  ];

  return (
    <div className="quick-actions-container">
      {actions.map((act, index) => (
        <button
          key={index}
          onClick={() => onSelectQuery(act.query)}
          className="quick-action-pill"
        >
          {act.label}
        </button>
      ))}
    </div>
  );
}
