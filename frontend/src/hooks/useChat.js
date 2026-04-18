import { useState, useCallback, useRef } from 'react';
import { v4 as uuidv4 } from 'uuid';
import { streamQuery, clearHistory } from '../services/api';

const SESSION_KEY = 'rag_session_id';

const getOrCreateSessionId = () => {
  let id = sessionStorage.getItem(SESSION_KEY);
  if (!id) {
    id = uuidv4();
    sessionStorage.setItem(SESSION_KEY, id);
  }
  return id;
};

export const useChat = () => {
  const [messages, setMessages] = useState([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingMessageId, setStreamingMessageId] = useState(null);
  const sessionId = useRef(getOrCreateSessionId());

  const appendMessage = useCallback((msg) => {
    setMessages((prev) => [...prev, msg]);
    return msg.id;
  }, []);

  const patchMessage = useCallback((id, patch) => {
    setMessages((prev) =>
      prev.map((m) => (m.id === id ? { ...m, ...patch } : m))
    );
  }, []);

  const sendQuery = useCallback(
    async (query, documentIds = null) => {
      if (isStreaming) return;

      const userMsg = {
        id: uuidv4(),
        role: 'user',
        content: query,
        timestamp: new Date().toISOString(),
      };
      appendMessage(userMsg);

      const assistantMsgId = uuidv4();
      const assistantMsg = {
        id: assistantMsgId,
        role: 'assistant',
        content: '',
        sources: [],
        timestamp: new Date().toISOString(),
        streaming: true,
        error: null,
      };
      appendMessage(assistantMsg);
      setStreamingMessageId(assistantMsgId);
      setIsStreaming(true);

      let accumulatedContent = '';

      await streamQuery({
        sessionId: sessionId.current,
        query,
        documentIds,

        onSources: (sources) => {
          patchMessage(assistantMsgId, { sources });
        },

        onToken: (token) => {
          accumulatedContent += token;
          patchMessage(assistantMsgId, { content: accumulatedContent });
        },

        onDone: () => {
          patchMessage(assistantMsgId, { streaming: false });
          setIsStreaming(false);
          setStreamingMessageId(null);
        },

        onError: (errMsg) => {
          patchMessage(assistantMsgId, {
            content: '',
            error: errMsg,
            streaming: false,
          });
          setIsStreaming(false);
          setStreamingMessageId(null);
        },
      });
    },
    [isStreaming, appendMessage, patchMessage]
  );

  const resetSession = useCallback(async () => {
    await clearHistory(sessionId.current).catch(() => {});
    sessionStorage.removeItem(SESSION_KEY);
    sessionId.current = getOrCreateSessionId();
    setMessages([]);
    setIsStreaming(false);
    setStreamingMessageId(null);
  }, []);

  return {
    messages,
    isStreaming,
    streamingMessageId,
    sessionId: sessionId.current,
    sendQuery,
    resetSession,
  };
};
