import React from 'react'
import {
  Zap,
  ShieldCheck,
  Mic,
  Activity,
  Sparkles,
  ArrowRight,
  Flame,
  Radio,
  Cpu,
  Globe2,
  CheckCircle,
} from 'lucide-react'

interface LandingPageProps {
  onNavigateToSetup: () => void
}

export const LandingPage: React.FC<LandingPageProps> = ({ onNavigateToSetup }) => {
  return (
    <div className="space-y-12 py-4">
      {/* Hero Section */}
      <div className="relative rounded-3xl border border-white/10 bg-gradient-to-b from-[#11131c]/95 via-[#0e1017]/90 to-[#08090d]/95 p-8 sm:p-14 shadow-2xl backdrop-blur-3xl overflow-hidden text-center sm:text-left">
        {/* Ambient lighting glows */}
        <div className="absolute -top-32 -left-32 w-96 h-96 bg-amber-500/10 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute top-1/2 -right-32 w-96 h-96 bg-purple-600/15 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute -bottom-32 left-1/3 w-96 h-96 bg-rose-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10 max-w-4xl mx-auto sm:mx-0">
          {/* Stealth Copilot Badge */}
          <div className="inline-flex items-center space-x-2 px-4 py-1.5 rounded-full bg-amber-950/60 border border-amber-500/30 text-amber-300 text-xs font-mono font-medium mb-6 shadow-inner">
            <Sparkles className="w-3.5 h-3.5 text-amber-400 animate-spin" style={{ animationDuration: '6s' }} />
            <span>REAL-TIME STEALTH AI INTERVIEW COPILOT</span>
            <span className="h-1.5 w-1.5 rounded-full bg-amber-400 animate-pulse" />
          </div>

          {/* Main Title */}
          <h1 className="text-4xl sm:text-6xl font-black tracking-tight text-white leading-tight">
            DIDI MADAT KARO MERI
          </h1>

          <p className="mt-4 text-base sm:text-xl text-zinc-300 font-normal leading-relaxed max-w-2xl">
            The high-frequency stealth AI assistant built specifically for live technical interviews. Listens continuously to interviewer speech, auto-detects question completions, and streams accurate spoken answers in <span className="text-amber-400 font-bold">565 milliseconds</span>.
          </p>

          {/* Primary Action Buttons */}
          <div className="mt-8 flex flex-wrap items-center justify-center sm:justify-start gap-4">
            <button
              type="button"
              onClick={onNavigateToSetup}
              className="group inline-flex items-center space-x-3 px-8 py-4 rounded-2xl font-bold text-white bg-gradient-to-r from-amber-500 via-rose-600 to-purple-600 hover:from-amber-400 hover:via-rose-500 hover:to-purple-500 shadow-xl shadow-amber-500/25 hover:shadow-amber-500/40 hover:scale-[1.02] active:scale-[0.98] transition-all duration-200 cursor-pointer"
            >
              <Flame className="w-5 h-5 text-amber-200" />
              <span>Launch Interview Session</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </button>

            <a
              href="#benchmarks"
              className="inline-flex items-center space-x-2 px-6 py-4 rounded-2xl font-medium text-sm text-zinc-300 hover:text-white bg-zinc-900/80 hover:bg-zinc-800/80 border border-white/10 transition-colors"
            >
              <span>Explore Benchmarks & Specs</span>
            </a>
          </div>
        </div>

        {/* 4 Core Performance & Accuracy Cards */}
        <div id="benchmarks" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-12 relative z-10">
          {/* Card 1: 565ms TTFT */}
          <div className="rounded-2xl border border-white/10 bg-[#141724]/70 p-6 hover:border-amber-500/40 transition-all backdrop-blur-md group">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-mono uppercase text-zinc-400 tracking-wider">Top Speed (TTFT)</span>
              <div className="p-2 rounded-xl bg-amber-950/80 border border-amber-500/30 text-amber-400">
                <Zap className="w-4 h-4" />
              </div>
            </div>
            <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
              565<span className="text-sm font-normal text-amber-400 font-sans">ms</span>
            </div>
            <p className="mt-2 text-xs text-zinc-400 leading-relaxed">
              Sub-second Time-To-First-Token live streaming powered by NVIDIA NIM TensorRT-LLM.
            </p>
          </div>

          {/* Card 2: Dual-Engine Accuracy */}
          <div className="rounded-2xl border border-white/10 bg-[#141724]/70 p-6 hover:border-purple-500/40 transition-all backdrop-blur-md group">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-mono uppercase text-zinc-400 tracking-wider">Top Accuracy</span>
              <div className="p-2 rounded-xl bg-purple-950/80 border border-purple-500/30 text-purple-400">
                <ShieldCheck className="w-4 h-4" />
              </div>
            </div>
            <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
              Dual<span className="text-sm font-normal text-purple-400 font-sans">-Engine</span>
            </div>
            <p className="mt-2 text-xs text-zinc-400 leading-relaxed">
              Deterministic 0.35ms Static CS Router + Live Exa Web Search to prevent hallucinations.
            </p>
          </div>

          {/* Card 3: Continuous Ear */}
          <div className="rounded-2xl border border-white/10 bg-[#141724]/70 p-6 hover:border-emerald-500/40 transition-all backdrop-blur-md group">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-mono uppercase text-zinc-400 tracking-wider">Continuous Ear</span>
              <div className="p-2 rounded-xl bg-emerald-950/80 border border-emerald-500/30 text-emerald-400">
                <Mic className="w-4 h-4" />
              </div>
            </div>
            <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
              60<span className="text-sm font-normal text-emerald-400 font-sans">FPS Equalizer</span>
            </div>
            <p className="mt-2 text-xs text-zinc-400 leading-relaxed">
              Auto-finalizes questions on 1.2s silence pauses without requiring manual clicks.
            </p>
          </div>

          {/* Card 4: Interruption Handling */}
          <div className="rounded-2xl border border-white/10 bg-[#141724]/70 p-6 hover:border-rose-500/40 transition-all backdrop-blur-md group">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-mono uppercase text-zinc-400 tracking-wider">Interruption</span>
              <div className="p-2 rounded-xl bg-rose-950/80 border border-rose-500/30 text-rose-400">
                <Activity className="w-4 h-4" />
              </div>
            </div>
            <div className="text-3xl font-extrabold text-white tracking-tight font-mono flex items-baseline gap-1">
              Instant<span className="text-sm font-normal text-rose-400 font-sans">Cancel</span>
            </div>
            <p className="mt-2 text-xs text-zinc-400 leading-relaxed">
              Graceful stream cancellation when interviewer interrupts with follow-up questions.
            </p>
          </div>
        </div>
      </div>

      {/* How It Works (3 Steps) */}
      <div className="rounded-3xl border border-white/10 bg-[#0e1017]/80 p-8 sm:p-10 backdrop-blur-2xl">
        <div className="text-center max-w-xl mx-auto mb-10">
          <span className="text-[11px] font-mono uppercase tracking-wider text-amber-400 font-semibold">
            WORKFLOW & EXECUTION
          </span>
          <h2 className="text-2xl sm:text-3xl font-black text-white tracking-tight mt-1">
            How DIDI MADAT KARO MERI Works
          </h2>
          <p className="text-xs sm:text-sm text-zinc-400 mt-2">
            Designed for live high-stakes interviews with zero distraction and automated speech intelligence.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Step 1 */}
          <div className="rounded-2xl border border-white/5 bg-[#141724]/60 p-6 relative">
            <div className="w-8 h-8 rounded-xl bg-amber-500/20 text-amber-400 font-bold font-mono text-sm flex items-center justify-center mb-4">
              01
            </div>
            <h3 className="font-bold text-white text-base">Setup Role & Paste JD</h3>
            <p className="text-xs text-zinc-400 mt-2 leading-relaxed">
              Click Start Session to input your target role and paste the job description so the AI aligns terminology and answers with the company's expectations.
            </p>
          </div>

          {/* Step 2 */}
          <div className="rounded-2xl border border-white/5 bg-[#141724]/60 p-6 relative">
            <div className="w-8 h-8 rounded-xl bg-rose-500/20 text-rose-400 font-bold font-mono text-sm flex items-center justify-center mb-4">
              02
            </div>
            <h3 className="font-bold text-white text-base">Click "Get Job" to Activate Ear</h3>
            <p className="text-xs text-zinc-400 mt-2 leading-relaxed">
              Once you click Get Job, the system initializes the continuous 16kHz Web Audio stream with 60 FPS audio metering and multi-dialect speech recognition.
            </p>
          </div>

          {/* Step 3 */}
          <div className="rounded-2xl border border-white/5 bg-[#141724]/60 p-6 relative">
            <div className="w-8 h-8 rounded-xl bg-purple-500/20 text-purple-400 font-bold font-mono text-sm flex items-center justify-center mb-4">
              03
            </div>
            <h3 className="font-bold text-white text-base">Hands-Free Spoken Answers</h3>
            <p className="text-xs text-zinc-400 mt-2 leading-relaxed">
              As the interviewer speaks, the live transcript renders in real-time. On pause, NVIDIA NIM streams structured bullet-point answers with sub-second latency.
            </p>
          </div>
        </div>

        {/* CTA to shift to setup page */}
        <div className="mt-8 pt-8 border-t border-white/5 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center space-x-2 text-xs text-zinc-400">
            <CheckCircle className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>Ready to practice with real-time speech interception?</span>
          </div>
          <button
            type="button"
            onClick={onNavigateToSetup}
            className="inline-flex items-center space-x-2 px-6 py-3 rounded-xl font-bold text-xs text-white bg-gradient-to-r from-amber-500 to-rose-600 hover:from-amber-400 hover:to-rose-500 shadow-md shadow-amber-500/20 transition-all cursor-pointer"
          >
            <span>Proceed to Role & JD Setup</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Technical Telemetry Ribbon */}
      <div className="rounded-2xl border border-white/5 bg-[#0e1017]/60 px-6 py-4 flex flex-wrap items-center justify-between gap-4 text-xs font-mono text-zinc-400">
        <div className="flex items-center space-x-2">
          <Cpu className="w-4 h-4 text-purple-400" />
          <span>LLM Engine: <strong className="text-zinc-200">NVIDIA NIM (meta/llama-3.2-11b)</strong></span>
        </div>
        <div className="flex items-center space-x-2">
          <Globe2 className="w-4 h-4 text-amber-400" />
          <span>Search Engine: <strong className="text-zinc-200">Exa Neural Web Search</strong></span>
        </div>
        <div className="flex items-center space-x-2">
          <Radio className="w-4 h-4 text-emerald-400" />
          <span>Ingest Audio: <strong className="text-zinc-200">16kHz Mono PCM Web Audio</strong></span>
        </div>
        <div className="flex items-center space-x-1.5 text-emerald-400">
          <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>Live Benchmarked Latency: &lt;600ms</span>
        </div>
      </div>
    </div>
  )
}
