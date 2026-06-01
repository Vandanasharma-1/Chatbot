// src/app/page.tsx - Main Chat Application Page
//
// This is the main page of the app.
// It's a classic three-panel chat layout:
// [Sidebar: sessions] | [Main: chat messages] | [Panel: sources/info]
//
// HOW STATE FLOWS:
// page.tsx manages top-level state:
// - Which session is active?
// - List of all sessions
// - Messages in current session
//
// It passes this state DOWN to child components.
// Child components call API via the api client.
// Results come back up via callback functions.

'use client';

import { useEffect, useState, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/lib/api';
import { ChatSession, Message, Document } from '@/types';
import Sidebar from '@/components/layout/Sidebar';
import ChatArea from '@/components/chat/ChatArea';
import Header from '@/components/layout/Header';
import { Loader2 } from 'lucide-react';

export default function HomePage() {
  const { user, isLoading: authLoading, isAuthenticated } = useAuth();
  const router = useRouter();
  
  // Application state
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSession, setActiveSession] = useState<ChatSession | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoadingSessions, setIsLoadingSessions] = useState(true);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  
  // Redirect to login if not authenticated
  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [authLoading, isAuthenticated, router]);
  
  // Load initial data when authenticated
  useEffect(() => {
    if (isAuthenticated) {
      loadSessions();
      loadDocuments();
    }
  }, [isAuthenticated]);
  
  const loadSessions = async () => {
    try {
      setIsLoadingSessions(true);
      const data = await api.getSessions();
      setSessions(data);
      
      // Auto-select the most recent session
      if (data.length > 0 && !activeSession) {
        selectSession(data[0]);
      }
    } catch (error) {
      console.error('Failed to load sessions:', error);
    } finally {
      setIsLoadingSessions(false);
    }
  };
  
  const loadDocuments = async () => {
    try {
      const docs = await api.getDocuments();
      setDocuments(docs);
    } catch (error) {
      console.error('Failed to load documents:', error);
    }
  };
  
  const selectSession = async (session: ChatSession) => {
    setActiveSession(session);
    setIsLoadingMessages(true);
    
    try {
      // Load messages for this session
      // WHY: Messages are stored in DB, not in frontend state
      // We fetch them each time a session is selected
      const msgs = await api.getMessages(session.session_id);
      setMessages(msgs);
    } catch (error) {
      console.error('Failed to load messages:', error);
    } finally {
      setIsLoadingMessages(false);
    }
  };
  
  const createNewSession = async () => {
    try {
      const session = await api.createSession();
      setSessions(prev => [session, ...prev]);
      setActiveSession(session);
      setMessages([]);  // Clear messages for new session
    } catch (error) {
      console.error('Failed to create session:', error);
    }
  };
  
  const deleteSession = async (sessionId: string) => {
    try {
      await api.deleteSession(sessionId);
      setSessions(prev => prev.filter(s => s.session_id !== sessionId));
      
      // If deleted the active session, clear it
      if (activeSession?.session_id === sessionId) {
        setActiveSession(null);
        setMessages([]);
        
        // Select another session if available
        const remaining = sessions.filter(s => s.session_id !== sessionId);
        if (remaining.length > 0) {
          selectSession(remaining[0]);
        }
      }
    } catch (error) {
      console.error('Failed to delete session:', error);
    }
  };
  
  const handleMessageSent = (userMessage: Message) => {
    setMessages(prev => [...prev, userMessage]);
  };
  
  const handleResponseReceived = (assistantMessage: Message) => {
    setMessages(prev => [...prev, assistantMessage]);
    
    // Update the session title and timestamp in the sidebar
    setSessions(prev => prev.map(s => 
      s.session_id === activeSession?.session_id
        ? { ...s, updated_at: new Date().toISOString(), message_count: s.message_count + 2 }
        : s
    ));
  };
  
  const handleDocumentUploaded = (doc: Document) => {
    setDocuments(prev => [doc, ...prev]);
  };
  
  // Show loading state while checking auth
  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
      </div>
    );
  }
  
  if (!isAuthenticated) {
    return null; // Will redirect to login
  }
  
  return (
    <div className="h-screen flex flex-col bg-gray-50">
      {/* Top navigation header */}
      <Header 
        user={user}
        documents={documents}
        onDocumentUploaded={handleDocumentUploaded}
      />
      
      {/* Main layout: sidebar + chat area */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left sidebar: session list */}
        <Sidebar
          sessions={sessions}
          activeSession={activeSession}
          isLoading={isLoadingSessions}
          onSelectSession={selectSession}
          onNewSession={createNewSession}
          onDeleteSession={deleteSession}
        />
        
        {/* Main chat area */}
        <ChatArea
          session={activeSession}
          messages={messages}
          isLoading={isLoadingMessages}
          onMessageSent={handleMessageSent}
          onResponseReceived={handleResponseReceived}
          onNewSession={createNewSession}
        />
      </div>
    </div>
  );
}
