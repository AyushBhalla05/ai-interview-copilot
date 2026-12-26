import React from 'react'
import { Mic, Volume2, Radio, CheckCircle2 } from 'lucide-react'
import type { QuestionData } from '../types/events'

interface QuestionDisplayProps {
  currentQuestion: QuestionData | null
  partialTranscript?: string
  isListening: boolean
  audioLevel?: number
  speechStatus?: string
  isCompact?: boolean
  glassOpacity?: number
}

export const QuestionDisplay: React.FC<QuestionDisplayProps> = ({
  currentQuestion,
  partialTranscript,
  isListening,
  audioLevel = 0,
  speechStatus = 'idle',
  glassOpacity = 30,
}) => {
  const isHearing = audioLevel > 5 || speechStatus === 'speaking' || speechStatus === 'sound_detected'

  return (
    <section
      style={{
        backgroundColor: `rgba(10, 12, 18, ${glassOpacity / 100})`,
      }}
      className={`rounded-2xl border transition-all duration-200 p-4 shadow-xl relative overflow-hidden backdrop-blur-2xl ${
        partialTranscript
          ? 'border-amber-500/50 shadow-amber-950/30'
          : 'border-white/10'
      }`}
    >
      {/* Top micro status bar */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center space-x-2">
          <div className={`p-1 rounded-lg border ${
            partialTranscript
              ? 'bg-amber-950/60 border-amber-500/40 text-amber-400'
              : 'bg-white/5 border-white/10 text-zinc-400'
          }`}>
            <Mic className="w-3.5 h-3.5" />
          </div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-300 font-mono">
            INTERVIEWER QUESTION
          </span>
          {currentQuestion && (
            <span className="text-[10px] font-mono font-semibold text-amber-300 bg-amber-950/60 px-2 py-0.5 rounded-full border border-amber-500/30">
              Q#{currentQuestion.sequence_number}
            </span>
          )}
        </div>

        {/* Live Ear status */}
        {isListening && (
          <div className="flex items-center space-x-2 text-xs">
            <span
              className={`h-2 w-2 rounded-full ${
                isHearing
                  ? 'bg-emerald-400 animate-ping'
                  : speechStatus === 'error'
                  ? 'bg-rose-400 animate-pulse'
                  : 'bg-amber-400 animate-pulse'
              }`}
            />
            <span className={`text-[11px] font-mono ${isHearing ? 'text-emerald-300 font-medium' : 'text-zinc-400'}`}>
              {speechStatus === 'speaking' || audioLevel > 8
                ? 'Speaking...'
                : isHearing
                ? 'Voice Detected'
                : 'Listening...'}
            </span>
          </div>
        )}
      </div>

      {/* Main Question Content (Compact) */}
      <div className="min-h-[48px] flex items-center">
        {partialTranscript ? (
          <div className="w-full space-y-1">
            <div className="flex items-center justify-between text-[11px] font-mono text-amber-400">
              <span className="flex items-center gap-1 font-semibold">
                <Radio className="w-3 h-3 animate-pulse" />
                Live Transcribing...
              </span>
              <span className="text-zinc-400 flex items-center gap-1">
                <Volume2 className="w-3 h-3 text-amber-400" />
                {audioLevel}%
              </span>
            </div>
            <p
              className="text-lg sm:text-xl italic text-white leading-snug font-normal"
              data-testid="partial-transcript"
            >
              "{partialTranscript}"
              <span className="inline-block w-1.5 h-5 ml-1 bg-amber-400 animate-pulse align-middle" />
            </p>
          </div>
        ) : currentQuestion ? (
          <div className="w-full">
            <p
              className="text-lg sm:text-xl font-semibold text-zinc-100 leading-snug tracking-tight"
              data-testid="finalized-question"
            >
              "{currentQuestion.transcript}"
            </p>
          </div>
        ) : (
          <div className="w-full py-1">
            <p className="text-sm text-zinc-400 font-normal">
              {isListening
                ? '🎙️ Continuous Ear is active. When the interviewer speaks, speech will transcribe here live.'
                : 'Microphone is idle.'}
            </p>
            {isListening && isHearing && (
              <p className="text-xs text-amber-400 font-mono mt-0.5 animate-pulse">
                🎙️ Sound detected! Finalizing on 1.2s pause...
              </p>
            )}
          </div>
        )}
      </div>

      {/* Micro metadata footer */}
      {currentQuestion && (
        <div className="mt-2 pt-2 border-t border-white/5 flex items-center justify-between text-[10px] text-zinc-500 font-mono">
          <div className="flex items-center space-x-1.5 text-emerald-400">
            <CheckCircle2 className="w-3 h-3" />
            <span>Finalized</span>
          </div>
          <span>Confidence: {(currentQuestion.confidence * 100).toFixed(0)}%</span>
        </div>
      )}
    </section>
  )
}


