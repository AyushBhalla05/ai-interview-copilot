import React, { useState } from 'react'
import { Sparkles, Copy, Check, Zap, Clock, ShieldCheck, Terminal } from 'lucide-react'
import type { AnswerData } from '../types/events'
import { SourceList } from './SourceList'

interface AnswerDisplayProps {
  currentAnswer: AnswerData | null
  glassOpacity?: number
}

export const AnswerDisplay: React.FC<AnswerDisplayProps> = ({ currentAnswer, glassOpacity = 30 }) => {
  const [copied, setCopied] = useState(false)

  const handleCopy = () => {
    if (!currentAnswer?.text) return
    navigator.clipboard.writeText(currentAnswer.text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <section
      style={{
        backgroundColor: `rgba(10, 12, 18, ${glassOpacity / 100})`,
      }}
      className={`rounded-2xl border transition-all duration-200 p-4 shadow-xl relative overflow-hidden backdrop-blur-2xl flex-1 flex flex-col min-h-0 ${
        currentAnswer?.is_streaming
          ? 'border-amber-500/50 shadow-amber-950/20'
          : 'border-white/10'
      }`}
    >
      {/* Top Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5 shrink-0">
        <div className="flex items-center space-x-2">
          <div className="p-1 rounded-lg bg-amber-950/60 border border-amber-500/40 text-amber-400">
            <Sparkles className="w-3.5 h-3.5" />
          </div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-300 font-mono">
            AI STEALTH ANSWER
          </span>
          <span className="text-[10px] font-mono text-purple-300 bg-purple-950/60 px-2 py-0.5 rounded-full border border-purple-500/30">
            NVIDIA NIM (meta/llama-3.2-11b)
          </span>
        </div>

        {/* Latency & Telemetry Badges + Copy Button */}
        <div className="flex items-center space-x-2 text-xs font-mono text-zinc-400">
          {currentAnswer?.ttft_ms !== undefined && currentAnswer.ttft_ms > 0 && (
            <span className="inline-flex items-center gap-1 text-amber-400 bg-amber-950/40 border border-amber-500/20 px-2 py-0.5 rounded-md text-[10px]">
              <Zap className="w-3 h-3 text-amber-400" />
              TTFT: {currentAnswer.ttft_ms.toFixed(0)}ms
            </span>
          )}
          {currentAnswer?.total_latency_ms !== undefined && currentAnswer.total_latency_ms > 0 && (
            <span className="inline-flex items-center gap-1 text-zinc-300 bg-white/5 px-2 py-0.5 rounded-md text-[10px]">
              <Clock className="w-3 h-3 text-zinc-400" />
              Total: {currentAnswer.total_latency_ms.toFixed(0)}ms
            </span>
          )}
          {currentAnswer?.is_streaming && (
            <span className="text-amber-400 font-sans font-medium flex items-center gap-1 text-[10px] bg-amber-950/60 border border-amber-500/30 px-2 py-0.5 rounded-full">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-400 animate-ping" />
              Streaming...
            </span>
          )}
          {currentAnswer?.is_completed && (
            <span className="text-emerald-400 text-[10px] font-mono font-medium flex items-center gap-1 bg-emerald-950/60 border border-emerald-500/30 px-2 py-0.5 rounded-full">
              <ShieldCheck className="w-3 h-3" />
              Verified
            </span>
          )}

          {/* Copy Button */}
          {currentAnswer?.text && (
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-zinc-200 hover:text-white border border-white/10 transition-colors text-[10px] font-sans font-medium cursor-pointer"
              title="Copy answer to clipboard"
            >
              {copied ? (
                <>
                  <Check className="w-3 h-3 text-emerald-400" />
                  <span className="text-emerald-400">Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3 h-3" />
                  <span>Copy</span>
                </>
              )}
            </button>
          )}
        </div>
      </div>

      {/* Answer Content (Internally scrollable, no page scroll) */}
      <div className="flex-1 overflow-y-auto pr-1 min-h-[140px] text-zinc-100 text-sm sm:text-base leading-relaxed">
        {currentAnswer && currentAnswer.text ? (
          <div
            className="whitespace-pre-wrap font-sans text-zinc-100 selection:bg-amber-500/30 leading-relaxed"
            data-testid="streaming-answer"
          >
            {currentAnswer.text}
            {currentAnswer.is_streaming && <span className="animate-cursor-blink" />}
          </div>
        ) : currentAnswer?.is_streaming ? (
          <div className="flex items-center space-x-2 text-amber-400 italic text-sm py-4">
            <span className="h-2 w-2 rounded-full bg-amber-400 animate-ping" />
            <span>Formulating crisp interview answer...</span>
            <span className="animate-cursor-blink" />
          </div>
        ) : (
          <div className="text-xs sm:text-sm text-zinc-500 flex flex-col items-center justify-center h-full min-h-[120px] border border-dashed border-white/5 rounded-xl p-4 text-center">
            <Terminal className="w-5 h-5 text-zinc-600 mb-1.5" />
            <p>Real-time spoken answers will stream here as soon as the interviewer finishes a question.</p>
            <p className="text-[11px] text-zinc-600 mt-0.5 font-mono">Answers are optimized for concise, authoritative verbal delivery.</p>
          </div>
        )}
      </div>

      {/* Sources list if search occurred */}
      {currentAnswer && currentAnswer.sources && currentAnswer.sources.length > 0 && (
        <div className="shrink-0 mt-2 pt-2 border-t border-white/5">
          <SourceList sources={currentAnswer.sources} />
        </div>
      )}
    </section>
  )
}


