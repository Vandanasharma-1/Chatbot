// src/components/chat/MessageBubble.tsx
//
// Renders a single chat message (user or assistant).
//
// KEY FEATURES:
// - User messages: right-aligned, blue background
// - Assistant messages: left-aligned, white card with markdown rendering
// - Streaming indicator: blinking cursor while generating
// - Source citations: collapsible list of document chunks used

'use client';

import { useState } from 'react';
import { Message } from '@/types';
import { Stethoscope, User, ChevronDown, ChevronUp, FileText, Star } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { formatDistanceToNow } from 'date-fns';

interface MessageBubbleProps {
  message: Message;
  isStreaming?: boolean;
}

export default function MessageBubble({ message, isStreaming = false }: MessageBubbleProps) {
  const [showSources, setShowSources] = useState(false);
  const isUser = message.role === 'user';

  return (
    <div className={`flex items-start gap-3 message-enter ${isUser ? 'flex-row-reverse' : ''}`}>
      {/* Avatar */}
      <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
        isUser
          ? 'bg-gray-700'
          : 'bg-medical-primary'
      }`}>
        {isUser
          ? <User className="w-4 h-4 text-white" />
          : <Stethoscope className="w-4 h-4 text-white" />
        }
      </div>

      {/* Message content */}
      <div className={`flex flex-col max-w-[75%] ${isUser ? 'items-end' : 'items-start'}`}>
        {/* Bubble */}
        <div className={`px-4 py-3 rounded-2xl ${
          isUser
            ? 'bg-medical-primary text-white rounded-tr-sm'
            : 'bg-white border border-gray-200 text-gray-800 rounded-tl-sm shadow-sm'
        }`}>
          {isUser ? (
            <p className="text-sm whitespace-pre-wrap">{message.content}</p>
          ) : (
            <div className={`text-sm prose-medical leading-relaxed ${isStreaming ? 'streaming-cursor' : ''}`}>
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          )}
        </div>

        {/* Timestamp */}
        {!isStreaming && (
          <p className="text-xs text-gray-400 mt-1 px-1">
            {formatDistanceToNow(new Date(message.created_at), { addSuffix: true })}
          </p>
        )}

        {/* Sources section (only for assistant messages with sources) */}
        {!isUser && message.sources && message.sources.length > 0 && !isStreaming && (
          <div className="mt-2 w-full">
            <button
              onClick={() => setShowSources(!showSources)}
              className="flex items-center gap-1.5 text-xs text-blue-600 hover:text-blue-800 transition-colors px-1"
            >
              <FileText className="w-3 h-3" />
              {message.sources.length} source{message.sources.length !== 1 ? 's' : ''} used
              {showSources ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>

            {showSources && (
              <div className="mt-2 space-y-2">
                {message.sources.map((source, i) => (
                  <div
                    key={i}
                    className="bg-blue-50 border border-blue-100 rounded-xl p-3"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs font-medium text-blue-700">
                        📄 Page {source.page}
                      </span>
                      <div className="flex items-center gap-1">
                        <Star className="w-3 h-3 text-yellow-500" />
                        <span className="text-xs text-gray-500">
                          {Math.round(source.score * 100)}% match
                        </span>
                      </div>
                    </div>
                    <p className="text-xs text-gray-600 line-clamp-3 leading-relaxed">
                      {source.preview}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
