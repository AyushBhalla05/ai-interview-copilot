import React from 'react'
import type { SourceMetadataItem } from '../types/events'

interface SourceListProps {
  sources: SourceMetadataItem[]
}

export const SourceList: React.FC<SourceListProps> = ({ sources }) => {
  if (!sources || sources.length === 0) {
    return null
  }

  return (
    <div className="mt-6 pt-4 border-t border-slate-800" data-testid="sources-section">
      <div className="flex items-center space-x-2 mb-3">
        <svg
          className="w-3.5 h-3.5 text-indigo-400"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1"
          />
        </svg>
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 font-mono">
          VERIFIED SOURCES (EXA)
        </span>
        <span className="text-[10px] bg-indigo-950 text-indigo-300 border border-indigo-800 px-1.5 py-0.2 rounded">
          {sources.length}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        {sources.map((src, index) => (
          <a
            key={index}
            href={src.url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex flex-col justify-between p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 hover:border-indigo-500/50 hover:bg-slate-900 transition-all text-left group"
          >
            <div className="flex items-start justify-between gap-2">
              <span className="text-xs font-medium text-slate-200 group-hover:text-cyan-300 line-clamp-1">
                {src.title || src.domain || 'Source Reference'}
              </span>
              {src.is_authoritative && (
                <span className="text-[9px] uppercase font-bold tracking-tight bg-emerald-950/80 text-emerald-400 border border-emerald-800/80 px-1.5 py-0.5 rounded whitespace-nowrap">
                  Authoritative
                </span>
              )}
            </div>
            <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500 font-mono">
              <span className="truncate">{src.domain}</span>
              {src.published_date && <span>{src.published_date.slice(0, 10)}</span>}
            </div>
          </a>
        ))}
      </div>
    </div>
  )
}
