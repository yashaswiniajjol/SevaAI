import React, { useState } from 'react';
import { ShieldCheck, ExternalLink, CheckCircle, ChevronDown, ChevronUp, Volume2 } from 'lucide-react';
import { requestTTSAudio } from '../services/api';
import { UI_TRANSLATIONS } from '../services/translations';

function conciseText(text, limit = 220) {
  if (!text) return '';
  const cleaned = String(text).trim();
  if (cleaned.length <= limit) return cleaned;
  return `${cleaned.slice(0, limit).trim()}…`;
}

export default function SchemeCard({ scheme, onCheckEligibility, language }) {
  const [expanded, setExpanded] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [audioObj, setAudioObj] = useState(null);
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const translationWarnings = Array.isArray(scheme.translation_warnings)
    ? [...new Set(scheme.translation_warnings.filter((warning) => typeof warning === 'string' && warning.trim()))]
    : [];
  const rawDocuments = scheme.documents;
  const documentEntries = Array.isArray(rawDocuments)
    ? rawDocuments
    : typeof rawDocuments === 'string' ? [rawDocuments] : [];
  const listedDocuments = documentEntries.filter((doc) => typeof doc === 'string' && doc.trim());
  const hasInvalidDocumentEntries = (
    (Array.isArray(rawDocuments) && rawDocuments.some((doc) => typeof doc !== 'string'))
    || (rawDocuments !== undefined && rawDocuments !== null && !Array.isArray(rawDocuments) && typeof rawDocuments !== 'string')
  );

  const description = conciseText(scheme.description, 240);
  const benefits = scheme.benefits && scheme.benefits !== scheme.description
    ? conciseText(scheme.benefits, 180)
    : '';

  const handleListenScheme = async () => {
    if (isPlaying && audioObj) {
      audioObj.pause();
      setIsPlaying(false);
      return;
    }

    const summaryText = [scheme.name, description].filter(Boolean).join('. ');
    try {
      const data = await requestTTSAudio(summaryText, language);
      if (data && data.audio_base64) {
        const audio = new Audio(data.audio_base64);
        audio.onended = () => setIsPlaying(false);
        setAudioObj(audio);
        audio.play();
        setIsPlaying(true);
      }
    } catch (e) {
      console.error('TTS error:', e);
    }
  };

  return (
    <div className="scheme-card">
      <div className="scheme-card-header">
        <div className="scheme-category-badge">{scheme.category}</div>
        {scheme.verification_status === 'approved' && (
          <div className="verification-badge">
            <ShieldCheck size={14} /> {t.verifiedSource}
          </div>
        )}
      </div>

      <h3 className="scheme-title">{scheme.name}</h3>
      <div className="scheme-dept">{scheme.department}</div>
      {scheme.source_domain && (
        <div className="scheme-source-line">{scheme.source_domain}</div>
      )}

      {description && <p className="scheme-desc">{description}</p>}

      {benefits && (
        <div className="scheme-quick-info">
          <div className="info-block">{benefits}</div>
        </div>
      )}

      {translationWarnings.length > 0 && (
        <div className="translation-warning" role="status" aria-live="polite">
          {translationWarnings.join(' ') || t.translationWarning}
        </div>
      )}

      {expanded && (
        <div className="scheme-expanded-details">
          {scheme.eligibility && (
            <div className="detail-section">
              <h4>{t.checkEligibilityBtn}</h4>
              <p>{scheme.eligibility}</p>
            </div>
          )}

          {(listedDocuments.length > 0 || hasInvalidDocumentEntries) && (
            <div className="detail-section">
              <h4>{t.mandatoryDocsLabel}</h4>
              <ul>
                {[...new Set(listedDocuments)].map((doc, i) => <li key={i}>{doc}</li>)}
              </ul>
              {listedDocuments.length === 0 && <p>{t.noDocumentsAvailable}</p>}
              {hasInvalidDocumentEntries && <p>{t.invalidDocumentEntries}</p>}
              <p>{t.documentsListedNote}</p>
            </div>
          )}

          {scheme.application_steps && (
            <div className="detail-section">
              <h4>{t.procedureOverviewLabel}</h4>
              <p className="steps-text">{scheme.application_steps}</p>
            </div>
          )}
        </div>
      )}

      <div className="scheme-card-actions">
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="btn-secondary"
        >
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          <span>{expanded ? t.lessDetails : t.viewDetails}</span>
        </button>

        {onCheckEligibility && (
          <button
            type="button"
            onClick={() => onCheckEligibility(scheme)}
            className="btn-primary"
          >
            <CheckCircle size={16} />
            <span>{t.checkEligibilityBtn}</span>
          </button>
        )}

        <button
          type="button"
          onClick={handleListenScheme}
          className="btn-audio"
          title={t.listenAnswer}
        >
          <Volume2 size={16} />
          <span>{isPlaying ? t.stopAnswer : t.listenAnswer}</span>
        </button>

        {scheme.official_source_url && (
          <a
            href={scheme.official_source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-link"
          >
            <ExternalLink size={16} />
            <span>{t.viewOfficialSource}</span>
          </a>
        )}
      </div>
    </div>
  );
}
