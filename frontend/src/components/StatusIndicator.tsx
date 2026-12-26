import React from 'react'
import type { SessionState } from '../types/events'

interface StatusIndicatorProps {
  sessionState: SessionState
  searchQuery?: string | null
}

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({
  sessionState,
  searchQuery,
}) => {
  const getStatusDetails = () => {
    switch (sessionState) {
      case 'LISTENING':
        return {
          label: 'LISTENING FOR INTERVIEWER',
          description: 'Speak into your microphone or enter a practice question.',
          color: 'border-emerald-500/40 bg-emerald-500/5 text-emerald-300',
          dot: 'bg-emerald-400 animate-pulse',
        }
      case 'QUESTION':
        return {
          label: 'QUESTION FINALIZED',
          description: 'Evaluating question context & freshness routing...',
          color: 'border-cyan-500/40 bg-cyan-500/5 text-cyan-300',
          dot: 'bg-cyan-400',
        }
      case 'SEARCHING':
        return {
          label: 'SEARCHING WEB (EXA)',
          description: searchQuery ? `Query: "${searchQuery}"` : 'Retrieving current external sources...',
          color: 'border-purple-500/40 bg-purple-500/5 text-purple-300',
          dot: 'bg-purple-400 animate-ping',
        }
      case 'THINKING':
        return {
          label: 'REASONING & SYNTHESIZING',
          description: 'NVIDIA LLM generating grounded response...',
          color: 'border-indigo-500/40 bg-indigo-500/5 text-indigo-300',
          dot: 'bg-indigo-400 animate-pulse',
        }
      case 'ANSWER':
        return {
          label: 'STREAMING ANSWER',
          description: 'Streaming live AI guidance in real-time.',
          color: 'border-sky-500/40 bg-sky-500/5 text-sky-300',
          dot: 'bg-sky-400',
        }
      case 'ENDED':
        return {
          label: 'SESSION CONCLUDED',
          description: 'Interview session ended. Click "Start Session" to begin a new round.',
          color: 'border-slate-700 bg-slate-800/50 text-slate-400',
          dot: 'bg-slate-500',
        }
      case 'ERROR':
        return {
          label: 'ERROR ENCOUNTERED',
          description: 'A problem occurred. Review error details below.',
          color: 'border-rose-500/40 bg-rose-500/5 text-rose-300',
          dot: 'bg-rose-400',
        }
      case 'CONNECTING':
      default:
        return {
          label: 'INITIALIZING',
          description: 'Connecting to backend realtime engine...',
          color: 'border-amber-500/40 bg-amber-500/5 text-amber-300',
          dot: 'bg-amber-400 animate-pulse',
        }
    }
  }

  const { label, description, color, dot } = getStatusDetails()

  return (
    <div
      className={`rounded-xl border p-4 transition-all duration-300 ${color}`}
      data-testid="status-indicator"
    >
      <div className="flex items-center space-x-2.5">
        <span className={`h-2.5 w-2.5 rounded-full ${dot}`} />
        <span className="text-xs font-bold tracking-wider uppercase font-mono">
          {label}
        </span>
      </div>
      <p className="mt-1 text-xs text-slate-400 pl-5">{description}</p>
    </div>
  )
}
