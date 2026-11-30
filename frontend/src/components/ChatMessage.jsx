import React, { useState, useRef } from 'react';
import { Volume2, VolumeX, ShieldCheck, User, Bot, Info, ExternalLink, Loader2 } from 'lucide-react';
import SourceCard from './SourceCard';
import { UI_TRANSLATIONS } from '../services/translations';
import { requestTTSAudio } from '../services/api';

function renderInline(text) {
  if (!text) return '';
  const parts = [];
  const regex = /(\*\*.*?\*\*|\[.*?\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<]+)/g;
  let match;
  let lastIndex = 0;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.substring(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith('**') && token.endsWith('**')) {
      parts.push(<strong key={match.index}>{token.slice(2, -2)}</strong>);
    } else if (token.startsWith('[') && token.includes('](')) {
      const linkMatch = token.match(/\[(.*?)\]\((https?:\/\/[^\s)]+)\)/);
      if (linkMatch) {
        parts.push(
          <a key={match.index} href={linkMatch[2]} target="_blank" rel="noopener noreferrer" className="chat-inline-link">
            {linkMatch[1]} <ExternalLink size={12} className="inline-icon" />
          </a>
        );
      } else {
        parts.push(token);
      }
    } else if (token.startsWith('http')) {
      parts.push(
        <a key={match.index} href={token} target="_blank" rel="noopener noreferrer" className="chat-inline-link">
          {token} <ExternalLink size={12} className="inline-icon" />
        </a>
      );
    }
    lastIndex = regex.lastIndex;
  }
  if (lastIndex < text.length) {
    parts.push(text.substring(lastIndex));
  }
  return parts.length > 0 ? parts : text;
}

function FormattedMarkdown({ text }) {
  if (!text) return null;
  const lines = text.split('\n');
  const elements = [];
  let currentList = [];

  const flushList = () => {
    if (currentList.length > 0) {
      elements.push(
        <ul key={`ul-${elements.length}`} className="chat-bullet-list">
          {currentList.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>
      );
      currentList = [];
    }
  };

  lines.forEach((line, index) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      return;
    }

    if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      currentList.push(trimmed.slice(2));
    } else if (/^\d+\.\s/.test(trimmed)) {
      flushList();
      elements.push(
        <div key={index} className="chat-numbered-item">
          {renderInline(trimmed)}
        </div>
      );
    } else if (trimmed.startsWith('### ')) {
      flushList();
      elements.push(<h5 key={index} className="chat-h5">{renderInline(trimmed.slice(4))}</h5>);
    } else if (trimmed.startsWith('## ')) {
      flushList();
      elements.push(<h4 key={index} className="chat-h4">{renderInline(trimmed.slice(3))}</h4>);
    } else {
      flushList();
      elements.push(
        <p key={index} className="chat-paragraph">
          {renderInline(trimmed)}
        </p>
      );
    }
  });

  flushList();
  return <div className="chat-formatted-body">{elements}</div>;
}

