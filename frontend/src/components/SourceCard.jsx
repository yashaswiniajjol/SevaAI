import React from 'react';
import { ExternalLink, ShieldCheck, Clock, Info } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';

export default function SourceCard({ source, language }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const verificationStatus = typeof source.verification_status === 'string'
    ? source.verification_status.toLowerCase()
    : '';
  const isApproved = verificationStatus === 'approved';
  const sourceStatusLabel = isApproved
    ? t.verifiedSource
    : verificationStatus && verificationStatus !== 'unknown'
      ? t.schemeSourceNotApproved
      : t.schemeSourceStatusUnknown;
  const lastVerifiedAt = source.last_verified_at
    && !['n/a', 'verified'].includes(String(source.last_verified_at).trim().toLowerCase())
    ? source.last_verified_at
    : t.notAvailable;

  return (
    <div className="source-citation-card">
      <div className="source-header">
        <div className={`source-badge ${isApproved ? '' : 'source-badge-unverified'}`}>
          {isApproved
            ? <ShieldCheck size={14} className="icon-check" />
            : <Info size={14} aria-hidden="true" />}
          <span>{sourceStatusLabel}</span>
        </div>
        <span className="source-time">
          <Clock size={12} /> {lastVerifiedAt}
        </span>
      </div>

      <div className="source-body">
        <div className="source-name">{source.scheme_name}</div>
        <div className="source-dept">{source.department}</div>
      </div>

      {source.source_url && (
        <a
          href={source.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="source-link-btn"
        >
          <span>{t.viewOfficialSource}</span>
          <ExternalLink size={14} />
        </a>
      )}
    </div>
  );
}
