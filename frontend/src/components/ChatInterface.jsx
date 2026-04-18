import React, { useEffect, useRef, useState } from 'react';
import MessageBubble from './MessageBubble';

const WelcomeScreen = () => (
  <div className="welcome">
    <div className="welcome-icon">
      <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.2">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    </div>
    <h1 className="welcome-title">Chat with your documents</h1>
    <p className="welcome-subtitle">
      Upload a PDF on the left, then ask any question about its contents.
      Answers are grounded in your documents — with sources shown.
    </p>
    <div className="welcome-tips">
      <div className="tip">
        <span className="tip-num">1</span>
        <span>Upload a PDF document</span>
      </div>
      <div className="tip">
        <span className="tip-num">2</span>
        <span>Ask a question below</span>
      </div>
      <div className="tip">
        <span className="tip-num">3</span>
        <span>Expand sources to see evidence</span>
      </div>
    </div>
  </div>
);

const ChatInterface = ({ messages, isStreaming, onSend, onReset }) => {
  const [input, setInput] = useState('');
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = () => {
    const query = input.trim();
    if (!query || isStreaming) return;
    setInput('');
    textareaRef.current?.focus();
    onSend(query);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const autoResize = (e) => {
    e.target.style.height = 'auto';
    e.target.style.height = Math.min(e.target.scrollHeight, 200) + 'px';
  };

  return (
    <div className="chat-wrapper">
      <div className="chat-header">
        <div className="header-left">
          <div className="logo">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
              <path d="M7 11V7a5 5 0 0 1 10 0v4" />
            </svg>
            DocChat
          </div>
        </div>
        <button className="reset-btn" onClick={onReset} title="New conversation">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="1 4 1 10 7 10" />
            <path d="M3.51 15a9 9 0 1 0 .49-4.99" />
          </svg>
          New chat
        </button>
      </div>

      <div className="messages-area">
        {messages.length === 0 ? (
          <WelcomeScreen />
        ) : (
          messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)
        )}
        <div ref={bottomRef} />
      </div>

      <div className="input-area">
        <div className="input-container">
          <textarea
            ref={textareaRef}
            className="chat-input"
            value={input}
            onChange={(e) => { setInput(e.target.value); autoResize(e); }}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question about your documents…"
            rows={1}
            disabled={isStreaming}
          />
          <button
            className={`send-btn ${isStreaming ? 'sending' : ''}`}
            onClick={handleSend}
            disabled={!input.trim() || isStreaming}
            title="Send (Enter)"
          >
            {isStreaming ? (
              <div className="send-spinner" />
            ) : (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="22" y1="2" x2="11" y2="13" />
                <polygon points="22 2 15 22 11 13 2 9 22 2" />
              </svg>
            )}
          </button>
        </div>
        <p className="input-hint">Enter to send · Shift+Enter for new line · Answers grounded in uploaded documents</p>
      </div>
    </div>
  );
};

export default ChatInterface;
