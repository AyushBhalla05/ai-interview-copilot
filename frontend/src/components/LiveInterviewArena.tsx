import React, { useState } from 'react'
import {
  Square,
  Send,
  Radio,
  Globe2,
  Layers,
  Eye,
  ShieldCheck,
  GripHorizontal,
  Minus,
  X,
} from 'lucide-react'
import type { AnswerData, QuestionData, SessionState } from '../types/events'
import { QuestionDisplay } from './QuestionDisplay'
import { AnswerDisplay } from './AnswerDisplay'

interface LiveInterviewArenaProps {
  sessionState: SessionState
  sessionId: string | null
  jobRole: string
  isListening: boolean
  isMicCapturing: boolean
  audioLevel: number
  speechStatus: string
  speechLanguage: string
  currentQuestion: QuestionData | null
  partialTranscript: string
  currentAnswer: AnswerData | null
  searchQuery: string | null
  onEndSession: () => void
  onRestartSpeech?: () => void
  onChangeLanguage?: (lang: string) => void
  onSubmitQuestion: (transcript: string) => void
}

export const LiveInterviewArena: React.FC<LiveInterviewArenaProps> = ({
  sessionState,
  sessionId,
  jobRole,
  isListening,
  audioLevel,
  speechStatus,
  speechLanguage,
  currentQuestion,
  partialTranscript,
  currentAnswer,
  searchQuery,
  onEndSession,
  onRestartSpeech,
  onChangeLanguage,
  onSubmitQuestion,
}) => {
  const [manualInput, setManualInput] = useState('')
  const [glassOpacity, setGlassOpacity] = useState<number>(30)
  const [overlayStatus, setOverlayStatus] = useState<string | null>(null)
  const [showHudToast, setShowHudToast] = useState<boolean>(false)

  const handleGlassOpacityChange = (val: number) => {
    setGlassOpacity(val)
    if (typeof window !== 'undefined' && (window as any).pywebview?.api?.set_opacity) {
      try {
        ;(window as any).pywebview.api.set_opacity(val)
      } catch {}
    }
  }

  const handleHeaderMouseDown = (e: React.MouseEvent) => {
    const target = e.target as HTMLElement
    if (target.closest('button, input, select, a, textarea, [data-nodrag]')) return
    if (typeof window !== 'undefined' && (window as any).pywebview?.api?.drag_window) {
      try {
        ;(window as any).pywebview.api.drag_window()
      } catch {}
    }
  }

  const handleLaunchOverlay = async () => {
    setOverlayStatus('Launching...')
    try {
      const res = await fetch('/api/stealth/launch', { method: 'POST' })
      const data = await res.json()
      if (data.status === 'success') {
        setOverlayStatus('Floating!')
        setShowHudToast(true)
      } else {
        setOverlayStatus('Error')
      }
    } catch {
      try {
        const res2 = await fetch('http://127.0.0.1:8000/api/stealth/launch', { method: 'POST' })
        const data2 = await res2.json()
        if (data2.status === 'success') {
          setOverlayStatus('Floating!')
          setShowHudToast(true)
          setTimeout(() => setOverlayStatus(null), 4000)
          return
        }
      } catch {}
      setOverlayStatus('Run script')
    }
    setTimeout(() => setOverlayStatus(null), 4000)
  }

  const handleManualSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!manualInput.trim()) return
    onSubmitQuestion(manualInput.trim())
    setManualInput('')
  }

  const isConnected = sessionState !== 'DISCONNECTED' && sessionState !== 'CONNECTING'
  const isPyWebView = typeof window !== 'undefined' && Boolean((window as any).pywebview)

  return (
    <div className="h-screen max-h-screen w-full flex flex-col p-3 sm:p-4 gap-2.5 overflow-hidden bg-transparent select-none">
      {/* HUD Toast Notice when launched from Chrome */}
      {showHudToast && !isPyWebView && (
        <div className="bg-amber-500/20 border border-amber-500/40 text-amber-200 px-3 py-1.5 rounded-lg text-xs font-mono flex items-center justify-between shadow-lg backdrop-blur-md">
          <span>🚀 <b>Floating HUD Overlay Launched!</b> Check your screen — a borderless transparent window is now floating on top of all your apps. You can minimize this Chrome tab!</span>
          <button
            type="button"
            onClick={() => setShowHudToast(false)}
            className="text-amber-300 hover:text-white ml-2 underline cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 1. Ultra-Compact Transparent Top Bar (Single Bar, No Duplicate Header!) */}
      <header
        onMouseDown={handleHeaderMouseDown}
        style={{ backgroundColor: `rgba(10, 12, 18, ${glassOpacity / 100})`, WebkitAppRegion: 'drag' } as any}
        className="pywebview-drag-region cursor-move rounded-xl border border-white/10 backdrop-blur-2xl px-4 py-2 flex flex-wrap items-center justify-between gap-2.5 shrink-0 shadow-lg"
      >
        {/* Left: Brand, Drag Grip & Target Role */}
        <div className="flex items-center space-x-2.5 min-w-0">
          <span title="Drag overlay anywhere on your screen (Click and drag to move)">
            <GripHorizontal className="w-4 h-4 text-zinc-500 hover:text-amber-400 shrink-0 cursor-grab active:cursor-grabbing transition-colors" />
          </span>
          <div className="h-7 w-7 rounded-lg bg-gradient-to-tr from-amber-500 to-rose-600 flex items-center justify-center font-black text-white text-xs shrink-0 shadow-sm shadow-amber-500/20">
            DM
          </div>
          <div className="min-w-0">
            <div className="flex items-center space-x-1.5 flex-wrap">
              <span className="text-xs font-black tracking-tight text-white font-mono">
                DIDI MADAT KARO MERI
              </span>
              <span className="text-[9px] font-mono text-amber-400 bg-amber-950/60 px-1.5 py-0.2 rounded border border-amber-500/30 uppercase">
                Stealth Cockpit
              </span>
              <div
                className="flex items-center space-x-1 px-1.5 py-0.2 rounded bg-emerald-950/60 border border-emerald-500/30 text-[9px] font-mono text-emerald-400 shrink-0"
                title="Protected by Windows SetWindowDisplayAffinity: Excluded from Zoom, Google Meet & Teams screen share"
              >
                <ShieldCheck className="w-2.5 h-2.5 text-emerald-400" />
                <span className="hidden sm:inline">Screen-Share Invisible</span>
              </div>
              {searchQuery && (
                <span className="text-[9px] font-mono text-cyan-300 bg-cyan-950/60 px-1.5 py-0.2 rounded border border-cyan-500/30 flex items-center gap-1">
                  <Globe2 className="w-2.5 h-2.5 text-cyan-400 animate-spin" />
                  Search: {searchQuery.slice(0, 20)}...
                </span>
              )}
            </div>
            <p className="text-[11px] text-zinc-400 truncate max-w-md">
              Target: <span className="text-zinc-200 font-medium">{jobRole}</span>
              {sessionId && <span className="text-zinc-500 font-mono ml-1.5">• {sessionId.slice(0, 8)}</span>}
            </p>
          </div>
        </div>

        {/* Right: Glass slider, Float Window, Audio Meter, Dialect, Live Status, End Session, Window Controls */}
        <div className="flex items-center space-x-2 shrink-0" style={{ WebkitAppRegion: 'no-drag' } as any}>
          {/* Glass Transparency Slider */}
          <div
            className="flex items-center space-x-1.5 px-2 py-1 rounded-lg bg-black/50 border border-white/10 text-xs font-mono"
            title={`Adjust glass background opacity (${glassOpacity}%)`}
          >
            <Eye className="w-3 h-3 text-amber-400 shrink-0" />
            <span className="text-[10px] text-zinc-400 hidden xl:inline">Glass</span>
            <input
              type="range"
              min="10"
              max="75"
              value={glassOpacity}
              onChange={(e) => handleGlassOpacityChange(Number(e.target.value))}
              className="w-12 sm:w-16 h-1 bg-zinc-700 rounded-lg appearance-none cursor-pointer accent-amber-400"
            />
            <span className="text-[10px] text-amber-300 w-5 text-right font-bold">{glassOpacity}%</span>
          </div>

          {/* Launch Transparent Desktop Window */}
          <button
            type="button"
            onClick={handleLaunchOverlay}
            className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg text-xs font-mono font-bold text-amber-300 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/30 transition-all cursor-pointer shadow-sm"
            title="Open transparent floating desktop overlay above Zoom / Meet / Code"
          >
            <Layers className="w-3 h-3 text-amber-400" />
            <span className="text-[11px]">{overlayStatus || 'Float Window'}</span>
          </button>

          {/* Dialect selector */}
          {onChangeLanguage && (
            <select
              value={speechLanguage}
              onChange={(e) => onChangeLanguage(e.target.value)}
              className="bg-black/50 text-amber-300 border border-white/10 rounded-lg px-2 py-1 text-[11px] font-mono focus:outline-none focus:border-amber-500 cursor-pointer hidden md:block"
              title="Speech dialect"
            >
              <option value="en-US">EN (US)</option>
              <option value="en-IN">EN (IN)</option>
              <option value="en-GB">EN (UK)</option>
              <option value="hi-IN">HI (IN)</option>
            </select>
          )}

          {/* Real-time 8-segment LED Equalizer */}
          <div
            className="flex items-center space-x-1.5 px-2 py-1 rounded-lg bg-black/50 border border-white/10 text-xs font-mono"
            data-testid="mic-status"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                audioLevel > 5 ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]' : 'bg-amber-400'
              }`}
            />
            <span className="text-[10px] text-zinc-300 hidden lg:inline">
              {audioLevel > 5 ? 'Hearing' : 'Ear Idle'}
            </span>
            <div className="flex items-center space-x-0.5 h-3">
              {[1, 2, 3, 4, 5, 6, 7, 8].map((bar) => {
                const isActive = audioLevel >= bar * 8
                return (
                  <div
                    key={bar}
                    className={`w-0.5 rounded-sm transition-all duration-75 ${
                      isActive
                        ? bar >= 7
                          ? 'h-3 bg-rose-400'
                          : bar >= 4
                          ? 'h-2.5 bg-amber-400'
                          : 'h-2 bg-emerald-400'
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
                title="Sync speech listener"
                className="text-[9px] text-zinc-400 hover:text-amber-300 underline ml-0.5 cursor-pointer"
              >
                Sync
              </button>
            )}
          </div>

          {/* Connection Status Pill */}
          <div
            className="flex items-center space-x-1 px-2 py-1 rounded-lg bg-black/50 border border-white/10 text-[10px] font-mono hidden sm:flex"
            data-testid="connection-status"
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${isConnected ? 'bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.8)]' : 'bg-amber-400'}`}
            />
            <span className={isConnected ? 'text-zinc-300' : 'text-amber-300'}>
              {isConnected ? 'Live' : 'Offline'}
            </span>
          </div>

          {/* End Session Button */}
          <button
            type="button"
            onClick={onEndSession}
            data-testid="end-session-button"
            className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-lg text-xs font-bold text-rose-300 bg-rose-950/60 hover:bg-rose-900/80 border border-rose-500/40 transition-colors cursor-pointer"
          >
            <Square className="w-3 h-3 fill-current text-rose-400" />
            <span>End</span>
          </button>

          {/* Native HUD Window Controls (Minimize & Close) */}
          <div className="flex items-center space-x-0.5 pl-1.5 border-l border-white/10">
            <button
              type="button"
              onClick={() => {
                if (typeof window !== 'undefined' && (window as any).pywebview?.api?.minimize_window) {
                  (window as any).pywebview.api.minimize_window()
                }
              }}
              className="p-1 rounded-md text-zinc-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
              title="Minimize HUD"
            >
              <Minus className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => {
                if (typeof window !== 'undefined' && (window as any).pywebview?.api?.close_window) {
                  (window as any).pywebview.api.close_window()
                } else {
                  onEndSession()
                }
              }}
              className="p-1 rounded-md text-zinc-400 hover:text-rose-400 hover:bg-rose-500/20 transition-colors cursor-pointer"
              title="Close HUD"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </header>

      {/* 2. Middle Content: Interviewer Question & AI Stealth Answer (Transparent & No Outer Scroll) */}
      <div className="flex-1 min-h-0 flex flex-col gap-2.5">
        {/* Interviewer Question Box (Compact ~110px) */}
        <div className="shrink-0">
          <QuestionDisplay
            currentQuestion={currentQuestion}
            partialTranscript={partialTranscript}
            isListening={isListening}
            audioLevel={audioLevel}
            speechStatus={speechStatus}
            isCompact={true}
            glassOpacity={glassOpacity}
          />
        </div>

        {/* AI Stealth Answer (Expanded, Fills remaining space, with internal overflow scroll) */}
        <AnswerDisplay currentAnswer={currentAnswer} glassOpacity={glassOpacity} />
      </div>

      {/* 3. Bottom Compact Manual Override Strip */}
      <footer
        style={{ backgroundColor: `rgba(10, 12, 18, ${glassOpacity / 100})` }}
        className="shrink-0 rounded-xl border border-white/10 backdrop-blur-2xl px-3 py-1.5 flex items-center justify-between gap-3 shadow-lg"
      >
        <form onSubmit={handleManualSubmit} className="flex items-center gap-2 w-full">
          <div className="flex items-center space-x-1.5 text-zinc-400 text-xs font-mono shrink-0 hidden sm:flex">
            <Radio className="w-3.5 h-3.5 text-amber-400 animate-pulse" />
            <span>Ear Active:</span>
          </div>
          <input
            type="text"
            value={manualInput}
            onChange={(e) => setManualInput(e.target.value)}
            placeholder="Type or paste question to test manually (or speak naturally into mic)..."
            className="flex-1 bg-white/[0.04] border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-amber-500 transition-colors font-mono"
            data-testid="manual-question-input"
          />
          <button
            type="submit"
            disabled={!manualInput.trim()}
            data-testid="submit-question-button"
            className="inline-flex items-center space-x-1 bg-gradient-to-r from-amber-500 to-rose-600 hover:from-amber-400 hover:to-rose-500 disabled:opacity-30 disabled:hover:from-amber-500 disabled:hover:to-rose-600 text-white font-semibold px-3 py-1.5 rounded-lg text-xs transition-colors shrink-0 cursor-pointer"
          >
            <Send className="w-3 h-3" />
            <span>Ask</span>
          </button>
        </form>
      </footer>
    </div>
  )
}
