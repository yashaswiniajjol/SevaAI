import React, { useState } from 'react';
import { Send, Mic, MicOff, AlertCircle } from 'lucide-react';
import { getSpeechRecognition, getLangLocale, isSpeechRecognitionSupported } from '../services/speech';
import { UI_TRANSLATIONS } from '../services/translations';

export default function ChatInput({ onSendMessage, disabled, language }) {
  const [input, setInput] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [recognitionError, setRecognitionError] = useState('');
  const [fromVoice, setFromVoice] = useState(false);
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const voiceSupported = typeof window !== 'undefined' && isSpeechRecognitionSupported();

  const showError = (message) => {
    setRecognitionError(message);
    setTimeout(() => setRecognitionError(''), 5000);
  };

  const handleMicClick = () => {
    if (!voiceSupported) {
      showError(t.voiceNotSupported);
      return;
    }

    const recInstance = getSpeechRecognition();
    if (!recInstance) {
      showError(t.voiceNotSupported);
      return;
    }

    if (isListening) {
      try {
        recInstance.stop();
      } catch (e) {
        /* already stopped */
      }
      setIsListening(false);
      return;
    }

    try {
      recInstance.lang = getLangLocale(language);
      recInstance.interimResults = false;
      recInstance.maxAlternatives = 1;
      recInstance.continuous = false;

      recInstance.onstart = () => {
        setIsListening(true);
        setRecognitionError('');
      };

      recInstance.onresult = (event) => {
        const transcript = event.results?.[0]?.[0]?.transcript || '';
        if (transcript.trim()) {
          setInput(transcript.trim());
          setFromVoice(true);
        } else {
          showError(t.voiceEmpty);
        }
        setIsListening(false);
      };

      recInstance.onerror = (event) => {
        const code = event.error;
        if (code === 'not-allowed' || code === 'service-not-allowed') {
          showError(t.micPermission);
        } else if (code === 'no-speech' || code === 'audio-capture') {
          showError(t.voiceEmpty);
        } else {
          showError(t.voiceNotSupported);
        }
        setIsListening(false);
      };

      recInstance.onend = () => {
        setIsListening(false);
      };

      recInstance.start();
    } catch (e) {
      console.error(e);
      setIsListening(false);
      showError(t.voiceNotSupported);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || disabled) return;
    onSendMessage(input.trim());
    setInput('');
    setFromVoice(false);
  };

  return (
    <div className="input-container">
      {recognitionError && (
        <div className="mic-error-toast" role="alert">
          <AlertCircle size={14} /> {recognitionError}
        </div>
      )}
      {fromVoice && input && !recognitionError && (
        <div className="voice-review-hint">{t.reviewVoice}</div>
      )}

      <form onSubmit={handleSubmit} className="chat-input-form">
        <button
          type="button"
          onClick={handleMicClick}
          className={`mic-btn ${isListening ? 'listening' : ''}`}
          title={isListening ? t.stopListening : t.listenAnswer}
          aria-label={isListening ? t.stopListening : t.listenAnswer}
          disabled={disabled}
        >
          {isListening ? <MicOff size={20} /> : <Mic size={20} />}
        </button>

        <input
          type="text"
          value={input}
          onChange={(e) => {
            setInput(e.target.value);
            setFromVoice(false);
          }}
          placeholder={isListening ? t.listening : t.placeholderInput}
          disabled={disabled}
          className="chat-input-field"
          aria-label={t.placeholderInput}
          autoComplete="off"
        />

        <button
          type="submit"
          disabled={!input.trim() || disabled}
          className="send-btn"
          aria-label={t.send}
        >
          <Send size={18} />
          <span>{t.send}</span>
        </button>
      </form>
    </div>
  );
}
