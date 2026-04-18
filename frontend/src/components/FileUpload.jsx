import React, { useCallback, useRef, useState } from 'react';

const FileUpload = ({ onUpload, isUploading, uploadProgress, uploadError, uploadedDocs }) => {
  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = useCallback(
    (files) => {
      const pdf = Array.from(files).find((f) => f.type === 'application/pdf');
      if (!pdf) return;
      onUpload(pdf);
    },
    [onUpload]
  );

  const onDrop = useCallback(
    (e) => {
      e.preventDefault();
      setDragOver(false);
      handleFiles(e.dataTransfer.files);
    },
    [handleFiles]
  );

  const onDragOver = (e) => { e.preventDefault(); setDragOver(true); };
  const onDragLeave = () => setDragOver(false);

  return (
    <div className="upload-panel">
      <h2 className="panel-title">Documents</h2>

      <div
        className={`drop-zone ${dragOver ? 'drag-over' : ''} ${isUploading ? 'uploading' : ''}`}
        onClick={() => !isUploading && inputRef.current?.click()}
        onDrop={onDrop}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          style={{ display: 'none' }}
          onChange={(e) => handleFiles(e.target.files)}
        />

        {isUploading ? (
          <div className="upload-progress-wrap">
            <div className="upload-spinner" />
            <span className="upload-progress-text">Processing… {uploadProgress}%</span>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: `${uploadProgress}%` }} />
            </div>
          </div>
        ) : (
          <div className="drop-zone-content">
            <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            <p className="drop-label">Drop PDF here or <span className="drop-link">browse</span></p>
            <p className="drop-hint">Max 50 MB per file</p>
          </div>
        )}
      </div>

      {uploadError && (
        <div className="upload-error">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
          {uploadError}
        </div>
      )}

      {uploadedDocs.length > 0 && (
        <div className="doc-list">
          <p className="doc-list-label">Indexed ({uploadedDocs.length})</p>
          {uploadedDocs.map((doc) => (
            <div key={doc.id} className="doc-item">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <polyline points="14 2 14 8 20 8" />
              </svg>
              <div className="doc-info">
                <span className="doc-name" title={doc.filename}>{doc.filename}</span>
                <span className="doc-meta">{doc.numChunks} chunks</span>
              </div>
              <div className="doc-badge">indexed</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default FileUpload;
