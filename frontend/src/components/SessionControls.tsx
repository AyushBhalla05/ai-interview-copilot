import React, { useState } from 'react'
import { Send, Briefcase, Sparkles, Terminal } from 'lucide-react'
import type { SessionState } from '../types/events'

interface SessionControlsProps {
  sessionState: SessionState
  jobRole: string
  onStartSession: (role: string) => void
  onSubmitQuestion: (transcript: string) => void
}

const COMMON_ROLES = [
  'Software Engineer',
  'Backend Developer',
  'Frontend Developer',
  'Full Stack Engineer',
  'ML / AI Engineer',
  'Systems / DevOps Engineer',
]

export const SessionControls: React.FC<SessionControlsProps> = ({
  sessionState,
  jobRole,
  onStartSession,
  onSubmitQuestion,
}) => {
  const [customRole, setCustomRole] = useState(jobRole)
  const [manualQuestion, setManualQuestion] = useState('')

  const isSessionActive =
    sessionState === 'LISTENING' ||
    sessionState === 'QUESTION' ||
    sessionState === 'SEARCHING' ||
    sessionState === 'THINKING' ||
    sessionState === 'ANSWER'

  const handleStart = (e: React.FormEvent) => {
    e.preventDefault()
    onStartSession(customRole)
  }

  const handleManualSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!manualQuestion.trim()) return
    onSubmitQuestion(manualQuestion.trim())
    setManualQuestion('')
  }

  return (
    <div className="rounded-3xl border border-slate-800/90 bg-slate-900/60 p-6 sm:p-7 shadow-2xl backdrop-blur-2xl">
      {!isSessionActive ? (
        <form onSubmit={handleStart} className="space-y-4">
          <div className="flex items-center space-x-2 mb-2">
            <Briefcase className="w-4 h-4 text-cyan-400" />
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-300 font-mono">
              SELECT TARGET INTERVIEW ROLE
            </label>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 mb-3">
            {COMMON_ROLES.map((role) => (
              <button
                type="button"
                key={role}
                onClick={() => setCustomRole(role)}
                className={`text-xs p-3 rounded-xl border text-left transition-all font-medium ${
                  customRole === role
                    ? 'border-cyan-500 bg-cyan-950/50 text-cyan-300 shadow-sm shadow-cyan-950/50'
                    : 'border-slate-800 bg-slate-950/60 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                }`}
              >
                {role}
              </button>
            ))}
          </div>

          <input
            type="text"
            value={customRole}
            onChange={(e) => setCustomRole(e.target.value)}
            placeholder="Or enter custom job role (e.g. Lead SRE / Distributed Systems)..."
            className="w-full bg-slate-950/90 border border-slate-800 rounded-xl px-4 py-3 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:border-cyan-500 transition-colors"
          />

          <button
            type="submit"
            data-testid="start-session-button"
            className="w-full inline-flex items-center justify-center space-x-2 bg-gradient-to-r from-cyan-500 via-indigo-600 to-fuchsia-600 hover:from-cyan-400 hover:via-indigo-500 hover:to-fuchsia-500 text-white font-semibold py-3.5 px-6 rounded-xl shadow-lg shadow-indigo-500/25 hover:shadow-cyan-500/30 transition-all text-sm cursor-pointer"
          >
            <Sparkles className="w-4 h-4" />
            <span>Launch Live Interview Practice Session</span>
          </button>
        </form>
      ) : (
        <form onSubmit={handleManualSubmit} className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <Terminal className="w-4 h-4 text-cyan-400" />
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-300 font-mono">
                MANUAL QUESTION TESTING / OVERRIDE
              </label>
            </div>
            <span className="text-[11px] font-mono text-emerald-400 flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Microphone is actively listening in background
            </span>
          </div>

          <div className="flex gap-2.5">
            <input
              type="text"
              value={manualQuestion}
              onChange={(e) => setManualQuestion(e.target.value)}
              placeholder="Type or paste question to test instantly (e.g., 'Explain CAP theorem in distributed systems')..."
              className="flex-1 bg-slate-950/90 border border-slate-800 rounded-xl px-4 py-3 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:border-cyan-500 transition-colors"
              data-testid="manual-question-input"
            />
            <button
              type="submit"
              disabled={!manualQuestion.trim()}
              data-testid="submit-question-button"
              className="inline-flex items-center space-x-1.5 bg-gradient-to-r from-cyan-500 to-indigo-600 hover:from-cyan-400 hover:to-indigo-500 disabled:opacity-40 disabled:hover:from-cyan-500 disabled:hover:to-indigo-600 text-white font-semibold px-5 py-3 rounded-xl text-sm transition-all shadow-md shrink-0 cursor-pointer"
            >
              <Send className="w-4 h-4" />
              <span>Ask</span>
            </button>
          </div>
        </form>
      )}
    </div>
  )
}

