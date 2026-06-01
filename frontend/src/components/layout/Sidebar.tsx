// src/components/layout/Sidebar.tsx
//
// The left sidebar showing all chat sessions.
// In apps like ChatGPT, this is where you see your conversation history.
//
// KEY PATTERNS:
// - Sessions loaded from DB (persistent across browser refreshes)
// - Each session has a UUID used in API calls
// - Active session is highlighted
// - Delete shows confirmation UI

'use client';

import { useState } from 'react';
import { ChatSession } from '@/types';
import { 
  MessageSquare, Plus, Trash2, Clock, Loader2, 
  ChevronRight, MessagesSquare 
} from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';

interface SidebarProps {
  sessions: ChatSession[];
  activeSession: ChatSession | null;
  isLoading: boolean;
  onSelectSession: (session: ChatSession) => void;
  onNewSession: () => void;
  onDeleteSession: (sessionId: string) => void;
}

export default function Sidebar({
  sessions,
  activeSession,
  isLoading,
  onSelectSession,
  onNewSession,
  onDeleteSession,
}: SidebarProps) {
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);
  
  const handleDelete = (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation(); // Don't trigger session select
    
    if (deleteConfirm === sessionId) {
      onDeleteSession(sessionId);
      setDeleteConfirm(null);
    } else {
      setDeleteConfirm(sessionId);
      // Auto-cancel confirmation after 3 seconds
      setTimeout(() => setDeleteConfirm(null), 3000);
    }
  };
  
  return (
    <div className="w-64 bg-white border-r border-gray-200 flex flex-col h-full">
      {/* New Chat Button */}
      <div className="p-3 border-b border-gray-100">
        <button
          onClick={onNewSession}
          className="w-full flex items-center gap-2 px-3 py-2.5 bg-medical-primary text-white rounded-xl hover:bg-blue-800 transition-colors text-sm font-medium"
        >
          <Plus className="w-4 h-4" />
          New Conversation
        </button>
      </div>
      
      {/* Sessions List */}
      <div className="flex-1 overflow-y-auto p-2">
        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-5 h-5 animate-spin text-gray-400" />
          </div>
        ) : sessions.length === 0 ? (
          <div className="text-center py-8 px-3">
            <MessagesSquare className="w-8 h-8 text-gray-300 mx-auto mb-2" />
            <p className="text-sm text-gray-400">No conversations yet</p>
            <p className="text-xs text-gray-300 mt-1">Start a new chat above</p>
          </div>
        ) : (
          <div className="space-y-1">
            {sessions.map((session) => (
              <div
                key={session.session_id}
                onClick={() => onSelectSession(session)}
                className={`group relative flex items-start gap-2 p-2.5 rounded-xl cursor-pointer transition-all ${
                  activeSession?.session_id === session.session_id
                    ? 'bg-blue-50 border border-blue-200'
                    : 'hover:bg-gray-50'
                }`}
              >
                {/* Chat icon */}
                <MessageSquare className={`w-4 h-4 mt-0.5 flex-shrink-0 ${
                  activeSession?.session_id === session.session_id
                    ? 'text-blue-600'
                    : 'text-gray-400'
                }`} />
                
                {/* Session info */}
                <div className="flex-1 min-w-0">
                  <p className={`text-sm font-medium truncate ${
                    activeSession?.session_id === session.session_id
                      ? 'text-blue-900'
                      : 'text-gray-700'
                  }`}>
                    {session.title}
                  </p>
                  <div className="flex items-center gap-1.5 mt-0.5">
                    <Clock className="w-3 h-3 text-gray-300" />
                    <span className="text-xs text-gray-400">
                      {formatDistanceToNow(new Date(session.updated_at), { addSuffix: true })}
                    </span>
                    {session.message_count > 0 && (
                      <>
                        <span className="text-gray-200">·</span>
                        <span className="text-xs text-gray-400">
                          {session.message_count} msgs
                        </span>
                      </>
                    )}
                  </div>
                </div>
                
                {/* Delete button - shows on hover */}
                <button
                  onClick={(e) => handleDelete(e, session.session_id)}
                  className={`opacity-0 group-hover:opacity-100 p-1 rounded-lg transition-all flex-shrink-0 ${
                    deleteConfirm === session.session_id
                      ? 'opacity-100 bg-red-100 text-red-600 hover:bg-red-200'
                      : 'text-gray-400 hover:text-red-500 hover:bg-red-50'
                  }`}
                  title={deleteConfirm === session.session_id ? 'Click again to confirm' : 'Delete'}
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
      
      {/* Session count footer */}
      {sessions.length > 0 && (
        <div className="p-3 border-t border-gray-100">
          <p className="text-xs text-gray-400 text-center">
            {sessions.length} conversation{sessions.length !== 1 ? 's' : ''}
          </p>
        </div>
      )}
    </div>
  );
}
