import { useState, useCallback } from 'react';
import { uploadDocument, listDocuments } from '../services/api';

export const useDocuments = () => {
  const [uploadedDocs, setUploadedDocs] = useState([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState(null);

  const upload = useCallback(async (file) => {
    setIsUploading(true);
    setUploadProgress(0);
    setUploadError(null);

    try {
      const result = await uploadDocument(file, setUploadProgress);
      setUploadedDocs((prev) => [
        ...prev,
        {
          id: result.document_id,
          filename: result.filename,
          numChunks: result.num_chunks,
          uploadedAt: new Date().toISOString(),
        },
      ]);
      return result;
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Upload failed';
      setUploadError(msg);
      throw new Error(msg);
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
    }
  }, []);

  const fetchDocuments = useCallback(async () => {
    try {
      const ids = await listDocuments();
      return ids;
    } catch {
      return [];
    }
  }, []);

  return {
    uploadedDocs,
    isUploading,
    uploadProgress,
    uploadError,
    upload,
    fetchDocuments,
  };
};
