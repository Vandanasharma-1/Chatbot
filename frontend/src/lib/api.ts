// src/lib/api.ts
//
// WHY A CENTRALIZED API CLIENT:
// Instead of writing fetch() calls scattered everywhere in your components,
// you create ONE place that handles all API communication.
//
// Benefits:
// 1. Add auth headers in ONE place (not in every component)
// 2. Handle errors consistently
// 3. If the API URL changes, change it in ONE place
// 4. Easy to add request/response logging
// 5. Easy to mock in tests
//
// This pattern is called a "service layer" or "API client."
// Companies often generate these from OpenAPI specs automatically.

import axios, { AxiosInstance, AxiosError } from 'axios';
import { ChatSession, Document, Message, Analytics, User } from '@/types';

// Base URL - using Next.js rewrites, we just use /api
// In production, this would be your actual API URL
const API_BASE_URL = '/api';

class ApiClient {
  private client: AxiosInstance;
  
  constructor() {
    // Create axios instance with default config
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 30000, // 30 second timeout
    });
    
    // ============================================================
    // REQUEST INTERCEPTOR - Runs before every request
    // WHY: Add auth token automatically to all requests
    // Without this, you'd add the token manually in every API call.
    // ============================================================
    this.client.interceptors.request.use(
      (config) => {
        // Get token from localStorage (where we store it after login)
        const token = localStorage.getItem('auth_token');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );
    
    // ============================================================
    // RESPONSE INTERCEPTOR - Runs after every response
    // WHY: Handle auth errors globally (redirect to login if token expired)
    // ============================================================
    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        if (error.response?.status === 401) {
          // Token expired or invalid - log user out
          localStorage.removeItem('auth_token');
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }
    );
  }
  
  // ============================================================
  // AUTH ENDPOINTS
  // ============================================================
  
  async register(username: string, email: string, password: string): Promise<User> {
    const { data } = await this.client.post('/auth/register', {
      username, email, password
    });
    return data;
  }
  
  async login(username: string, password: string): Promise<{ access_token: string }> {
    const { data } = await this.client.post('/auth/login', {
      username, password
    });
    
    // Store token in localStorage
    // WHY LOCALSTORAGE: Persists across browser refreshes
    // In production, consider httpOnly cookies (more secure against XSS)
    localStorage.setItem('auth_token', data.access_token);
    
    return data;
  }
  
  async getMe(): Promise<User> {
    const { data } = await this.client.get('/auth/me');
    return data;
  }
  
  logout() {
    localStorage.removeItem('auth_token');
    window.location.href = '/login';
  }
  
  isAuthenticated(): boolean {
    return !!localStorage.getItem('auth_token');
  }
  
  // ============================================================
  // SESSION ENDPOINTS
  // ============================================================
  
  async getSessions(): Promise<ChatSession[]> {
    const { data } = await this.client.get('/chat/sessions');
    return data;
  }
  
  async createSession(title?: string): Promise<ChatSession> {
    const { data } = await this.client.post('/chat/sessions', {
      title: title || 'New Conversation'
    });
    return data;
  }
  
  async deleteSession(sessionId: string): Promise<void> {
    await this.client.delete(`/chat/sessions/${sessionId}`);
  }
  
  // ============================================================
  // MESSAGE ENDPOINTS
  // ============================================================
  
  async getMessages(sessionId: string): Promise<Message[]> {
    const { data } = await this.client.get(`/chat/sessions/${sessionId}/messages`);
    return data;
  }
  
  // ============================================================
  // STREAMING MESSAGE
  // This is different - we use the native fetch() API for streaming
  // because axios doesn't support streaming well.
  //
  // HOW IT WORKS:
  // 1. fetch() with stream support
  // 2. Get the ReadableStream from response.body
  // 3. Read chunks as they arrive
  // 4. Parse each chunk as JSON
  // 5. Call the callback with each token
  // ============================================================
  
  async streamMessage(
    sessionId: string,
    content: string,
    onToken: (token: string) => void,
    onComplete: (sources?: any[]) => void,
    onError: (error: string) => void
  ): Promise<void> {
    const token = localStorage.getItem('auth_token');
    
    const response = await fetch(`/api/chat/sessions/${sessionId}/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
      },
      body: JSON.stringify({ content, session_id: sessionId }),
    });
    
    if (!response.ok) {
      onError(`HTTP error: ${response.status}`);
      return;
    }
    
    // Get the stream reader
    const reader = response.body!.getReader();
    const decoder = new TextDecoder();
    
    // Read the stream chunk by chunk
    while (true) {
      const { done, value } = await reader.read();
      
      if (done) break;
      
      // Decode the bytes to string
      const text = decoder.decode(value, { stream: true });
      
      // SSE format: "data: {json}\n\n"
      // Split by lines and process each data line
      const lines = text.split('\n');
      
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const jsonStr = line.slice(6); // Remove "data: " prefix
            const chunk = JSON.parse(jsonStr);
            
            if (chunk.error) {
              onError(chunk.error);
              return;
            }
            
            if (chunk.done) {
              onComplete(chunk.sources);
              return;
            }
            
            if (chunk.token) {
              onToken(chunk.token);
            }
          } catch (e) {
            // Skip malformed chunks
          }
        }
      }
    }
  }
  
  // ============================================================
  // DOCUMENT ENDPOINTS
  // ============================================================
  
  async uploadDocument(file: File, onProgress?: (percent: number) => void): Promise<Document> {
    const formData = new FormData();
    formData.append('file', file);
    
    const token = localStorage.getItem('auth_token');
    
    const { data } = await this.client.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
        'Authorization': `Bearer ${token}`,
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(percent);
        }
      },
    });
    
    return data;
  }
  
  async getDocuments(): Promise<Document[]> {
    const { data } = await this.client.get('/documents/');
    return data;
  }
  
  async deleteDocument(documentId: number): Promise<void> {
    await this.client.delete(`/documents/${documentId}`);
  }
  
  // ============================================================
  // ANALYTICS ENDPOINTS
  // ============================================================
  
  async getAnalytics(): Promise<Analytics> {
    const { data } = await this.client.get('/analytics/overview');
    return data;
  }
  
  async getLogs(lines: number = 50): Promise<{ lines: string[] }> {
    const { data } = await this.client.get(`/analytics/logs?lines=${lines}`);
    return data;
  }
}

// Export a singleton instance
// WHY SINGLETON: You only need one API client for the whole app
export const api = new ApiClient();
