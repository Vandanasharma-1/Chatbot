// src/app/analytics/page.tsx
//
// Simple analytics dashboard showing:
// - Usage statistics
// - Activity chart
// - Recent log entries
//
// WHY AN ANALYTICS PAGE:
// Even for small apps, knowing how the system is performing
// helps catch issues early. This is a simplified version of
// what companies like Grafana/Datadog provide.

'use client';

import { useEffect, useState } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { api } from '@/lib/api';
import { Analytics } from '@/types';
import {
  MessageSquare, FolderOpen, FileText, Clock,
  TrendingUp, ArrowLeft, Terminal, RefreshCw, Loader2
} from 'lucide-react';
import Link from 'next/link';

export default function AnalyticsPage() {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'logs'>('overview');

  useEffect(() => {
    if (isAuthenticated) loadData();
  }, [isAuthenticated]);

  const loadData = async () => {
    setIsLoading(true);
    try {
      const [analyticsData, logsData] = await Promise.all([
        api.getAnalytics(),
        api.getLogs(50),
      ]);
      setAnalytics(analyticsData);
      setLogs(logsData.lines);
    } catch (err) {
      console.error('Failed to load analytics:', err);
    } finally {
      setIsLoading(false);
    }
  };

  if (authLoading || isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-6 h-6 animate-spin text-blue-600" />
      </div>
    );
  }

  const statCards = analytics ? [
    {
      label: 'Total Messages',
      value: analytics.total_messages,
      icon: MessageSquare,
      color: 'text-blue-600',
      bg: 'bg-blue-50',
    },
    {
      label: 'Conversations',
      value: analytics.total_sessions,
      icon: FolderOpen,
      color: 'text-purple-600',
      bg: 'bg-purple-50',
    },
    {
      label: 'Documents',
      value: analytics.total_documents,
      icon: FileText,
      color: 'text-green-600',
      bg: 'bg-green-50',
    },
    {
      label: 'Avg Response',
      value: analytics.avg_response_time_ms
        ? `${(analytics.avg_response_time_ms / 1000).toFixed(1)}s`
        : 'N/A',
      icon: Clock,
      color: 'text-orange-600',
      bg: 'bg-orange-50',
    },
  ] : [];

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/"
            className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-800 transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Chat
          </Link>
          <span className="text-gray-300">|</span>
          <h1 className="text-lg font-bold text-gray-900">Analytics & Monitoring</h1>
        </div>
        <button
          onClick={loadData}
          className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-800 px-3 py-1.5 rounded-lg hover:bg-gray-100 transition-colors"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      </div>

      <div className="max-w-5xl mx-auto p-6">
        {/* Tab bar */}
        <div className="flex gap-1 bg-gray-100 rounded-xl p-1 mb-6 w-fit">
          {(['overview', 'logs'] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 rounded-lg text-sm font-medium capitalize transition-all ${
                activeTab === tab
                  ? 'bg-white text-gray-900 shadow-sm'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {tab === 'logs' ? '📋 Logs' : '📊 Overview'}
            </button>
          ))}
        </div>

        {activeTab === 'overview' && (
          <>
            {/* Stat cards */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
              {statCards.map(({ label, value, icon: Icon, color, bg }) => (
                <div key={label} className="bg-white rounded-2xl border border-gray-200 p-4">
                  <div className={`w-10 h-10 ${bg} rounded-xl flex items-center justify-center mb-3`}>
                    <Icon className={`w-5 h-5 ${color}`} />
                  </div>
                  <p className="text-2xl font-bold text-gray-900">{value}</p>
                  <p className="text-sm text-gray-500 mt-0.5">{label}</p>
                </div>
              ))}
            </div>

            {/* Today's activity */}
            <div className="bg-white rounded-2xl border border-gray-200 p-5 mb-4">
              <div className="flex items-center gap-2 mb-4">
                <TrendingUp className="w-4 h-4 text-blue-600" />
                <h2 className="font-semibold text-gray-900">Today's Activity</h2>
              </div>
              <div className="flex items-center gap-4">
                <div className="text-3xl font-bold text-blue-600">
                  {analytics?.messages_today ?? 0}
                </div>
                <div>
                  <p className="text-sm text-gray-600">messages sent today</p>
                  <p className="text-xs text-gray-400 mt-0.5">
                    All time: {analytics?.total_messages ?? 0} messages
                  </p>
                </div>
              </div>
            </div>

            {/* Info box about monitoring */}
            <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4">
              <h3 className="font-semibold text-blue-900 mb-2">📚 How Monitoring Works</h3>
              <div className="text-sm text-blue-800 space-y-1.5">
                <p>• Every message, session, and document action is logged to the <code className="bg-blue-100 px-1 rounded">analytics_events</code> table.</p>
                <p>• Response times are tracked so you can spot when the AI gets slow.</p>
                <p>• Errors are logged separately to <code className="bg-blue-100 px-1 rounded">logs/errors.log</code> for quick debugging.</p>
                <p>• In production, companies send these metrics to Datadog, Grafana, or CloudWatch.</p>
              </div>
            </div>
          </>
        )}

        {activeTab === 'logs' && (
          <div className="bg-gray-900 rounded-2xl p-4 overflow-hidden">
            <div className="flex items-center gap-2 mb-3">
              <Terminal className="w-4 h-4 text-green-400" />
              <span className="text-green-400 text-sm font-mono font-medium">Application Logs</span>
              <span className="text-gray-500 text-xs ml-auto font-mono">Last {logs.length} lines</span>
            </div>
            <div className="overflow-y-auto max-h-[500px] space-y-0.5">
              {logs.length === 0 ? (
                <p className="text-gray-500 text-sm font-mono py-4 text-center">No logs yet. Start chatting!</p>
              ) : (
                logs.map((line, i) => {
                  const isError = line.includes('ERROR');
                  const isWarning = line.includes('WARNING');
                  const isInfo = line.includes('INFO');
                  return (
                    <p
                      key={i}
                      className={`text-xs font-mono leading-5 px-1 rounded ${
                        isError ? 'text-red-400 bg-red-900/20' :
                        isWarning ? 'text-yellow-400' :
                        isInfo ? 'text-green-300' :
                        'text-gray-400'
                      }`}
                    >
                      {line}
                    </p>
                  );
                })
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
