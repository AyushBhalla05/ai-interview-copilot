import React, { useState, useEffect } from 'react'
import { Header } from './components/Header'
import { LandingPage } from './components/LandingPage'
import { JobSetupPage } from './components/JobSetupPage'
import { LiveInterviewArena } from './components/LiveInterviewArena'
import { ErrorBanner } from './components/ErrorBanner'
import { useInterviewSession } from './hooks/useInterviewSession'

export type AppView = 'landing' | 'onboarding' | 'live'

export const App: React.FC = () => {
  const {
    sessionState,
    sessionId,
    jobRole,
    isListening,
    isMicCapturing,
    audioLevel,
    speechStatus,
    speechLanguage,
    currentQuestion,
    partialTranscript,
    currentAnswer,
    searchQuery,
    errorMessage,
    startSession,
    endSession,
    changeLanguage,
    restartSpeech,
    submitQuestion,
    reconnect,
  } = useInterviewSession()

  const [currentView, setCurrentView] = useState<AppView>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search)
      const roleParam = params.get('role')
      if (roleParam) return 'live'
    }
    return 'landing'
  })
  const [activeJobProfile, setActiveJobProfile] = useState<string>(jobRole)

  const isSessionActive =
    sessionState === 'LISTENING' ||
    sessionState === 'QUESTION' ||
    sessionState === 'SEARCHING' ||
    sessionState === 'THINKING' ||
    sessionState === 'ANSWER'

  // Automatically transition to live arena if a session becomes active
  useEffect(() => {
    if (isSessionActive) {
      setCurrentView('live')
    }
  }, [isSessionActive])

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search)
      const roleParam = params.get('role')

      if (roleParam) {
        setActiveJobProfile(roleParam)
        startSession(roleParam)
        setCurrentView('live')
      }
    }
  }, [])

  const handleNavigateToSetup = () => {
    setCurrentView('onboarding')
    if (typeof window !== 'undefined' && window.scrollTo) {
      try { window.scrollTo({ top: 0, behavior: 'smooth' }) } catch {}
    }
  }

  const handleNavigateToLanding = () => {
    if (isSessionActive) {
      endSession()
    }
    setCurrentView('landing')
    if (typeof window !== 'undefined' && window.scrollTo) {
      try { window.scrollTo({ top: 0, behavior: 'smooth' }) } catch {}
    }
  }

  const handleStartSession = async (fullRoleContext: string) => {
    const isPyWebView = typeof window !== 'undefined' && Boolean((window as any).pywebview)

    if (isPyWebView) {
      // Running directly inside Desktop Floating HUD
      setActiveJobProfile(fullRoleContext)
      startSession(fullRoleContext)
      setCurrentView('live')
    } else {
      // Running in Chrome browser: launch the floating HUD and transfer session to it!
      try {
        const url = window.location?.origin ? `${window.location.origin}/api/stealth/launch` : 'http://localhost:8000/api/stealth/launch'
        await fetch(url, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ role: fullRoleContext }),
        })
      } catch (err) {
        console.warn('Auto-launching stealth overlay:', err)
      }
      // Also start in Chrome as preview
      setActiveJobProfile(fullRoleContext)
      startSession(fullRoleContext)
      setCurrentView('live')
    }

    if (typeof window !== 'undefined' && window.scrollTo) {
      try { window.scrollTo({ top: 0, behavior: 'smooth' }) } catch {}
    }
  }

  const handleEndSession = () => {
    endSession()
    setCurrentView('landing')
    if (typeof window !== 'undefined' && window.scrollTo) {
      try { window.scrollTo({ top: 0, behavior: 'smooth' }) } catch {}
    }
  }

  const isPyWebView = typeof window !== 'undefined' && Boolean((window as any).pywebview)
  const isHudMode = typeof window !== 'undefined' && (window.location.search.includes('mode=hud') || isPyWebView)
  const isInLiveArena = currentView === 'live' || isSessionActive

  // Only the Live Stealth Arena IN HUD mode is transparent glass; in Chrome it is solid obsidian dark!
  useEffect(() => {
    if (typeof document !== 'undefined') {
      if (isInLiveArena && isHudMode) {
        document.documentElement.style.backgroundColor = 'transparent'
        document.body.style.backgroundColor = 'transparent'
      } else {
        document.documentElement.style.backgroundColor = '#08090d'
        document.body.style.backgroundColor = '#08090d'
      }
    }
  }, [isInLiveArena, isHudMode])

  return (
    <div
      className={`min-h-screen text-zinc-100 flex flex-col font-sans selection:bg-amber-500/20 selection:text-amber-200 transition-colors duration-200 ${
        isInLiveArena && isHudMode
          ? 'h-screen max-h-screen overflow-hidden bg-transparent'
          : isInLiveArena
          ? 'h-screen max-h-screen overflow-hidden bg-[#08090d]'
          : 'bg-[#08090d]'
      }`}
    >
      {/* Top Navbar Header - Only on Landing and Setup, HIDDEN in Live Arena to remove clutter! */}
      {!isInLiveArena && (
        <Header
          sessionState={sessionState}
          sessionId={sessionId}
          jobRole={activeJobProfile || jobRole}
          currentView={currentView}
          isMicCapturing={isMicCapturing}
          audioLevel={audioLevel}
          speechLanguage={speechLanguage}
          onChangeLanguage={changeLanguage}
          onRestartSpeech={restartSpeech}
          onNavigateToSetup={handleNavigateToSetup}
          onNavigateToLanding={handleNavigateToLanding}
          onEndSession={handleEndSession}
          onReconnect={reconnect}
        />
      )}

      {/* Main View Area */}
      <main className={`flex-1 w-full ${isInLiveArena ? 'h-screen max-h-screen overflow-hidden p-0' : 'max-w-6xl mx-auto px-4 sm:px-8 py-6 space-y-6'}`}>
        {/* Global Error Notice (if error occurs outside arena) */}
        {!isInLiveArena && <ErrorBanner message={errorMessage} />}
        {isInLiveArena && errorMessage && (
          <div className="fixed bottom-16 left-4 right-4 z-50">
            <ErrorBanner message={errorMessage} />
          </div>
        )}

        {/* View 1: System Presentation & Benchmarks Landing Page */}
        {currentView === 'landing' && !isSessionActive && (
          <LandingPage onNavigateToSetup={handleNavigateToSetup} />
        )}

        {/* View 2: Role & Job Description Onboarding Page */}
        {currentView === 'onboarding' && !isSessionActive && (
          <JobSetupPage
            initialRole={jobRole}
            speechLanguage={speechLanguage}
            onChangeLanguage={changeLanguage}
            onBack={handleNavigateToLanding}
            onStartSession={handleStartSession}
          />
        )}

        {/* View 3: Single-Screen Transparent Live Stealth Arena Cockpit */}
        {isInLiveArena && (
          <LiveInterviewArena
            sessionState={sessionState}
            sessionId={sessionId}
            jobRole={activeJobProfile || jobRole}
            isListening={isListening}
            isMicCapturing={isMicCapturing}
            audioLevel={audioLevel}
            speechStatus={speechStatus}
            speechLanguage={speechLanguage}
            currentQuestion={currentQuestion}
            partialTranscript={partialTranscript}
            currentAnswer={currentAnswer}
            searchQuery={searchQuery}
            onEndSession={handleEndSession}
            onRestartSpeech={restartSpeech}
            onChangeLanguage={changeLanguage}
            onSubmitQuestion={submitQuestion}
          />
        )}
      </main>

      {/* Footer - Only on Landing and Setup, HIDDEN in Live Arena */}
      {!isInLiveArena && (
        <footer className="border-t border-white/5 py-6 text-center text-xs text-zinc-500 font-mono space-y-1 bg-[#08090d]">
          <p className="font-semibold text-zinc-300">
            DIDI MADAT KARO MERI • Stealth Real-Time AI Interview Preparation Copilot
          </p>
          <p className="text-[11px] text-zinc-600">
            Powered by NVIDIA NIM TensorRT-LLM (meta/llama-3.2-11b) • Exa Neural Web Search • Web Audio API
          </p>
        </footer>
      )}
    </div>
  )
}

export default App
