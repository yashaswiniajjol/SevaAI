
import React, { useState, useEffect } from 'react';
import {
  CheckCircle2,
  AlertCircle,
  HelpCircle,
  Check,
  X,
  ShieldAlert,
} from 'lucide-react';

import { checkEligibility, fetchSchemes } from '../services/api';
import { UI_TRANSLATIONS } from '../services/translations';

const EXTRA_TRANSLATIONS = {
  en: {
    farmer: 'Farmer',
    student: 'Student',
    artisan: 'Artisan / Self-Employed',
    salaried: 'Salaried Employee',
    unemployed: 'Unemployed / Other',
    karnataka: 'Karnataka',
    tamilNadu: 'Tamil Nadu',
    delhi: 'Delhi',
    maharashtra: 'Maharashtra',
    uttarPradesh: 'Uttar Pradesh',
    otherState: 'Other State',
    female: 'Female',
    male: 'Male',
    other: 'Other',
    general: 'General / Unreserved',
    obc: 'OBC',
    sc: 'SC',
    st: 'ST',
    ews: 'EWS',
    noTax: 'No (Non-Taxpayer)',
    yesTax: 'Yes (Income Tax Filer)',
    selectOption: '-- Select --',
    yes: 'Yes',
    no: 'No',
    landOwnershipLabel: 'Do you own cultivable land?',
    notifiedCropLabel: 'Is your crop notified for this scheme?',
    educationStatusLabel: 'Education Status:',
    familyHeadLabel: 'Are you listed as the head of your family?',
    higher_education: 'Higher Education',
    college: 'College',
    evaluating: 'Checking eligibility...',
    evaluatingAgainst: 'Checking scheme:',
    matchedTitle: 'Potentially Eligible',
    matchedText: 'Potentially eligible based on the supplied information.',
    notMatchedTitle: 'Not Eligible',
    notMatchedText: 'Not eligible based on a specific verified criterion.',
    unknownTitle: 'Insufficient Information',
    unknownText: 'Insufficient information to determine eligibility.',
    officialNotice: 'Official Notice:',
    disclaimer: 'Final eligibility and benefit approval decisions are made solely by the relevant government authority.',
    fillProfile: 'Complete the profile and select the button to check eligibility.',
    loadError: 'Could not load schemes. Please try again.',
    checkError: 'Could not check eligibility. Please try again.',
    noSchemes: 'No approved schemes are available.',
  },
  kn: {
    farmer: 'ರೈತರು',
    student: 'ವಿದ್ಯಾರ್ಥಿ',
    artisan: 'ಕುಶಲಕರ್ಮಿ / ಸ್ವಯಂ ಉದ್ಯೋಗಿ',
    salaried: 'ವೇತನ ಪಡೆಯುವ ಉದ್ಯೋಗಿ',
    unemployed: 'ನಿರುದ್ಯೋಗಿ / ಇತರೆ',
    karnataka: 'ಕರ್ನಾಟಕ',
    tamilNadu: 'ತಮಿಳುನಾಡು',
    delhi: 'ದೆಹಲಿ',
    maharashtra: 'ಮಹಾರಾಷ್ಟ್ರ',
    uttarPradesh: 'ಉತ್ತರ ಪ್ರದೇಶ',
    otherState: 'ಇತರೆ ರಾಜ್ಯ',
    female: 'ಮಹಿಳೆ',
    male: 'ಪುರುಷ',
    other: 'ಇತರೆ',
    general: 'ಸಾಮಾನ್ಯ ವರ್ಗ',
    obc: 'OBC',
    sc: 'SC',
    st: 'ST',
    ews: 'EWS',
    noTax: 'ಇಲ್ಲ (ತೆರಿಗೆದಾರರಲ್ಲ)',
    yesTax: 'ಹೌದು (ಆದಾಯ ತೆರಿಗೆ ಸಲ್ಲಿಸುವವರು)',
    selectOption: '-- ಆಯ್ಕೆಮಾಡಿ --',
    yes: 'ಹೌದು',
    no: 'ಇಲ್ಲ',
    landOwnershipLabel: 'ನಿಮ್ಮ ಸ್ವಂತದಲ್ಲಿ ಕೃಷಿಯೋಗ್ಯ ಭೂಮಿ ಇದೆಯೇ?',
    notifiedCropLabel: 'ನಿಮ್ಮ ಬೆಳೆ ಈ ಯೋಜನೆಗೆ ಅಧಿಸೂಚಿತವಾಗಿದೆಯೇ?',
    educationStatusLabel: 'ಶಿಕ್ಷಣದ ಸ್ಥಿತಿ:',
    familyHeadLabel: 'ನಿಮ್ಮನ್ನು ಕುಟುಂಬದ ಮುಖ್ಯಸ್ಥರಾಗಿ ದಾಖಲಿಸಲಾಗಿದೆಯೇ?',
    higher_education: 'ಉನ್ನತ ಶಿಕ್ಷಣ',
    college: 'ಕಾಲೇಜು',
    evaluating: 'ಅರ್ಹತೆಯನ್ನು ಪರಿಶೀಲಿಸಲಾಗುತ್ತಿದೆ...',
    evaluatingAgainst: 'ಪರಿಶೀಲಿಸುತ್ತಿರುವ ಯೋಜನೆ:',
    matchedTitle: 'ಅರ್ಹರಾಗಿರಬಹುದು',
    matchedText: 'ನೀಡಿದ ಮಾಹಿತಿಯ ಆಧಾರದ ಮೇಲೆ ಪ್ರಾಯಶಃ ಅರ್ಹರಾಗಿದ್ದೀರಿ.',
    notMatchedTitle: 'ಅರ್ಹರಾಗಿಲ್ಲ',
    notMatchedText: 'ನಿರ್ದಿಷ್ಟ ಪರಿಶೀಲಿಸಿದ ನಿಯಮದ ಪ್ರಕಾರ ಅರ್ಹರಾಗಿಲ್ಲ.',
    unknownTitle: 'ಮಾಹಿತಿ ಸಾಕಾಗಿಲ್ಲ',
    unknownText: 'ಅರ್ಹತೆಯನ್ನು ನಿರ್ಧರಿಸಲು ಮಾಹಿತಿ ಸಾಕಾಗಿಲ್ಲ.',
    officialNotice: 'ಅಧಿಕೃತ ಸೂಚನೆ:',
    disclaimer: 'ಅಂತಿಮ ಅರ್ಹತೆ ಮತ್ತು ಅನುಮೋದನೆಯನ್ನು ಸಂಬಂಧಪಟ್ಟ ಸರ್ಕಾರಿ ಇಲಾಖೆಯು ಮಾತ್ರ ನಿರ್ಧರಿಸುತ್ತದೆ.',
    fillProfile: 'ವಿವರಗಳನ್ನು ಭರ್ತಿ ಮಾಡಿ ಅರ್ಹತೆಯನ್ನು ಪರಿಶೀಲಿಸಿ.',
    loadError: 'ಯೋಜನೆಗಳನ್ನು ಲೋಡ್ ಮಾಡಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
    checkError: 'ಅರ್ಹತೆಯನ್ನು ಪರಿಶೀಲಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
    noSchemes: 'ಅನುಮೋದಿತ ಯೋಜನೆಗಳು ಲಭ್ಯವಿಲ್ಲ.',
  },
  hi: {
    farmer: 'किसान',
    student: 'विद्यार्थी',
    artisan: 'कारीगर / स्वरोज़गार',
    salaried: 'वेतनभोगी कर्मचारी',
    unemployed: 'बेरोज़गार / अन्य',
    karnataka: 'कर्नाटक',
    tamilNadu: 'तमिलनाडु',
    delhi: 'दिल्ली',
    maharashtra: 'महाराष्ट्र',
    uttarPradesh: 'उत्तर प्रदेश',
    otherState: 'अन्य राज्य',
    female: 'महिला',
    male: 'पुरुष',
    other: 'अन्य',
    general: 'सामान्य वर्ग',
    obc: 'OBC',
    sc: 'SC',
    st: 'ST',
    ews: 'EWS',
    noTax: 'नहीं (करदाता नहीं)',
    yesTax: 'हाँ (आयकर दाखिल करते हैं)',
    selectOption: '-- चुनें --',
    yes: 'हाँ',
    no: 'नहीं',
    landOwnershipLabel: 'क्या आपके पास कृषि योग्य भूमि है?',
    notifiedCropLabel: 'क्या आपकी फसल इस योजना के लिए अधिसूचित है?',
    educationStatusLabel: 'शिक्षा की स्थिति:',
    familyHeadLabel: 'क्या आप परिवार के मुखिया के रूप में दर्ज हैं?',
    higher_education: 'उच्च शिक्षा',
    college: 'कॉलेज',
    evaluating: 'पात्रता जाँची जा रही है...',
    evaluatingAgainst: 'योजना की जाँच:',
    matchedTitle: 'संभावित रूप से पात्र',
    matchedText: 'दी गई जानकारी के आधार पर संभावित रूप से पात्र हैं।',
    notMatchedTitle: 'पात्र नहीं हैं',
    notMatchedText: 'एक विशिष्ट सत्यापित मानदंड के आधार पर पात्र नहीं हैं।',
    unknownTitle: 'अपर्याप्त जानकारी',
    unknownText: 'पात्रता निर्धारित करने के लिए अपर्याप्त जानकारी है।',
    officialNotice: 'आधिकारिक सूचना:',
    disclaimer: 'अंतिम पात्रता और अनुमोदन का निर्णय केवल संबंधित सरकारी प्राधिकारी द्वारा किया जाता है।',
    fillProfile: 'जानकारी भरें और पात्रता जाँचने के लिए बटन दबाएँ।',
    loadError: 'योजनाएँ लोड नहीं हो सकीं। कृपया फिर प्रयास करें।',
    checkError: 'पात्रता जाँची नहीं जा सकी। कृपया फिर प्रयास करें।',
    noSchemes: 'कोई अनुमोदित योजना उपलब्ध नहीं है।',
  },
  ta: {
    farmer: 'விவசாயி',
    student: 'மாணவர்',
    artisan: 'கைவினைஞர் / சுயதொழில் செய்பவர்',
    salaried: 'சம்பளம் பெறும் பணியாளர்',
    unemployed: 'வேலையில்லாதவர் / மற்றவை',
    karnataka: 'கர்நாடகா',
    tamilNadu: 'தமிழ்நாடு',
    delhi: 'டெல்லி',
    maharashtra: 'மகாராஷ்டிரா',
    uttarPradesh: 'உத்தரப் பிரதேசம்',
    otherState: 'மற்ற மாநிலம்',
    female: 'பெண்',
    male: 'ஆண்',
    other: 'மற்றவை',
    general: 'பொதுப் பிரிவு',
    obc: 'OBC',
    sc: 'SC',
    st: 'ST',
    ews: 'EWS',
    noTax: 'இல்லை (வரி செலுத்தாதவர்)',
    yesTax: 'ஆம் (வருமான வரி தாக்கல் செய்பவர்)',
    selectOption: '-- தேர்ந்தெடுக்கவும் --',
    yes: 'ஆம்',
    no: 'இல்லை',
    landOwnershipLabel: 'உங்களுக்குச் சொந்தமாக பயிரிடக்கூடிய நிலம் உள்ளதா?',
    notifiedCropLabel: 'உங்கள் பயிர் இந்தத் திட்டத்திற்காக அறிவிக்கப்பட்டதா?',
    educationStatusLabel: 'கல்வி நிலை:',
    familyHeadLabel: 'குடும்பத் தலைவராக நீங்கள் பதிவு செய்யப்பட்டுள்ளீர்களா?',
    higher_education: 'உயர்கல்வி',
    college: 'கல்லூரி',
    evaluating: 'தகுதி சரிபார்க்கப்படுகிறது...',
    evaluatingAgainst: 'சரிபார்க்கப்படும் திட்டம்:',
    matchedTitle: 'சாத்தியமான தகுதியுடையவர்',
    matchedText: 'வழங்கப்பட்ட தகவலின் அடிப்படையில் சாத்தியமான தகுதியுடையவர்.',
    notMatchedTitle: 'தகுதியற்றவர்',
    notMatchedText: 'குறிப்பிட்ட சரிபார்க்கப்பட்ட நிபந்தனையின் அடிப்படையில் தகுதியற்றவர்.',
    unknownTitle: 'போதுமான தகவல் இல்லை',
    unknownText: 'தகுதியைத் தீர்மானிக்க போதுமான தகவல் இல்லை.',
    officialNotice: 'அதிகாரப்பூர்வ அறிவிப்பு:',
    disclaimer: 'இறுதித் தகுதி மற்றும் ஒப்புதல் முடிவுகளை சம்பந்தப்பட்ட அரசு அதிகாரி மட்டுமே எடுப்பார்.',
    fillProfile: 'விவரங்களை நிரப்பி தகுதியைச் சரிபார்க்கவும்.',
    loadError: 'திட்டங்களை ஏற்ற முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',
    checkError: 'தகுதியைச் சரிபார்க்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',
    noSchemes: 'அங்கீகரிக்கப்பட்ட திட்டங்கள் எதுவும் கிடைக்கவில்லை.',
  },
};

