// src/components/chat/ChatArea.tsx
//
// The main chat interface. This is where the magic happens.
//
// KEY CONCEPTS DEMONSTRATED HERE:
// 1. Streaming: Messages appear token-by-token
// 2. Optimistic UI: User message shows immediately while waiting for AI
// 3. Auto-scroll: Chat scrolls to bottom as messages arrive
// 4. Source display: Show which document chunks were used
//
// STREAMING STATE MACHINE:
// idle → user types → submitting → streaming → complete
//                                     ↑
//                            AI tokens arrive here

'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { ChatSession, Message, Source } from '@/types';
import { api } from '@/lib/api';
import MessageBubble from './MessageBubble';
import ChatInput from './ChatInput';
import { 
  Stethoscope, MessageSquare, ArrowDown, Loader2,
  BookOpen, AlertTriangle
} from 'lucide-react';

interface ChatAreaProps {
  session: ChatSession | null;
  messages: Message[];
  isLoading: boolean;
  onMessageSent: (message: Message) => void;
  onResponseReceived: (message: Message) => void;
  onNewSession: () => void;
}

export default function ChatArea({
  session,
  messages,
  isLoading,
  onMessageSent,
  onResponseReceived,
  onNewSession,
}: ChatAreaProps) {
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const [streamingSources, setStreamingSources] = useState<Source[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [showScrollButton, setShowScrollButton] = useState(false);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const chatContainerRef = useRef<HTMLDivElement>(null);
  
  // Auto-scroll to bottom when new messages arrive
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);
  
  // Scroll when messages or streaming content changes
  useEffect(() => {
    scrollToBottom();
  }, [messages, streamingContent, scrollToBottom]);
  
  // Show/hide scroll button based on scroll position
  const handleScroll = () => {
    const container = chatContainerRef.current;
    if (!container) return;
    
    const isNearBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 100;
    setShowScrollButton(!isNearBottom);
  };
  
  const handleSendMessage = async (content: string) => {
    if (!session || isStreaming) return;
    
    setError(null);
    setIsStreaming(true);
    setStreamingContent('');
    setStreamingSources([]);
    
    // OPTIMISTIC UI:
    // Show the user's message immediately (don't wait for server confirmation)
    // This makes the UI feel instant and responsive
    const userMessage: Message = {
      id: Date.now(), // Temporary ID
      role: 'user',
      content,
      created_at: new Date().toISOString(),
    };
    onMessageSent(userMessage);
    
    try {
      // Stream the AI response
      // Each token arrives via callback and updates local state
      await api.streamMessage(
        session.session_id,
        content,
        // onToken: called for each word/token as it's generated
        (token) => {
          setStreamingContent(prev => prev + token);
        },
        // onComplete: called when generation is done
        (sources) => {
          const finalContent = streamingContent; // Capture final content
          setIsStreaming(false);
          
          // Create the final message object
          const assistantMessage: Message = {
            id: Date.now() + 1,
            role: 'assistant',
            content: streamingContent, // Will be set from ref
            sources: sources || [],
            created_at: new Date().toISOString(),
          };
          
          setStreamingContent(''); // Clear streaming state
          onResponseReceived(assistantMessage);
        },
        // onError: called if something goes wrong
        (errorMsg) => {
          setError(errorMsg);
          setIsStreaming(false);
          setStreamingContent('');
        }
      );
    } catch (err: any) {
      setError(err.message || 'Failed to send message');
      setIsStreaming(false);
      setStreamingContent('');
    }
  };
  
  // Empty state - no session selected
  if (!session) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center bg-gray-50 p-8">
        <div className="text-center max-w-md">
          <div className="w-16 h-16 bg-blue-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
            <Stethoscope className="w-8 h-8 text-blue-600" />
          </div>
          <h2 className="text-xl font-bold text-gray-900 mb-2">
            Medical Knowledge Assistant
          </h2>
          <p className="text-gray-500 mb-6">
            Upload a medical PDF and start asking questions. 
            The AI will answer based on your document's content.
          </p>
          <div className="grid grid-cols-2 gap-3 text-left mb-6">
            {[
              "What are the symptoms of diabetes?",
              "How does the cardiovascular system work?",
              "What are common drug interactions?",
              "Explain hypertension treatment"
            ].map((example, i) => (
              <button
                key={i}
                onClick={() => onNewSession()}
                className="p-3 bg-white border border-gray-200 rounded-xl text-xs text-gray-600 hover:border-blue-300 hover:bg-blue-50 transition-all text-left"
              >
                {example}
              </button>
            ))}
          </div>
          <button
            onClick={onNewSession}
            className="px-6 py-2.5 bg-medical-primary text-white rounded-xl font-medium hover:bg-blue-800 transition-colors"
          >
            Start New Conversation
          </button>
        </div>
      </div>
    );
  }
  
  return (
    <div className="flex-1 flex flex-col overflow-hidden relative">
      {/* Session title bar */}
      <div className="px-6 py-3 border-b border-gray-200 bg-white flex items-center justify-between">
        <div className="flex items-center gap-2">
          <MessageSquare className="w-4 h-4 text-gray-400" />
          <h2 className="text-sm font-semibold text-gray-900 truncate max-w-md">
            {session.title}
          </h2>
        </div>
        <div className="text-xs text-gray-400">
          {messages.length} message{messages.length !== 1 ? 's' : ''}
        </div>
      </div>
      
      {/* Messages area */}
      <div
        ref={chatContainerRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto p-6 space-y-4 chat-scroll"
      >
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="w-6 h-6 animate-spin text-blue-500" />
            <span className="ml-2 text-sm text-gray-500">Loading conversation...</span>
          </div>
        ) : messages.length === 0 && !isStreaming ? (
          // Empty session state
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <BookOpen className="w-10 h-10 text-gray-300 mb-3" />
            <p className="text-gray-500 text-sm">Ask anything about your medical documents</p>
            <p className="text-gray-400 text-xs mt-1">
              {session.title === 'New Conversation' ? 'Type a message to get started' : ''}
            </p>
          </div>
        ) : (
          <>
            {/* Render stored messages */}
            {messages.map((message) => (
              <MessageBubble key={message.id} message={message} />
            ))}
            
            {/* Streaming message (being generated right now) */}
            {isStreaming && streamingContent && (
              <MessageBubble
                message={{
                  id: -1,
                  role: 'assistant',
                  content: streamingContent,
                  created_at: new Date().toISOString(),
                }}
                isStreaming={true}
              />
            )}
            
            {/* Loading indicator when waiting for first token */}
            {isStreaming && !streamingContent && (
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 bg-blue-600 rounded-full flex items-center justify-center flex-shrink-0">
                  <Stethoscope className="w-4 h-4 text-white" />
                </div>
                <div className="bg-white border border-gray-200 rounded-2xl px-4 py-3">
                  <div className="flex items-center gap-1.5">
                    <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{animationDelay: '0ms'}} />
                    <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{animationDelay: '150ms'}} />
                    <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{animationDelay: '300ms'}} />
                  </div>
                </div>
              </div>
            )}
          </>
        )}
        
        {/* Error message */}
        {error && (
          <div className="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm">
            <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-medium">Error generating response</p>
              <p className="text-xs text-red-500 mt-0.5">{error}</p>
              <p className="text-xs text-red-400 mt-1">
                Make sure Ollama is running: <code className="bg-red-100 px-1 rounded">ollama serve</code>
              </p>
            </div>
          </div>
        )}
        
        {/* Scroll anchor */}
        <div ref={messagesEndRef} />
      </div>
      
      {/* Scroll to bottom button */}
      {showScrollButton && (
        <button
          onClick={scrollToBottom}
          className="absolute bottom-24 right-6 w-8 h-8 bg-white border border-gray-200 rounded-full shadow-md flex items-center justify-center hover:bg-gray-50 transition-all"
        >
          <ArrowDown className="w-4 h-4 text-gray-600" />
        </button>
      )}
      
      {/* Chat input */}
      <div className="border-t border-gray-200 bg-white p-4">
        <ChatInput
          onSend={handleSendMessage}
          disabled={isStreaming}
          placeholder={
            isStreaming 
              ? "Generating response..." 
              : "Ask about your medical documents..."
          }
        />
        <p className="text-xs text-gray-400 text-center mt-2">
          ⚕️ For informational purposes only. Always consult a healthcare professional.
        </p>
      </div>
    </div>
  );
}
