import React, { createContext, useContext, useState } from 'react';

const LanguageContext = createContext();

export const UI_TRANSLATIONS = {
  en: {
    title: "SevaAI",
    subtitle: "Multilingual AI Assistant for Government Schemes & Civic Services",
    chatTab: "Chat Copilot",
    schemesTab: "Find Schemes",
    eligibilityTab: "Check Eligibility",
    documentsTab: "Required Documents",
    nearbyTab: "Nearby Services",
    adminTab: "Admin Portal",
    languageSelect: "Language",
    inputPlaceholder: "Ask about government schemes, eligibility, or documents...",
    send: "Send",
    listening: "Listening...",
    stop: "Stop",
    verifiedSource: "Verified Government Source",
    checkEligibility: "Check Eligibility",
    viewSource: "View Official Source",
    listenAnswer: "Listen Answer",
    clearChat: "Clear Chat",
    farmerQuick: "🌾 Farmer Schemes",
    studentQuick: "🎓 Student Loans",
    womenQuick: "👩 Women Welfare",
    healthQuick: "🏥 Health (PM-JAY)",
    matched: "POTENTIALLY ELIGIBLE",
    notMatched: "CRITERIA NOT MATCHED",
    unknown: "INSUFFICIENT DATA",
    adminIngest: "Ingest Official Website URL",
    approve: "Approve & Publish to RAG",
    reject: "Reject Source",
    refresh: "Refresh & Hash Check"
  },
  kn: {
    title: "ಸೇವಾAI",
    subtitle: "ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಮತ್ತು ನಾಗರಿಕ ಸೇವೆಗಳಿಗಾಗಿ ಬಹುಭಾಷಾ AI ಸಹಾಯಕ",
    chatTab: "ಚಾಟ್ ಕೊಪೈಲಟ್",
    schemesTab: "ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಿ",
    eligibilityTab: "ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ",
    documentsTab: "ಅಗತ್ಯ ದಾಖಲೆಗಳು",
    nearbyTab: "ಸಮೀಪದ ಸೇವಾ ಕೇಂದ್ರಗಳು",
    adminTab: "ಅಡ್ಮಿನ್ ಪೋರ್ಟಲ್",
    languageSelect: "ಭಾಷೆ",
    inputPlaceholder: "ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು, ಅರ್ಹತೆ ಅಥವಾ ದಾಖಲೆಗಳ ಬಗ್ಗೆ ಕೇಳಿ...",
    send: "ಕಳುಹಿಸಿ",
    listening: "ಆಲಿಸಲಾಗುತ್ತಿದೆ...",
    stop: "ನಿಲ್ಲಿಸಿ",
    verifiedSource: "ಸತ್ಯಾಪಿತ ಸರ್ಕಾರಿ ಮೂಲ",
    checkEligibility: "ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ",
    viewSource: "ಅಧಿಕೃತ ಮೂಲ ವೀಕ್ಷಿಸಿ",
    listenAnswer: "ಉತ್ತರ ಆಲಿಸಿ",
    clearChat: "ಚಾಟ್ ಅಳಿಸಿ",
    farmerQuick: "🌾 ರೈತರ ಯೋಜನೆಗಳು",
    studentQuick: "🎓 ವಿದ್ಯಾರ್ಥಿ ಸಾಲಗಳು",
    womenQuick: "👩 ಮಹಿಳಾ ಕಲ್ಯಾಣ",
    healthQuick: "🏥 ಆರೋಗ್ಯ ರಕ್ಷಣೆ",
    matched: "ಸಂಭಾವ್ಯ ಅರ್ಹರು",
    notMatched: "ಅರ್ಹತೆಯ ನಿಯಮಗಳು ಹೊಂದಿಕೆಯಾಗಿಲ್ಲ",
    unknown: "ಅಪೂರ್ಣ ಮಾಹಿತಿ",
    adminIngest: "ಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್ URL ಸೇರಿಸಿ",
    approve: "ಅನುಮೋದಿಸಿ ಮತ್ತು ಪ್ರಕಟಿಸಿ",
    reject: "ತಿರಸ್ಕರಿಸಿ",
    refresh: "ಪುನಃ ಸಕ್ರಿಯಗೊಳಿಸಿ"
  },
  hi: {
    title: "सेवाAI",
    subtitle: "सरकारी योजनाओं और नागरिक सेवाओं के लिए बहुभाषी AI सहायक",
    chatTab: "चैट सहायक",
    schemesTab: "योजनाएं खोजें",
    eligibilityTab: "पात्रता जांचें",
    documentsTab: "आवश्यक दस्तावेज",
    nearbyTab: "निकटतम सेवा केंद्र",
    adminTab: "एडमिन पोर्टल",
    languageSelect: "भाषा",
    inputPlaceholder: "सरकारी योजनाओं, पात्रता या दस्तावेजों के बारे में पूछें...",
    send: "भेजें",
    listening: "सुन रहा है...",
    stop: "रोकें",
    verifiedSource: "सत्यापित सरकारी स्रोत",
    checkEligibility: "पात्रता जांचें",
    viewSource: "आधिकारिक स्रोत देखें",
    listenAnswer: "उत्तर सुनें",
    clearChat: "चैट साफ करें",
    farmerQuick: "🌾 किसान योजनाएं",
    studentQuick: "🎓 छात्र शिक्षा ऋण",
    womenQuick: "👩 महिला कल्याण",
    healthQuick: "🏥 स्वास्थ्य बीमा",
    matched: "संभावित रूप से पात्र",
    notMatched: "पात्रता मानदंड मेल नहीं खाते",
    unknown: "अपूर्ण जानकारी",
    adminIngest: "आधिकारिक वेबसाइट URL जोड़ें",
    approve: "स्वीकृत करें और प्रकाशित करें",
    reject: "अस्वीकार करें",
    refresh: "ताज़ा करें"
  },
  ta: {
    title: "சேவாAI",
    subtitle: "அரசு திட்டங்கள் மற்றும் குடிமக்கள் சேவைகளுக்கான பன்மொழி AI உதவியாளர்",
    chatTab: "சாட் உதவியாளர்",
    schemesTab: "திட்டங்களை தேடுக",
    eligibilityTab: "தகுதியை சரிபார்க்கவும்",
    documentsTab: "தேவையான ஆவணங்கள்",
    nearbyTab: "அருகிலுள்ள சேவை மையங்கள்",
    adminTab: "நிர்வாகி போர்ட்டல்",
    languageSelect: "மொழி",
    inputPlaceholder: "அரசு திட்டங்கள், தகுதி அல்லது ஆவணங்கள் பற்றி கேட்கவும்...",
    send: "அனுப்பு",
    listening: "கேட்கிறது...",
    stop: "நிறுத்து",
    verifiedSource: "சரிபார்க்கப்பட்ட அரசு ஆதாரம்",
    checkEligibility: "தகுதியை சரிபார்க்கவும்",
    viewSource: "அதிகாரப்பூர்வ ஆதாரத்தை காண்க",
    listenAnswer: "பதிலைக் கேளுங்கள்",
    clearChat: "அரட்டையை அழிக்கவும்",
    farmerQuick: "🌾 விவசாயி திட்டங்கள்",
    studentQuick: "🎓 மாணவர் கடன்கள்",
    womenQuick: "👩 மகளிர் நலன்",
    healthQuick: "🏥 சுகாதார காப்பீடு",
    matched: "சாத்தியமான தகுதியுடையவர்",
    notMatched: "தகுதி நிபந்தனை பொருந்தவில்லை",
    unknown: "முழுமையற்ற தகவல்",
    adminIngest: "அதிகாரப்பூர்வ இணையதள முகவரியை சேர்க்கவும்",
    approve: "ஒப்புதல் அளித்து வெளியிடவும்",
    reject: "நிராகரி",
    refresh: "புதுப்பி"
  }
};

export const LanguageProvider = ({ children }) => {
  const [language, setLanguage] = useState('en');

  const t = (key) => {
    const langDict = UI_TRANSLATIONS[language] || UI_TRANSLATIONS['en'];
    return langDict[key] || UI_TRANSLATIONS['en'][key] || key;
  };

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t }}>
      {children}
    </LanguageContext.Provider>
  );
};

export const useLanguage = () => useContext(LanguageContext);