export default function Eligibility({ language, preselectedScheme }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const x = EXTRA_TRANSLATIONS[language] || { ...EXTRA_TRANSLATIONS.en, ...t };

  const [schemes, setSchemes] = useState([]);
  const [selectedSchemeId, setSelectedSchemeId] = useState(
    preselectedScheme?.id || 1
  );
  const [userProfile, setUserProfile] = useState({
    occupation: null,
    has_land: null,
    land_holding_hectares: null,
    income: null,
    state: null,
    age: null,
    gender: null,
    category: null,
    is_taxpayer: null,
    must_be_head_of_family: null,
    has_notified_crop: null,
    education_status: null,
  });
  const [evaluationResult, setEvaluationResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [schemesLoading, setSchemesLoading] = useState(true);

  const loadSchemesData = async () => {
    setSchemesLoading(true);
    setError('');

    try {
      const data = await fetchSchemes({ status: 'approved', language });
      const safeData = Array.isArray(data) ? data : [];
      setSchemes(safeData);

      if (preselectedScheme) {
        setSelectedSchemeId(preselectedScheme.id);
      } else if (safeData.length > 0) {
        setSelectedSchemeId(safeData[0].id);
      }
    } catch (e) {
      console.error(e);
      setError(x.loadError);
    } finally {
      setSchemesLoading(false);
    }
  };

  useEffect(() => {
    loadSchemesData();
  }, [preselectedScheme, language]);

  const selectedSchemeObj = schemes.find(
    (s) => s.id === Number(selectedSchemeId)
  );
  const schemeRules = selectedSchemeObj?.eligibility_rules || {};
  const stateRules = [schemeRules.state, schemeRules.states_allowed].filter(
    (value) => value !== undefined && value !== null
  );
  const hasStateRestriction = stateRules.some((value) => {
    const values = Array.isArray(value) ? value : [value];
    return !values.some(
      (state) =>
        typeof state === 'string' &&
        ['all', 'all india'].includes(state.trim().toLowerCase())
    );
  });
  const requiresOccupation = schemeRules.occupation !== undefined;
  const requiresLandOwnership = schemeRules.land_holding_required === true;
  const requiresLandArea = schemeRules.max_land_holding_hectares !== undefined
    && schemeRules.max_land_holding_hectares !== null;
  const requiresIncome = schemeRules.max_family_income !== undefined
    || schemeRules.max_income !== undefined;
  const requiresNotifiedCrop = Boolean(schemeRules.notified_crop_required);
  const requiresEducation = schemeRules.education_status !== undefined;
  const requiresGender = schemeRules.gender !== undefined;
  const requiresFamilyHead = Boolean(schemeRules.must_be_head_of_family);
  const requiresAge = schemeRules.min_age !== undefined || schemeRules.max_age !== undefined;
  const requiresCategory = schemeRules.category_allowed !== undefined;
  const requiresTaxpayer = Boolean(
    schemeRules.is_taxpayer_excluded || schemeRules.disqualify_taxpayer
  );
  const educationStatuses = Array.isArray(schemeRules.education_status)
    ? schemeRules.education_status
    : [schemeRules.education_status];

  const handleFieldChange = (field, value) => {
    setUserProfile((prev) => ({ ...prev, [field]: value }));
    setEvaluationResult(null);
  };

  const handleNumberChange = (field, value) => {
    handleFieldChange(field, value === '' ? null : Number(value));
  };

  const handleCheck = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setEvaluationResult(null);

    try {
      const res = await checkEligibility({
        scheme_id: Number(selectedSchemeId),
        user_profile: userProfile,
        language,
      });

      setEvaluationResult(res);
    } catch (err) {
      console.error(err);
      setError(x.checkError);
    } finally {
      setLoading(false);
    }
  };

  const status = evaluationResult?.evaluation?.status;
  const translationWarnings = [
    ...(selectedSchemeObj?.translation_warnings || []),
    ...(evaluationResult?.translation_warnings || [])
  ].filter((warning, index, warnings) => (
    typeof warning === 'string' && warning.trim() && warnings.indexOf(warning) === index
  ));

  const statusContent = {
    MATCHED: {
      icon: <CheckCircle2 size={24} />,
      title: x.matchedTitle,
      message: x.matchedText,
    },
    NOT_MATCHED: {
      icon: <AlertCircle size={24} />,
      title: x.notMatchedTitle,
      message: x.notMatchedText,
    },
    UNKNOWN: {
      icon: <HelpCircle size={24} />,
      title: x.unknownTitle,
      message: x.unknownText,
    },
  };

  const resultContent = statusContent[status];

  const uniqueCriteria = (items) => {
    const seen = new Set();
    return (items || [])
      .map((item) => String(item).replace(/^\[[^\]]+\].*?:\s*/s, '').trim())
      .filter((item) => {
        if (!item || seen.has(item)) return false;
        seen.add(item);
        return true;
      });
  };

  const renderBooleanField = (field, label, required = true) => (
    <div className="form-group">
      <label>{label}</label>
      <select
        value={
          userProfile[field] === null
            ? ''
            : userProfile[field]
              ? 'true'
              : 'false'
        }
        onChange={(e) =>
          handleFieldChange(
            field,
            e.target.value === '' ? null : e.target.value === 'true'
          )
        }
        className="select-field"
        required={required}
      >
        <option value="">{x.selectOption}</option>
        <option value="true">{x.yes}</option>
        <option value="false">{x.no}</option>
      </select>
    </div>
  );

  const renderNumberField = (field, label, required, min = 0, step) => (
    <div className="form-group">
      <label>{label}</label>
      <input
        type="number"
        min={min}
        step={step}
        value={userProfile[field] ?? ''}
        onChange={(e) => handleNumberChange(field, e.target.value)}
        className="input-field"
        required={required}
      />
    </div>
  );

  return (
    <div className="page-container page-padded">
      <div className="page-header">
        <h2>{t.eligibilityPageHeader}</h2>
        <p>{t.eligibilityPageSub}</p>
      </div>

      {error && (
        <div className="disclaimer-note" role="alert" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
          <button type="button" onClick={loadSchemesData} className="btn-primary-sm" style={{ marginLeft: '12px' }}>
            {t.retry || 'Retry'}
          </button>
        </div>
      )}

      <div className="eligibility-grid-layout">
        <form onSubmit={handleCheck} className="profile-form-card">
          <h3>{t.step1Title}</h3>

          <div className="form-group">
            <label>{t.targetSchemeLabel}</label>
            <select
              value={selectedSchemeId}
              onChange={(e) => {
                setSelectedSchemeId(e.target.value);
                setEvaluationResult(null);
              }}
              className="select-field"
              disabled={schemesLoading || schemes.length === 0}
            >
              {schemes.map((scheme) => (
                <option key={scheme.id} value={scheme.id}>
                  {scheme.name} ({scheme.category})
                </option>
              ))}
            </select>
            {schemesLoading && <p>{x.evaluating}</p>}
            {!schemesLoading && schemes.length === 0 && (
              <p>{x.noSchemes}</p>
            )}
          </div>

          {requiresOccupation && (
            <div className="form-group">
              <label>{t.occupationLabel}</label>
              <select
                value={userProfile.occupation ?? ''}
                onChange={(e) =>
                  handleFieldChange(
                    'occupation',
                    e.target.value === '' ? null : e.target.value
                  )
                }
                className="select-field"
                required
              >
                <option value="">{x.selectOption}</option>
                <option value="farmer">{x.farmer}</option>
                <option value="student">{x.student}</option>
                <option value="artisan">{x.artisan}</option>
                <option value="salaried">{x.salaried}</option>
                <option value="unemployed">{x.unemployed}</option>
              </select>
            </div>
          )}

          {hasStateRestriction && (
            <div className="form-group">
              <label>{t.stateLabel}</label>
              <select
                value={userProfile.state ?? ''}
                onChange={(e) =>
                  handleFieldChange(
                    'state',
                    e.target.value === '' ? null : e.target.value
                  )
                }
                className="select-field"
                required
              >
                <option value="">{x.selectOption}</option>
                <option value="Karnataka">{x.karnataka}</option>
                <option value="Tamil Nadu">{x.tamilNadu}</option>
                <option value="Delhi">{x.delhi}</option>
                <option value="Maharashtra">{x.maharashtra}</option>
                <option value="Uttar Pradesh">{x.uttarPradesh}</option>
                <option value="All India">{x.otherState}</option>
              </select>
            </div>
          )}

          {requiresLandOwnership &&
            renderBooleanField('has_land', x.landOwnershipLabel)}
          {requiresLandArea &&
            (!requiresLandOwnership || userProfile.has_land !== false) &&
            renderNumberField(
              'land_holding_hectares',
              t.landLabel,
              !requiresLandOwnership || userProfile.has_land === true,
              0,
              0.1
            )}

          {requiresIncome &&
            renderNumberField('income', t.incomeLabel, true)}
          {requiresAge &&
            renderNumberField('age', t.ageLabel, true)}

          {requiresGender && (
            <div className="form-group">
              <label>{t.genderLabel}</label>
              <select
                value={userProfile.gender ?? ''}
                onChange={(e) =>
                  handleFieldChange(
                    'gender',
                    e.target.value === '' ? null : e.target.value
                  )
                }
                className="select-field"
                required
              >
                <option value="">{x.selectOption}</option>
                <option value="female">{x.female}</option>
                <option value="male">{x.male}</option>
                <option value="other">{x.other}</option>
              </select>
            </div>
          )}

          {requiresCategory && (
            <div className="form-group">
              <label>{t.categoryLabel}</label>
              <select
                value={userProfile.category ?? ''}
                onChange={(e) =>
                  handleFieldChange(
                    'category',
                    e.target.value === '' ? null : e.target.value
                  )
                }
                className="select-field"
                required
              >
                <option value="">{x.selectOption}</option>
                <option value="General">{x.general}</option>
                <option value="OBC">{x.obc}</option>
                <option value="SC">{x.sc}</option>
                <option value="ST">{x.st}</option>
                <option value="EWS">{x.ews}</option>
              </select>
            </div>
          )}

          {requiresTaxpayer &&
            renderBooleanField('is_taxpayer', t.taxpayerLabel)}
          {requiresFamilyHead &&
            renderBooleanField('must_be_head_of_family', x.familyHeadLabel)}
          {requiresNotifiedCrop &&
            renderBooleanField('has_notified_crop', x.notifiedCropLabel)}

          {requiresEducation && (
            <div className="form-group">
              <label>{x.educationStatusLabel}</label>
              <select
                value={userProfile.education_status ?? ''}
                onChange={(e) =>
                  handleFieldChange(
                    'education_status',
                    e.target.value === '' ? null : e.target.value
                  )
                }
                className="select-field"
                required
              >
                <option value="">{x.selectOption}</option>
                {educationStatuses
                  .filter((status) => typeof status === 'string')
                  .map((status) => (
                    <option key={status} value={status}>
                      {selectedSchemeObj?.eligibility_option_labels?.[status]
                        || x[status]
                        || status.replace(/_/g, ' ')}
                    </option>
                  ))}
                <option value="other">{x.other}</option>
              </select>
            </div>
          )}

          <button
            type="submit"
            disabled={loading || schemesLoading || schemes.length === 0}
            className="btn-primary full-width"
          >
            {loading ? x.evaluating : t.runEvaluationBtn}
          </button>
        </form>

        <div className="evaluation-result-card">
          <h3>{t.step2Title}</h3>

          {translationWarnings.length > 0 && (
              <div className="translation-warning" role="status" aria-live="polite">
                {translationWarnings.join(' ') || t.translationWarning}
              </div>
            )}

          {selectedSchemeObj && (
            <div className="scheme-rule-overview">
              <strong>{x.evaluatingAgainst}</strong>{' '}
              {selectedSchemeObj.name}
              <div className="narrative-elig">
                {selectedSchemeObj.eligibility}
              </div>
            </div>
          )}

          {resultContent && (
            <div className="result-details">
              <div
                className={`status-banner ${
                  status ? status.toLowerCase() : ''
                }`}
              >
                {resultContent.icon}
                <div>
                  <strong>{resultContent.title}</strong>
                  <p>{resultContent.message}</p>
                </div>
              </div>

              {uniqueCriteria(evaluationResult.evaluation.matched_criteria).length > 0 && (
                <div className="rule-list matched">
                  <h4>
                    <Check size={16} /> {t.matchedCriteria} (
                    {uniqueCriteria(evaluationResult.evaluation.matched_criteria).length})
                  </h4>
                  <ul>
                    {uniqueCriteria(evaluationResult.evaluation.matched_criteria).map(
                      (item, idx) => <li key={idx}>{item}</li>
                    )}
                  </ul>
                </div>
              )}

              {uniqueCriteria(evaluationResult.evaluation.unmatched_criteria).length > 0 && (
                <div className="rule-list unmatched">
                  <h4>
                    <X size={16} /> {t.unmatchedCriteria} (
                    {uniqueCriteria(evaluationResult.evaluation.unmatched_criteria).length})
                  </h4>
                  <ul>
                    {uniqueCriteria(evaluationResult.evaluation.unmatched_criteria).map(
                      (item, idx) => <li key={idx}>{item}</li>
                    )}
                  </ul>
                </div>
              )}

              {uniqueCriteria(evaluationResult.evaluation.missing_criteria).length > 0 && (
                <div className="rule-list missing">
                  <h4>
                    <HelpCircle size={16} /> {t.missingCriteria} (
                    {uniqueCriteria(evaluationResult.evaluation.missing_criteria).length})
                  </h4>
                  <ul>
                    {uniqueCriteria(evaluationResult.evaluation.missing_criteria).map(
                      (item, idx) => <li key={idx}>{item}</li>
                    )}
                  </ul>
                </div>
              )}

              <div className="disclaimer-note">
                <ShieldAlert size={16} />
                <span>
                  <strong>{x.officialNotice}</strong> {x.disclaimer}
                </span>
              </div>
            </div>
          )}

          {!evaluationResult && (
            <div className="empty-result-placeholder">
              <p>{x.fillProfile}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
