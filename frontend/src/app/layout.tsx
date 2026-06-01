// src/app/layout.tsx
//
// WHY ROOT LAYOUT:
// In Next.js App Router, layout.tsx wraps ALL pages.
// This is where you put things that should be on every page:
// - HTML boilerplate (head, body)
// - Global providers (auth, theme, etc.)
// - Global styles
// - Navigation wrapper
//
// This is like a "shell" that every page renders inside of.

import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import { AuthProvider } from '@/hooks/useAuth';

const inter = Inter({ subsets: ['latin'] });

export const metadata: Metadata = {
  title: 'Medical RAG Chatbot',
  description: 'AI-powered medical knowledge assistant',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className={inter.className}>
        {/* 
          AuthProvider wraps the entire app
          Any component can now access auth state via useAuth()
          without prop drilling!
        */}
        <AuthProvider>
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
