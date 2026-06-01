// src/types/index.ts
// 
// WHY TYPE DEFINITIONS:
// TypeScript types are contracts between different parts of your code.
// When backend sends { "session_id": "abc123" }, TypeScript ensures
// the frontend correctly expects a string, not a number.
//
// In companies, types are often auto-generated from the API schema.
// FastAPI exports an OpenAPI spec, and tools like openapi-typescript
// can generate these types automatically.

export interface User {
  id: number;
  username: string;
  email: string;
  created_at: string;
}

export interface ChatSession {
  id: number;
  session_id: string;  // UUID - used in URLs and API calls
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface Source {
  page: number | string;
  score: number;
  preview: string;
}

export interface Message {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  sources?: Source[];
  created_at: string;
}

export interface Document {
  id: number;
  filename: string;
  file_size?: number;
  chunk_count?: number;
  processed: boolean;
  created_at: string;
}

export interface Analytics {
  total_messages: number;
  total_sessions: number;
  total_documents: number;
  avg_response_time_ms?: number;
  messages_today: number;
}

// WHY SEPARATE AUTH STATE TYPE:
// Auth state is different from user data - it includes the token
// and loading state which are frontend concerns, not backend data.
export interface AuthState {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
}

// Streaming token format from the backend
export interface StreamChunk {
  token: string;
  done: boolean;
  sources?: Source[];
  error?: string;
}
