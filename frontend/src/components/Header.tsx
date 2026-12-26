import React from 'react'
import { Play, Square, RefreshCw, Home, Minus, X, GripHorizontal } from 'lucide-react'
import type { SessionState } from '../types/events'

interface HeaderProps {
  sessionState: SessionState
  sessionId: string | null
  jobRole: string
  currentView?: 'landing' | 'onboarding' | 'live'
  isMicCapturing?: boolean
  audioLevel?: number
  speechLanguage?: string
  onChangeLanguage?: (lang: string) => void
  onRestartSpeech?: () => void
  onNavigateToSetup?: () => void
  onNavigateToLanding?: () => void
  onEndSession: () => void
  onReconnect: () => void
}

export const Header: React.FC<HeaderProps> = ({
  sessionState,
  sessionId,
  jobRole,
  currentView = 'landing',
  isMicCapturing = false,
  audioLevel = 0,
  speechLanguage = 'en-IN',
  onChangeLanguage,
  onRestartSpeech,
  onNavigateToSetup,
  onNavigateToLanding,
  onEndSession,
  onReconnect,
}) => {
  const isConnected = sessionState !== 'DISCONNECTED' && sessionState !== 'CONNECTING'
  const isSessionActive =
    sessionState === 'LISTENING' ||
    sessionState === 'QUESTION' ||
    sessionState === 'SEARCHING' ||
    sessionState === 'THINKING' ||
    sessionState === 'ANSWER'

  const isPyWebView = typeof window !== 'undefined' && Boolean((window as any).pywebview)

  const handleHeaderMouseDown = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest('button, input, a, select')) {
      return
    }
    if (typeof window !== 'undefined' && (window as any).pywebview?.api?.drag_window) {
      (window as any).pywebview.api.drag_window()
    }
  }

  return (
    <header
      onMouseDown={handleHeaderMouseDown}
      style={{ WebkitAppRegion: 'drag' } as any}
      className="pywebview-drag-region border-b border-white/10 bg-[#08090d]/90 backdrop-blur-xl sticky top-0 z-50 px-4 sm:px-8 py-3.5 shadow-xl select-none"
    >
      <div className="max-w-6xl mx-auto flex items-center justify-between gap-4">
        {/* Logo and System Title */}
        <div
          className="flex items-center space-x-3.5 cursor-pointer"
          onClick={onNavigateToLanding}
        >
          <div className="relative flex items-center justify-center">
            <div className="h-10 w-10 rounded-xl bg-gradient-to-tr from-amber-500 via-rose-600 to-purple-600 flex items-center justify-center font-black text-white shadow-lg shadow-amber-500/25 tracking-tight text-sm">
              DM
            </div>
            <span className="absolute -top-1 -right-1 h-3 w-3 rounded-full bg-amber-400 border-2 border-[#08090d] animate-pulse" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h1 className="text-base sm:text-lg font-black tracking-tight text-white m-0">
                DIDI MADAT KARO MERI <span className="text-amber-400 font-bold">• REAL-TIME AI INTERVIEW</span>
              </h1>
              <span className="hidden md:inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-amber-950/70 text-amber-300 border border-amber-500/30">
                STEALTH COPILOT
              </span>
            </div>
            <div className="flex items-center space-x-2 text-xs text-zinc-400 hidden sm:flex">
              <span>Target: <span className="text-white font-medium">{jobRole}</span></span>
              {sessionId && (
                <span className="font-mono text-[10px] text-zinc-500">
                  • {sessionId.slice(0, 8)}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Right Controls: Language, Equalizer, Connection, Start/End Session */}
        <div className="flex items-center space-x-2.5 sm:space-x-3">
          {/* Language Selector */}
          {onChangeLanguage && (
            <select
              value={speechLanguage}
              onChange={(e) => onChangeLanguage(e.target.value)}
              className="text-[11px] font-mono bg-[#12141e] text-amber-300 border border-white/10 rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-amber-500 transition-colors cursor-pointer"
              title="Select speech recognition dialect"
            >
              <option value="en-US">English (US)</option>
              <option value="en-IN">English (India)</option>
              <option value="en-GB">English (UK)</option>
              <option value="hi-IN">Hindi (hi-IN)</option>
            </select>
          )}

          {/* Microphone Capture Indicator with Multi-Segment LED Equalizer */}
          {isMicCapturing && (
            <div
              className="flex items-center space-x-2 text-xs font-medium px-2.5 sm:px-3 py-1.5 rounded-full bg-amber-950/50 border border-amber-500/40 text-amber-300 shadow-sm"
              data-testid="mic-status"
            >
              <span
                className={`h-2 w-2 rounded-full transition-colors ${
                  audioLevel > 5 ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]' : 'bg-amber-400'
                }`}
              />
              <span className="font-mono text-[11px] font-semibold hidden sm:inline">
                {audioLevel > 5 ? 'Hearing Voice' : 'Mic Active'}
              </span>

              {/* 8-segment real-time LED equalizer */}
              <div className="flex items-center space-x-0.5 bg-black/50 px-1.5 py-1 rounded border border-white/5 h-4">
                {[1, 2, 3, 4, 5, 6, 7, 8].map((barIndex) => {
                  const threshold = barIndex * 8
                  const isActive = audioLevel >= threshold
                  const isHigh = barIndex >= 7
                  const isMedium = barIndex >= 4
                  return (
                    <div
                      key={barIndex}
                      className={`w-1 rounded-sm transition-all duration-75 ${
                        isActive
                          ? isHigh
                            ? 'h-3 bg-rose-400 shadow-[0_0_4px_rgba(244,63,94,0.8)]'
                            : isMedium
                            ? 'h-2.5 bg-amber-400 shadow-[0_0_4px_rgba(251,191,36,0.8)]'
                            : 'h-2 bg-emerald-400 shadow-[0_0_4px_rgba(52,211,153,0.8)]'
                          : 'h-0.5 bg-zinc-800'
                      }`}
                    />
                  )
                })}
              </div>

              {onRestartSpeech && (
                <button
                  type="button"
                  onClick={onRestartSpeech}
                  title="Restart speech listener"
                  className="text-[10px] text-zinc-400 hover:text-amber-200 ml-1 underline cursor-pointer"
                >
                  Sync
                </button>
              )}
            </div>
          )}

          {/* Connection Status Badge */}
          <div
            className="flex items-center space-x-1.5 text-xs font-medium px-2.5 py-1.5 rounded-full bg-[#12141e] border border-white/10"
            data-testid="connection-status"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                isConnected
                  ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]'
                  : 'bg-amber-400 animate-pulse'
              }`}
            />
            <span className={`text-[11px] font-mono ${isConnected ? 'text-zinc-300' : 'text-amber-300'}`}>
              {sessionState === 'CONNECTING' ? 'Connecting...' : isConnected ? 'Live' : 'Offline'}
            </span>
          </div>

          {/* Reconnect button if disconnected */}
          {!isConnected && (
            <button
              type="button"
              onClick={onReconnect}
              className="text-xs bg-zinc-900 hover:bg-zinc-800 text-zinc-200 px-3 py-1.5 rounded-lg border border-white/10 transition-colors flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Reconnect</span>
            </button>
          )}

          {/* Top-Right Dynamic Action Button based on View and State */}
          {isSessionActive ? (
            <button
              type="button"
              onClick={onEndSession}
              data-testid="end-session-button"
              className="inline-flex items-center space-x-1.5 text-xs font-semibold bg-rose-950/70 hover:bg-rose-900/80 text-rose-300 border border-rose-500/40 px-3.5 py-1.5 rounded-xl transition-all shadow-sm cursor-pointer"
            >
              <Square className="w-3 h-3 fill-current text-rose-400" />
              <span>End Session</span>
            </button>
          ) : currentView === 'landing' ? (
            <button
              type="button"
              onClick={onNavigateToSetup}
              data-testid="start-session-button"
              className="inline-flex items-center space-x-1.5 px-3.5 sm:px-4 py-1.5 rounded-xl font-bold text-xs text-white bg-gradient-to-r from-amber-500 via-rose-600 to-purple-600 hover:from-amber-400 hover:via-rose-500 hover:to-purple-500 shadow-md shadow-amber-500/20 hover:scale-[1.02] active:scale-[0.98] transition-all cursor-pointer"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>Start Session</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={onNavigateToLanding}
              className="inline-flex items-center space-x-1.5 px-3.5 py-1.5 rounded-xl text-xs font-medium text-zinc-300 hover:text-white bg-zinc-900 hover:bg-zinc-800 border border-white/10 transition-colors cursor-pointer"
            >
              <Home className="w-3.5 h-3.5" />
              <span>Home</span>
            </button>
          )}

          {/* PyWebView Window Controls (Minimize & Close) */}
          {isPyWebView && (
            <div className="flex items-center space-x-1 pl-2 border-l border-white/10">
              <span title="Drag window anywhere on screen">
                <GripHorizontal className="w-4 h-4 text-zinc-500 hover:text-amber-400 cursor-grab active:cursor-grabbing mr-1" />
              </span>
              <button
                type="button"
                onClick={() => {
                  if (typeof window !== 'undefined' && (window as any).pywebview?.api?.minimize_window) {
                    (window as any).pywebview.api.minimize_window()
                  }
                }}
                className="p-1 rounded-md text-zinc-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
                title="Minimize window"
              >
                <Minus className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => {
                  if (typeof window !== 'undefined' && (window as any).pywebview?.api?.close_window) {
                    (window as any).pywebview.api.close_window()
                  }
                }}
                className="p-1 rounded-md text-zinc-400 hover:text-rose-400 hover:bg-rose-500/20 transition-colors cursor-pointer"
                title="Close window"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}


