import React, { useState, useRef, useEffect } from 'react';
import ChatMessage from '../components/ChatMessage';
import ChatInput from '../components/ChatInput';
import QuickActions from '../components/QuickActions';
import { processChat, resetChatSession } from '../services/api';
import { Trash2, Shield, Info } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';

const SESSION_KEY = 'sevaai_session_id';

export default function Home({ language, setLanguage }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const [messages, setMessages] = useState([
    {
      id: 1,
      sender: 'bot',
      text: `${t.greeting}\n\n${t.greetingSub}`,
      sources: [],
      retrieval_sufficient: true,
      followup_suggestions: []
    }
  ]);
  const [loading, setLoading] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [lastFailedQuery, setLastFailedQuery] = useState('');
  const chatBottomRef = useRef(null);
  const sessionIdRef = useRef(sessionStorage.getItem(SESSION_KEY) || '');

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const handleSendMessage = async (userQuery) => {
    const userMsg = {
      id: Date.now(),
      sender: 'user',
      text: userQuery
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);
    setLastFailedQuery('');

    try {
      const data = await processChat({
        query: userQuery,
        language: language,
        category: categoryFilter,
        session_id: sessionIdRef.current || undefined
      });

      if (data.session_id) {
        sessionIdRef.current = data.session_id;
        sessionStorage.setItem(SESSION_KEY, data.session_id);
      }

      const botMsg = {
        id: Date.now() + 1,
        sender: 'bot',
        text: data.answer,
        sources: data.sources || [],
        eligibility_result: data.eligibility_result,
        translation_warnings: Array.isArray(data.translation_warnings) ? data.translation_warnings : [],
        retrieval_sufficient: data.retrieval_sufficient,
        top_similarity: data.top_similarity,
        audio_base64: data.audio_base64,
        pii_scrubbed: data.pii_scrubbed,
        followup_suggestions: data.followup_suggestions || [],
        detected_intent: data.detected_intent
      };

      setMessages((prev) => [...prev, botMsg]);
    } catch (error) {
      console.error('Chat error:', error);
      setLastFailedQuery(userQuery);
      let errorDetail = t.chatError;
      if (error.code === 'ERR_NETWORK' || !error.response) {
        errorDetail = t.chatError;
      } else if (error.response?.data?.detail) {
        errorDetail = error.response.data.detail;
      }

      const errorMsg = {
        id: Date.now() + 1,
        sender: 'bot',
        text: errorDetail,
        sources: [],
        retrieval_sufficient: false,
        isError: true
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  const handleRetry = async () => {
    if (!lastFailedQuery || loading) return;
    const queryToRetry = lastFailedQuery;
    setMessages((prev) => prev.filter((m) => !m.isError));
    setLoading(true);

    try {
      const data = await processChat({
        query: queryToRetry,
        language: language,
        category: categoryFilter,
        session_id: sessionIdRef.current || undefined
      });

      if (data.session_id) {
        sessionIdRef.current = data.session_id;
        sessionStorage.setItem(SESSION_KEY, data.session_id);
      }

      setLastFailedQuery('');

      const botMsg = {
        id: Date.now() + 1,
        sender: 'bot',
        text: data.answer,
        sources: data.sources || [],
        eligibility_result: data.eligibility_result,
        translation_warnings: Array.isArray(data.translation_warnings) ? data.translation_warnings : [],
        retrieval_sufficient: data.retrieval_sufficient,
        top_similarity: data.top_similarity,
        audio_base64: data.audio_base64,
        pii_scrubbed: data.pii_scrubbed,
        followup_suggestions: data.followup_suggestions || [],
        detected_intent: data.detected_intent
      };

      setMessages((prev) => [...prev, botMsg]);
    } catch (error) {
      console.error('Chat error on retry:', error);
      let errorDetail = t.chatError;
      if (error.code === 'ERR_NETWORK' || !error.response) {
        errorDetail = t.chatError;
      } else if (error.response?.data?.detail) {
        errorDetail = error.response.data.detail;
      }

      const errorMsg = {
        id: Date.now() + 1,
        sender: 'bot',
        text: errorDetail,
        sources: [],
        retrieval_sufficient: false,
        isError: true
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  const handleClearChat = async () => {
    const current = sessionIdRef.current;
    if (current) {
      try {
        await resetChatSession(current);
      } catch (e) {
        console.error('Session reset error:', e);
      }
    }
    sessionIdRef.current = '';
    sessionStorage.removeItem(SESSION_KEY);
    setLastFailedQuery('');
    setMessages([
      {
        id: Date.now(),
        sender: 'bot',
        text: `${t.greeting}\n\n${t.greetingSub}`,
        sources: [],
        retrieval_sufficient: true
      }
    ]);
  };

  const lastBot = [...messages].reverse().find((m) => m.sender === 'bot');

  return (
    <div className="page-container chat-page">
      <div className="chat-top-banner">
        <div className="category-filter-bar">
          <span className="filter-label">{t.filterCategory}:</span>
          {['all', 'Agriculture', 'Education', 'Women Welfare', 'Health'].map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`filter-chip ${categoryFilter === cat ? 'active' : ''}`}
            >
              {cat === 'all' ? t.allCategories : cat}
            </button>
          ))}
        </div>

        <button type="button" onClick={handleClearChat} className="clear-chat-btn" title={t.clearChat}>
          <Trash2 size={16} />
          <span>{t.clearChat}</span>
        </button>
      </div>

      <div className="chat-history" role="log" aria-live="polite">
        {messages.map((msg) => (
          <ChatMessage
            key={msg.id}
            message={msg}
            language={language}
            onRetry={msg.isError && lastFailedQuery ? handleRetry : undefined}
          />
        ))}

        {loading && (
          <div className="chat-message-row bot-row">
            <div className="avatar bot-avatar pulsing">
              <Shield size={20} />
            </div>
            <div className="message-bubble bot-bubble loading-bubble">
              <div className="typing-indicator">
                <span></span><span></span><span></span>
              </div>
              <span className="loading-text">{t.loadingChat}</span>
            </div>
          </div>
        )}
        <div ref={chatBottomRef} />
      </div>

      <div className="chat-bottom-controls">
        {messages.length <= 2 && (
          <QuickActions onSelectQuery={handleSendMessage} language={language} />
        )}

        {lastBot?.followup_suggestions?.length > 0 && messages.length > 2 && !loading && (
          <div className="followup-suggestions" aria-label="Suggested follow-ups">
            {lastBot.followup_suggestions.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                className="quick-action-pill"
                onClick={() => handleSendMessage(suggestion)}
              >
                {suggestion}
              </button>
            ))}
          </div>
        )}

        <div className="pii-banner">
          <Info size={14} />
          <span>{t.piiNotice}</span>
        </div>

        <ChatInput
          onSendMessage={handleSendMessage}
          disabled={loading}
          language={language}
        />
      </div>
    </div>
  );
}
