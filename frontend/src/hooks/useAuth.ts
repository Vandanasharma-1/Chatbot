// src/hooks/useAuth.ts
//
// WHY A CUSTOM AUTH HOOK:
// Authentication state (is user logged in? who are they?) is needed
// throughout the entire app: in the header, sidebar, API calls, etc.
//
// Options:
// 1. Pass it down as props (prop drilling) - gets messy fast
// 2. Global state (Zustand/Redux) - overkill for small apps
// 3. React Context + Custom Hook - perfect for this size
//
// We use React Context:
// - AuthContext = a "global store" for auth state
// - useAuth = a hook to access that store from any component
//
// Any component can call: const { user, login, logout } = useAuth()
// Without needing props passed down!

'use client';

import { createContext, useContext, useEffect, useState, ReactNode } from 'react';
import { api } from '@/lib/api';
import { User } from '@/types';

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

// Create the context with undefined default
// (components must be wrapped in AuthProvider to use this)
const AuthContext = createContext<AuthContextType | undefined>(undefined);

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true); // Start loading = true
  
  // Check if user is already logged in when app loads
  // WHY: If user has a valid token in localStorage, auto-login them
  // Without this, every refresh would log the user out!
  useEffect(() => {
    const initAuth = async () => {
      const token = localStorage.getItem('auth_token');
      
      if (token) {
        try {
          // Verify the token is still valid and get user data
          const userData = await api.getMe();
          setUser(userData);
        } catch (error) {
          // Token is expired or invalid - clear it
          localStorage.removeItem('auth_token');
        }
      }
      
      setIsLoading(false);
    };
    
    initAuth();
  }, []);
  
  const login = async (username: string, password: string) => {
    await api.login(username, password);
    // After login, fetch user data
    const userData = await api.getMe();
    setUser(userData);
  };
  
  const register = async (username: string, email: string, password: string) => {
    await api.register(username, email, password);
    // Auto-login after registration
    await login(username, password);
  };
  
  const logout = () => {
    localStorage.removeItem('auth_token');
    setUser(null);
    window.location.href = '/login';
  };
  
  return (
    <AuthContext.Provider value={{
      user,
      isLoading,
      isAuthenticated: !!user,
      login,
      register,
      logout,
    }}>
      {children}
    </AuthContext.Provider>
  );
}

// Custom hook to use auth context
// WHY: Provides a nice error if used outside AuthProvider
// and gives a clean API: const { user } = useAuth()
export function useAuth() {
  const context = useContext(AuthContext);
  
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  
  return context;
}
