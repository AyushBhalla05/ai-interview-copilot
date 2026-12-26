import React from 'react'
import {
  Zap,
  ShieldCheck,
  Mic,
  Cpu,
  Sparkles,
  ArrowRight,
  Globe2,
  Activity,
  CheckCircle2,
  Layers,
  Flame,
} from 'lucide-react'

interface HeroOverviewProps {
  onStartSession: (role?: string) => void
  isSessionActive: boolean
  jobRole: string
  onSelectRole: (role: string) => void
}

export const HeroOverview: React.FC<HeroOverviewProps> = ({
  onStartSession,
  isSessionActive,
  jobRole,
  onSelectRole,
}) => {
  const quickRoles = [
    { title: 'Fullstack Engineer', icon: '💻', desc: 'React, Node, TypeScript, System Architecture' },
    { title: 'Frontend Specialist', icon: '🎨', desc: 'React 19, Tailwind, Next.js, Web Performance' },
    { title: 'Backend / Systems', icon: '⚙️', desc: 'Python, Distributed Systems, Redis, Concurrency' },
    { title: 'AI / ML Engineer', icon: '🤖', desc: 'PyTorch, LLMs, RAG, NVIDIA TensorRT, Fine-tuning' },
  ]

  return (
    <div className="space-y-8">
      {/* Hero Banner with Glow & Cyber Glassmorphism */}
      <div className="relative overflow-hidden rounded-3xl border border-cyan-500/20 bg-gradient-to-b from-slate-900/90 via-slate-900/60 to-slate-950/80 p-8 sm:p-10 shadow-2xl backdrop-blur-2xl">
        {/* Ambient background glow elements */}
        <div className="absolute -top-24 -left-24 h-72 w-72 rounded-full bg-cyan-500/10 blur-3xl pointer-events-none" />
        <div className="absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-indigo-500/15 blur-3xl pointer-events-none" />
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 h-96 w-96 rounded-full bg-fuchsia-500/5 blur-3xl pointer-events-none" />

        <div className="relative z-10">
          {/* Tagline Badge */}
          <div className="inline-flex items-center space-x-2 px-3.5 py-1.5 rounded-full bg-cyan-950/80 border border-cyan-500/30 text-cyan-300 text-xs font-mono font-medium mb-6 shadow-inner">
            <Sparkles className="w-3.5 h-3.5 text-cyan-400 animate-spin" style={{ animationDuration: '4s' }} />
            <span>STEALTH REAL-TIME AI INTERVIEW COPILOT</span>
            <span className="h-1.5 w-1.5 rounded-full bg-cyan-400 animate-pulse" />
          </div>

          {/* Main Title */}
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
            <div>
              <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-white leading-tight">
                DIDI MADAT KARO MERI
              </h1>
              <p className="mt-3 text-base sm:text-lg text-slate-300 max-w-2xl font-normal leading-relaxed">
                Your high-speed stealth AI assistant for technical interviews. Listens to interviewer questions in real-time, cross-verifies facts with live web search, and streams optimal answers with <span className="text-cyan-400 font-semibold">sub-second latency</span>.
              </p>
            </div>

            {/* Quick Launch Button */}
            {!isSessionActive ? (
              <button
                type="button"
                onClick={() => onStartSession(jobRole)}
                className="group relative inline-flex items-center justify-center px-7 py-3.5 rounded-xl font-semibold text-white bg-gradient-to-r from-cyan-500 via-indigo-600 to-fuchsia-600 hover:from-cyan-400 hover:via-indigo-500 hover:to-fuchsia-500 shadow-lg shadow-indigo-500/30 hover:shadow-cyan-500/40 hover:scale-[1.02] active:scale-[0.98] transition-all duration-200 shrink-0"
              >
                <span className="flex items-center space-x-2 text-sm sm:text-base">
                  <Flame className="w-5 h-5 text-amber-300 animate-pulse" />
                  <span>Start Practice Session</span>
                  <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
                </span>
              </button>
            ) : (
              <div className="inline-flex items-center space-x-2.5 px-5 py-3 rounded-xl bg-emerald-950/70 border border-emerald-500/40 text-emerald-300 text-sm font-medium shadow-lg shadow-emerald-950/50">
                <span className="h-2.5 w-2.5 rounded-full bg-emerald-400 animate-ping" />
                <span>Session Active • Listening to Interviewer</span>
              </div>
            )}
          </div>

          {/* Real-time Architecture & Benchmark Stat Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-8">
            {/* Stat 1: Top Response Time */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 hover:border-cyan-500/40 transition-colors backdrop-blur-md relative overflow-hidden group">
              <div className="absolute top-0 right-0 w-24 h-24 bg-cyan-500/5 rounded-full blur-xl group-hover:bg-cyan-500/10 transition-colors" />
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-mono uppercase text-slate-400 tracking-wider">Top Speed (TTFT)</span>
                <div className="p-2 rounded-lg bg-cyan-950/80 border border-cyan-500/30 text-cyan-400">
                  <Zap className="w-4 h-4" />
                </div>
              </div>
              <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
                565<span className="text-sm font-normal text-cyan-400 font-sans">ms</span>
              </div>
              <p className="mt-1.5 text-xs text-slate-400 leading-relaxed">
                Sub-second time-to-first-token live streaming via NVIDIA NIM TensorRT-LLM engine.
              </p>
            </div>

            {/* Stat 2: Top Accuracy & Anti-Hallucination */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 hover:border-indigo-500/40 transition-colors backdrop-blur-md relative overflow-hidden group">
              <div className="absolute top-0 right-0 w-24 h-24 bg-indigo-500/5 rounded-full blur-xl group-hover:bg-indigo-500/10 transition-colors" />
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-mono uppercase text-slate-400 tracking-wider">Top Accuracy</span>
                <div className="p-2 rounded-lg bg-indigo-950/80 border border-indigo-500/30 text-indigo-400">
                  <ShieldCheck className="w-4 h-4" />
                </div>
              </div>
              <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
                Dual<span className="text-sm font-normal text-indigo-400 font-sans">-Engine</span>
              </div>
              <p className="mt-1.5 text-xs text-slate-400 leading-relaxed">
                Deterministic Freshness Routing + Exa Live Neural Web Citations for real-time facts.
              </p>
            </div>

            {/* Stat 3: Continuous Ear & Speech Engine */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 hover:border-emerald-500/40 transition-colors backdrop-blur-md relative overflow-hidden group">
              <div className="absolute top-0 right-0 w-24 h-24 bg-emerald-500/5 rounded-full blur-xl group-hover:bg-emerald-500/10 transition-colors" />
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-mono uppercase text-slate-400 tracking-wider">Continuous Ear</span>
                <div className="p-2 rounded-lg bg-emerald-950/80 border border-emerald-500/30 text-emerald-400">
                  <Mic className="w-4 h-4" />
                </div>
              </div>
              <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
                60<span className="text-sm font-normal text-emerald-400 font-sans">FPS Equalizer</span>
              </div>
              <p className="mt-1.5 text-xs text-slate-400 leading-relaxed">
                Zero-click auto question submission on 1.2s pause with multi-dialect speech support.
              </p>
            </div>

            {/* Stat 4: Interruption Handling */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 hover:border-fuchsia-500/40 transition-colors backdrop-blur-md relative overflow-hidden group">
              <div className="absolute top-0 right-0 w-24 h-24 bg-fuchsia-500/5 rounded-full blur-xl group-hover:bg-fuchsia-500/10 transition-colors" />
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-mono uppercase text-slate-400 tracking-wider">Interruption</span>
                <div className="p-2 rounded-lg bg-fuchsia-950/80 border border-fuchsia-500/30 text-fuchsia-400">
                  <Activity className="w-4 h-4" />
                </div>
              </div>
              <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
                Instant<span className="text-sm font-normal text-fuchsia-400 font-sans">Switch</span>
              </div>
              <p className="mt-1.5 text-xs text-slate-400 leading-relaxed">
                Graceful stream cancellation when interviewer interrupts with a follow-up question.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Target Interview Role Selector Cards (when session not yet started) */}
      {!isSessionActive && (
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/60 p-6 backdrop-blur-xl">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <Layers className="w-4 h-4 text-cyan-400" />
                Choose Target Interview Role
              </h2>
              <p className="text-xs text-slate-400">
                The AI will tailor interview answers and terminology specifically for this domain.
              </p>
            </div>
            <span className="text-xs font-mono text-cyan-400 bg-cyan-950/60 px-2.5 py-1 rounded border border-cyan-800/40">
              Active: {jobRole}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {quickRoles.map((role) => {
              const isSelected = jobRole === role.title
              return (
                <button
                  key={role.title}
                  type="button"
                  onClick={() => onSelectRole(role.title)}
                  className={`p-4 rounded-xl text-left transition-all border ${
                    isSelected
                      ? 'bg-cyan-950/40 border-cyan-500/60 shadow-md shadow-cyan-950/50'
                      : 'bg-slate-950/50 border-slate-800 hover:border-slate-700 hover:bg-slate-900/50'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xl">{role.icon}</span>
                    {isSelected && <CheckCircle2 className="w-4 h-4 text-cyan-400" />}
                  </div>
                  <h3 className="font-semibold text-sm text-slate-100 mt-2">{role.title}</h3>
                  <p className="text-xs text-slate-400 mt-1 line-clamp-2">{role.desc}</p>
                </button>
              )
            })}
          </div>
        </div>
      )}

      {/* Live System Pipeline Telemetry Bar */}
      <div className="rounded-xl border border-slate-800/70 bg-slate-900/40 px-5 py-3.5 flex flex-wrap items-center justify-between gap-4 text-xs font-mono text-slate-400">
        <div className="flex items-center space-x-2">
          <Cpu className="w-4 h-4 text-indigo-400" />
          <span>LLM Engine: <strong className="text-slate-200">NVIDIA NIM (meta/llama-3.2-11b)</strong></span>
        </div>
        <div className="flex items-center space-x-2">
          <Globe2 className="w-4 h-4 text-cyan-400" />
          <span>Search Engine: <strong className="text-slate-200">Exa Neural Web Search</strong></span>
        </div>
        <div className="flex items-center space-x-2">
          <Mic className="w-4 h-4 text-emerald-400" />
          <span>Audio Ingest: <strong className="text-slate-200">16kHz Mono PCM Web Audio</strong></span>
        </div>
        <div className="flex items-center space-x-1.5 text-emerald-400">
          <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>Pipeline Latency: &lt;600ms</span>
        </div>
      </div>
    </div>
  )
}
