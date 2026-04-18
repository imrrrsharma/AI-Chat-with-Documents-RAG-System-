import axios from 'axios';

const BASE_URL = process.env.REACT_APP_API_URL || '';

// Short timeout for quick reads; upload/embedding can take 2–3 min for large PDFs
const client = axios.create({
  baseURL: BASE_URL,
  timeout: 15000,
});

export const uploadDocument = async (file, onProgress) => {
  const form = new FormData();
  form.append('file', file);

  const { data } = await client.post('/upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 180000, // 3 minutes — embedding large PDFs via OpenAI takes time
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    },
  });
  return data;
};

export const listDocuments = async () => {
  const { data } = await client.get('/upload/documents');
  return data;
};

export const getHistory = async (sessionId) => {
  const { data } = await client.get(`/history/${sessionId}`);
  return data;
};

export const clearHistory = async (sessionId) => {
  await client.delete(`/history/${sessionId}`);
};

/**
 * Streams a query response using the Fetch API (SSE).
 *
 * @param {object} params
 * @param {string} params.sessionId
 * @param {string} params.query
 * @param {string[]|null} params.documentIds
 * @param {function} params.onSources  - called with DocumentChunk[]
 * @param {function} params.onToken   - called with each string token
 * @param {function} params.onDone    - called when stream ends
 * @param {function} params.onError   - called with error message string
 */
export const streamQuery = async ({ sessionId, query, documentIds, onSources, onToken, onDone, onError }) => {
  const url = `${BASE_URL}/query`;
  const body = JSON.stringify({ session_id: sessionId, query, document_ids: documentIds ?? null });

  let response;
  try {
    response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
    });
  } catch (err) {
    onError?.(`Network error: ${err.message}`);
    return;
  }

  if (!response.ok) {
    const text = await response.text();
    onError?.(`Server error ${response.status}: ${text}`);
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop(); // last (possibly incomplete) line stays in buffer

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      try {
        const payload = JSON.parse(line.slice(6));
        switch (payload.type) {
          case 'sources':
            onSources?.(payload.data);
            break;
          case 'token':
            onToken?.(payload.data.data);
            break;
          case 'done':
            onDone?.();
            break;
          case 'error':
            onError?.(payload.data.message);
            break;
          default:
            break;
        }
      } catch {
        // malformed line — skip
      }
    }
  }
};
