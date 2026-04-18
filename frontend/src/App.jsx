import React, { useCallback } from 'react';
import ChatInterface from './components/ChatInterface';
import FileUpload from './components/FileUpload';
import { useChat } from './hooks/useChat';
import { useDocuments } from './hooks/useDocuments';
import './App.css';

const App = () => {
  const { messages, isStreaming, sendQuery, resetSession } = useChat();
  const { uploadedDocs, isUploading, uploadProgress, uploadError, upload } = useDocuments();

  const handleUpload = useCallback(async (file) => {
    try {
      await upload(file);
    } catch {
      // error already set in hook state
    }
  }, [upload]);

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <FileUpload
          onUpload={handleUpload}
          isUploading={isUploading}
          uploadProgress={uploadProgress}
          uploadError={uploadError}
          uploadedDocs={uploadedDocs}
        />
      </aside>
      <main className="main-content">
        <ChatInterface
          messages={messages}
          isStreaming={isStreaming}
          onSend={sendQuery}
          onReset={resetSession}
        />
      </main>
    </div>
  );
};

export default App;
