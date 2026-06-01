// src/components/chat/ChatInput.tsx
//
// The message input bar at the bottom of the chat.
//
// UX PATTERNS:
// - Enter to send (Shift+Enter for newline)
// - Auto-resize as user types
// - Disabled state while AI is responding
// - Character counter for long messages

'use client';

import { useState, useRef, useEffect, KeyboardEvent } from 'react';
import { Send, Loader2 } from 'lucide-react';

interface ChatInputProps {
  onSend: (content: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

export default function ChatInput({ onSend, disabled = false, placeholder }: ChatInputProps) {
  const [content, setContent] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea as content grows
  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = 'auto';
    textarea.style.height = Math.min(textarea.scrollHeight, 200) + 'px';
  }, [content]);

  const handleSend = () => {
    const trimmed = content.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setContent('');
    // Reset height
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    // Enter = send, Shift+Enter = new line
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className={`flex items-end gap-2 bg-white border rounded-2xl px-4 py-3 transition-all ${
      disabled
        ? 'border-gray-200 bg-gray-50'
        : 'border-gray-300 focus-within:border-blue-400 focus-within:shadow-sm'
    }`}>
      <textarea
        ref={textareaRef}
        value={content}
        onChange={(e) => setContent(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder={placeholder || 'Ask a medical question...'}
        rows={1}
        className="flex-1 resize-none bg-transparent text-sm text-gray-800 placeholder-gray-400 focus:outline-none disabled:cursor-not-allowed max-h-48"
      />

      {/* Character count for long messages */}
      {content.length > 500 && (
        <span className={`text-xs flex-shrink-0 ${content.length > 9000 ? 'text-red-500' : 'text-gray-400'}`}>
          {content.length}/10000
        </span>
      )}

      <button
        onClick={handleSend}
        disabled={disabled || !content.trim()}
        className={`flex-shrink-0 w-8 h-8 rounded-xl flex items-center justify-center transition-all ${
          disabled || !content.trim()
            ? 'bg-gray-100 text-gray-300 cursor-not-allowed'
            : 'bg-medical-primary text-white hover:bg-blue-800 shadow-sm'
        }`}
      >
        {disabled
          ? <Loader2 className="w-4 h-4 animate-spin" />
          : <Send className="w-4 h-4" />
        }
      </button>
    </div>
  );
}
