// src/components/layout/Header.tsx
//
// Top navigation bar with:
// - App branding
// - Document upload button
// - User info and logout
// - Link to analytics

'use client';

import { useState, useRef } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/lib/api';
import { Document, User } from '@/types';
import { 
  Stethoscope, Upload, FileText, LogOut, BarChart2,
  CheckCircle, AlertCircle, Loader2, X, ChevronDown,
  User as UserIcon
} from 'lucide-react';
import Link from 'next/link';

interface HeaderProps {
  user: User | null;
  documents: Document[];
  onDocumentUploaded: (doc: Document) => void;
}

export default function Header({ user, documents, onDocumentUploaded }: HeaderProps) {
  const { logout } = useAuth();
  const [uploadState, setUploadState] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle');
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState('');
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showDocs, setShowDocs] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    if (!file.name.endsWith('.pdf')) {
      setUploadError('Please upload a PDF file');
      setUploadState('error');
      return;
    }
    
    setUploadState('uploading');
    setUploadProgress(0);
    setUploadError('');
    
    try {
      const doc = await api.uploadDocument(file, (progress) => {
        setUploadProgress(progress);
      });
      
      onDocumentUploaded(doc);
      setUploadState('success');
      
      // Reset after 3 seconds
      setTimeout(() => setUploadState('idle'), 3000);
    } catch (error: any) {
      setUploadError(error.response?.data?.detail || 'Upload failed');
      setUploadState('error');
      setTimeout(() => setUploadState('idle'), 4000);
    }
    
    // Clear file input
    if (fileInputRef.current) fileInputRef.current.value = '';
  };
  
  return (
    <header className="bg-white border-b border-gray-200 px-4 py-3 flex items-center justify-between z-10">
      {/* Brand */}
      <div className="flex items-center gap-2">
        <div className="w-8 h-8 bg-medical-primary rounded-lg flex items-center justify-center">
          <Stethoscope className="w-4 h-4 text-white" />
        </div>
        <div>
          <h1 className="text-sm font-bold text-gray-900">Medical RAG Chatbot</h1>
          <p className="text-xs text-gray-400">AI-powered medical assistant</p>
        </div>
      </div>
      
      {/* Actions */}
      <div className="flex items-center gap-2">
        {/* Documents indicator */}
        {documents.length > 0 && (
          <div className="relative">
            <button
              onClick={() => setShowDocs(!showDocs)}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs text-green-700 bg-green-50 border border-green-200 rounded-lg hover:bg-green-100 transition-colors"
            >
              <CheckCircle className="w-3.5 h-3.5" />
              {documents.filter(d => d.processed).length} doc{documents.filter(d => d.processed).length !== 1 ? 's' : ''} ready
            </button>
            
            {showDocs && (
              <div className="absolute right-0 top-full mt-1 w-64 bg-white border border-gray-200 rounded-xl shadow-lg p-2 z-50">
                <p className="text-xs font-medium text-gray-500 px-2 py-1">Uploaded Documents</p>
                {documents.map(doc => (
                  <div key={doc.id} className="flex items-center gap-2 px-2 py-1.5 rounded-lg">
                    <FileText className="w-3.5 h-3.5 text-gray-400 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs text-gray-700 truncate">{doc.filename}</p>
                      <p className="text-xs text-gray-400">
                        {doc.processed ? `${doc.chunk_count} chunks` : 'Processing...'}
                      </p>
                    </div>
                    {doc.processed 
                      ? <CheckCircle className="w-3 h-3 text-green-500 flex-shrink-0" />
                      : <Loader2 className="w-3 h-3 animate-spin text-blue-500 flex-shrink-0" />
                    }
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
        
        {/* Upload button */}
        <div>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf"
            onChange={handleFileSelect}
            className="hidden"
          />
          
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploadState === 'uploading'}
            className={`flex items-center gap-1.5 px-3 py-1.5 text-sm rounded-lg transition-all ${
              uploadState === 'uploading'
                ? 'bg-blue-100 text-blue-600 cursor-wait'
                : uploadState === 'success'
                ? 'bg-green-100 text-green-700'
                : uploadState === 'error'
                ? 'bg-red-100 text-red-700'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            {uploadState === 'uploading' ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                {uploadProgress}%
              </>
            ) : uploadState === 'success' ? (
              <>
                <CheckCircle className="w-3.5 h-3.5" />
                Uploaded!
              </>
            ) : uploadState === 'error' ? (
              <>
                <AlertCircle className="w-3.5 h-3.5" />
                Failed
              </>
            ) : (
              <>
                <Upload className="w-3.5 h-3.5" />
                Upload PDF
              </>
            )}
          </button>
          
          {uploadState === 'error' && uploadError && (
            <p className="text-xs text-red-500 mt-1">{uploadError}</p>
          )}
        </div>
        
        {/* Analytics link */}
        <Link
          href="/analytics"
          className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
        >
          <BarChart2 className="w-3.5 h-3.5" />
          Analytics
        </Link>
        
        {/* User menu */}
        <div className="relative">
          <button
            onClick={() => setShowUserMenu(!showUserMenu)}
            className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <div className="w-6 h-6 bg-medical-primary rounded-full flex items-center justify-center">
              <span className="text-white text-xs font-medium">
                {user?.username[0]?.toUpperCase()}
              </span>
            </div>
            <span className="hidden sm:block">{user?.username}</span>
            <ChevronDown className="w-3 h-3 text-gray-400" />
          </button>
          
          {showUserMenu && (
            <div className="absolute right-0 top-full mt-1 w-48 bg-white border border-gray-200 rounded-xl shadow-lg overflow-hidden z-50">
              <div className="px-3 py-2 border-b border-gray-100">
                <p className="text-sm font-medium text-gray-900">{user?.username}</p>
                <p className="text-xs text-gray-400">{user?.email}</p>
              </div>
              <button
                onClick={logout}
                className="w-full flex items-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-red-50 transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
