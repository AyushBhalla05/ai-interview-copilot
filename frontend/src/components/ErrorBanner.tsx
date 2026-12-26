import React from 'react'

interface ErrorBannerProps {
  message: string | null
  onDismiss?: () => void
}

export const ErrorBanner: React.FC<ErrorBannerProps> = ({ message, onDismiss }) => {
  if (!message) return null

  return (
    <div
      className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-rose-300 flex items-start justify-between shadow-lg shadow-rose-950/20 text-sm"
      data-testid="error-banner"
    >
      <div className="flex items-start space-x-3">
        <svg
          className="w-5 h-5 text-rose-400 shrink-0 mt-0.5"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
          />
        </svg>
        <div>
          <h4 className="font-semibold text-rose-200 text-xs uppercase tracking-wider font-mono">
            System Notice
          </h4>
          <p className="mt-0.5 text-xs text-rose-300">{message}</p>
        </div>
      </div>
      {onDismiss && (
        <button
          onClick={onDismiss}
          className="text-rose-400 hover:text-rose-200 text-xs px-2 py-1 rounded"
        >
          ✕
        </button>
      )}
    </div>
  )
}