export default function ChatMessage({ message, language, onRetry }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const isUser = message.sender === 'user';
  const [isPlaying, setIsPlaying] = useState(false);
  const [isLoadingAudio, setIsLoadingAudio] = useState(false);
  const audioRef = useRef(null);
  const hasOfficialSources = !isUser && Array.isArray(message.sources) && message.sources.length > 0;
  const translationWarnings = Array.isArray(message.translation_warnings)
    ? [...new Set(message.translation_warnings.filter((warning) => typeof warning === 'string' && warning.trim()))]
    : [];

  const handleToggleAudio = async () => {
    if (isPlaying) {
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      }
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
      setIsPlaying(false);
      return;
    }

    // 1. If audio_base64 is already cached on audioRef or present in message
    if (audioRef.current) {
      audioRef.current.currentTime = 0;
      audioRef.current.play().then(() => setIsPlaying(true)).catch(() => setIsPlaying(false));
      return;
    }

    if (message.audio_base64) {
      const audio = new Audio(message.audio_base64);
      audio.onended = () => setIsPlaying(false);
      audio.onerror = () => setIsPlaying(false);
      audioRef.current = audio;
      audio.play().then(() => setIsPlaying(true)).catch(() => setIsPlaying(false));
      return;
    }

    // 2. Check browser SpeechSynthesis voice support
    const targetLangCode = language;
    let hasBrowserVoice = false;
    let matchingVoice = null;

    if ('speechSynthesis' in window) {
      const voices = window.speechSynthesis.getVoices();
      matchingVoice = voices.find(v => v.lang && v.lang.toLowerCase().replace('_', '-').startsWith(targetLangCode));
      // For Indic languages (Kannada, Tamil, Hindi), require an actual native voice
      // Never allow an English voice to speak Kannada or Tamil with English phonetics
      if (matchingVoice) {
        hasBrowserVoice = true;
      }
    }

    if (hasBrowserVoice && matchingVoice) {
      const cleanSpeakText = message.text.replace(/[*#`]/g, '').trim();
      const utterance = new SpeechSynthesisUtterance(cleanSpeakText);
      utterance.voice = matchingVoice;
      utterance.lang = matchingVoice.lang;
      utterance.onend = () => setIsPlaying(false);
      utterance.onerror = () => setIsPlaying(false);
      window.speechSynthesis.speak(utterance);
      setIsPlaying(true);
      return;
    }

    // 3. If no authentic browser voice exists (e.g. Kannada on Windows), request backend gTTS audio
    try {
      setIsLoadingAudio(true);
      const res = await requestTTSAudio(message.text, language);
      setIsLoadingAudio(false);
      if (res && res.audio_base64) {
        const audio = new Audio(res.audio_base64);
        audio.onended = () => setIsPlaying(false);
        audio.onerror = () => setIsPlaying(false);
        audioRef.current = audio;
        audio.play().then(() => setIsPlaying(true)).catch(() => setIsPlaying(false));
      }
    } catch (err) {
      console.warn('[TTS] Failed to retrieve server-side voice audio:', err);
      setIsLoadingAudio(false);
      setIsPlaying(false);
    }
  };

  return (
    <div className={`chat-message-row ${isUser ? 'user-row' : 'bot-row'}`}>
      <div className={`avatar ${isUser ? 'user-avatar' : 'bot-avatar'}`} aria-hidden="true">
        {isUser ? <User size={18} /> : <Bot size={20} />}
      </div>

      <div className="message-bubble-wrapper">
        <div className={`message-bubble ${isUser ? 'user-bubble' : 'bot-bubble'}`}>
          <div className="message-header">
            <span className="sender-name">{isUser ? t.citizenLabel : t.assistantLabel}</span>
            {hasOfficialSources && (
              <span className="badge-verified-sm">
                <ShieldCheck size={12} /> {t.groundedBadge}
              </span>
            )}
          </div>

          <div className="message-content">
            {isUser ? (
              <p className="user-message-text">{message.text}</p>
            ) : (
              <FormattedMarkdown text={message.text} />
            )}
          </div>

          {!isUser && translationWarnings.length > 0 && (
            <div className="translation-warning" role="status" aria-live="polite">
              <Info size={15} aria-hidden="true" />
              <span>{translationWarnings.join(' ') || t.translationWarning}</span>
            </div>
          )}

          {!isUser && message.eligibility_result && (
            <div className="eligibility-summary-box">
              <div className="elig-title">
                <Info size={16} /> {t.checkEligibilityBtn}
              </div>
              {message.eligibility_result.matched_criteria?.length > 0 && (
                <div className="elig-section matched">
                  <strong>✓ {t.matchedCriteria}:</strong>
                  <ul>
                    {message.eligibility_result.matched_criteria.map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}
              {message.eligibility_result.unmatched_criteria?.length > 0 && (
                <div className="elig-section unmatched">
                  <strong>✗ {t.unmatchedCriteria}:</strong>
                  <ul>
                    {message.eligibility_result.unmatched_criteria.map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}
              {message.eligibility_result.missing_criteria?.length > 0 && (
                <div className="elig-section missing">
                  <strong>❓ {t.missingCriteria}:</strong>
                  <ul>
                    {message.eligibility_result.missing_criteria.map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {!isUser && (
            <div className="message-footer">
              <button
                type="button"
                onClick={handleToggleAudio}
                disabled={isLoadingAudio}
                className={`audio-play-btn ${isPlaying ? 'playing' : ''} ${isLoadingAudio ? 'loading' : ''}`}
                aria-label={isPlaying ? t.stopAnswer : t.listenAnswer}
              >
                {isLoadingAudio ? <Loader2 size={16} className="spin" /> : isPlaying ? <VolumeX size={16} /> : <Volume2 size={16} />}
                <span>{isLoadingAudio ? (t.audioLoading || 'Loading voice...') : isPlaying ? t.stopAnswer : t.listenAnswer}</span>
              </button>
              {message.isError && onRetry && (
                <button type="button" className="retry-btn" onClick={onRetry}>
                  {t.retry}
                </button>
              )}
            </div>
          )}
        </div>

        {hasOfficialSources && (
          <div className="sources-citation-group">
            {message.sources.map((src, i) => (
              <SourceCard key={i} source={src} language={language} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
