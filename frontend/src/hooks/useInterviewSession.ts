import { useCallback, useEffect, useRef, useState } from 'react'
import type {
  AnswerData,
  BackendEvent,
  ClientActionMessage,
  QuestionData,
  SessionState,
  SourceMetadataItem,
} from '../types/events'
import { useAudioCapture } from './useAudioCapture'

interface UseInterviewSessionOptions {
  url?: string
  initialJobRole?: string
  autoConnect?: boolean
}

export function useInterviewSession({
  url = 'ws://127.0.0.1:8000/ws',
  initialJobRole = 'Software Engineer',
  autoConnect = true,
}: UseInterviewSessionOptions = {}) {
  const [sessionState, setSessionState] = useState<SessionState>('CONNECTING')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [jobRole, setJobRole] = useState<string>(initialJobRole)
  const [isListening, setIsListening] = useState<boolean>(false)
  const [currentQuestion, setCurrentQuestion] = useState<QuestionData | null>(null)
  const [partialTranscript, setPartialTranscript] = useState<string>('')
  const [currentAnswer, setCurrentAnswer] = useState<AnswerData | null>(null)
  const [searchQuery, setSearchQuery] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const socketRef = useRef<WebSocket | null>(null)
  const reconnectAttemptsRef = useRef<number>(0)
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const isManuallyClosedRef = useRef<boolean>(false)
  const sessionIdRef = useRef<string | null>(sessionId)
  sessionIdRef.current = sessionId
  const pendingStartSessionRoleRef = useRef<string | null>(null)

  // Send binary audio PCM frame helper
  const sendAudioFrame = useCallback((buffer: ArrayBuffer) => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(buffer)
    }
  }, [])

  // Chunk sequence tracker per active question ID to guarantee monotonic rendering
  const activeQuestionIdRef = useRef<string | null>(null)
  const seenChunkSequencesRef = useRef<Set<number>>(new Set())

  // Keep a ref to the latest session state to avoid recreating event handlers
  const sessionStateRef = useRef<SessionState>(sessionState)
  sessionStateRef.current = sessionState

  // Send message helper
  const sendMessage = useCallback((msg: ClientActionMessage) => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify(msg))
    } else {
      setErrorMessage('Backend disconnected - please wait or click Reconnect.')
    }
  }, [])

  // Submit question helper using fresh sessionId ref
  const submitQuestion = useCallback(
    (transcript: string) => {
      const activeSid = sessionIdRef.current
      if (!activeSid) {
        setErrorMessage('Cannot submit question without an active session')
        return
      }
      if (!transcript.trim()) return

      sendMessage({
        action: 'SUBMIT_QUESTION',
        session_id: activeSid,
        transcript: transcript.trim(),
      })
    },
    [sendMessage]
  )

  // Real-time speech transcript handler
  const handleLiveTranscript = useCallback(
    (transcript: string, isFinal: boolean) => {
      if (!transcript || !transcript.trim()) return

      if (!isFinal) {
        setPartialTranscript(transcript)
      } else {
        const textToSubmit = transcript.trim()
        if (textToSubmit.length >= 3) {
          setPartialTranscript('')
          submitQuestion(textToSubmit)
        }
      }
    },
    [submitQuestion]
  )

  // Browser microphone capture integration
  const {
    isCapturing: isMicCapturing,
    permissionState: micPermission,
    errorMessage: micError,
    audioLevel,
    speechStatus,
    speechLanguage,
    startCapture,
    stopCapture,
    changeLanguage,
    restartSpeech,
  } = useAudioCapture({
    onAudioData: (buffer) => {
      sendAudioFrame(buffer)
    },
    onTranscript: (transcript, isFinal) => {
      handleLiveTranscript(transcript, isFinal)
    },
  })
  const speechLanguageRef = useRef(speechLanguage)
  speechLanguageRef.current = speechLanguage

  // Event handler for parsed backend messages
  const handleBackendEvent = useCallback((event: BackendEvent) => {
    switch (event.type) {
      case 'SESSION_CONNECTED':
        if (!sessionIdRef.current) {
          setSessionState('CONNECTED')
        } else {
          setSessionState('LISTENING')
          setIsListening(true)
        }
        setErrorMessage(null)
        break

      case 'SESSION_STARTED':
        if (event.session_id) {
          setSessionId(event.session_id)
          sessionIdRef.current = event.session_id
        }
        if (event.job_role) setJobRole(event.job_role)
        setSessionState('LISTENING')
        setIsListening(true)
        setErrorMessage(null)
        startCapture().catch(() => {})
        break

      case 'SESSION_ENDED':
        setSessionState('ENDED')
        setIsListening(false)
        stopCapture()
        break

      case 'LISTENING_STARTED':
        setIsListening(true)
        if (
          sessionStateRef.current !== 'ANSWER' &&
          sessionStateRef.current !== 'SEARCHING'
        ) {
          setSessionState('LISTENING')
        }
        startCapture().catch(() => {})
        break

      case 'LISTENING_STOPPED':
        setIsListening(false)
        stopCapture()
        break

      case 'QUESTION_PARTIAL':
        if (event.transcript) {
          setPartialTranscript(event.transcript)
        }
        break

      case 'QUESTION_FINAL': {
        const qid = event.question_id || `q_${Date.now()}`
        activeQuestionIdRef.current = qid
        seenChunkSequencesRef.current.clear()

        const question: QuestionData = {
          question_id: qid,
          transcript: event.transcript || '',
          sequence_number: event.sequence_number || 1,
          confidence: event.confidence || 1.0,
          is_final: true,
          timestamp: event.timestamp || Date.now(),
        }

        setCurrentQuestion(question)
        setPartialTranscript('')
        setSearchQuery(null)
        setSessionState('QUESTION')

        // Reset answer for the new question
        setCurrentAnswer({
          question_id: qid,
          text: '',
          is_streaming: false,
          is_completed: false,
          sources: [],
        })
        break
      }

      case 'SEARCH_STARTED':
        setSearchQuery(event.query || null)
        setSessionState('SEARCHING')
        break

      case 'SEARCH_COMPLETED':
        setSessionState('THINKING')
        break

      case 'ANSWER_STARTED':
        setSessionState('ANSWER')
        setCurrentAnswer((prev) => {
          if (!prev || prev.question_id !== event.question_id) {
            return {
              question_id: event.question_id || '',
              text: '',
              is_streaming: true,
              is_completed: false,
              sources: [],
            }
          }
          return { ...prev, is_streaming: true }
        })
        break

      case 'ANSWER_CHUNK': {
        const qid = event.question_id
        // Reject stale chunk from older question
        if (qid && activeQuestionIdRef.current && qid !== activeQuestionIdRef.current) {
          return
        }

        const seq = event.sequence_number ?? 0
        // Ignore duplicate chunk
        if (seenChunkSequencesRef.current.has(seq)) {
          return
        }
        seenChunkSequencesRef.current.add(seq)

        const chunkText = event.chunk || ''
        const incomingSources: SourceMetadataItem[] =
          event.source_metadata?.search_results || []

        setCurrentAnswer((prev) => {
          const currentSources = prev?.sources || []
          const mergedSources =
            incomingSources.length > 0 ? incomingSources : currentSources

          return {
            question_id: qid || prev?.question_id || '',
            text: (prev?.text || '') + chunkText,
            is_streaming: !event.is_final,
            is_completed: Boolean(event.is_final),
            sources: mergedSources,
          }
        })

        setSessionState('ANSWER')
        break
      }

      case 'ANSWER_COMPLETED': {
        const qid = event.question_id
        if (qid && activeQuestionIdRef.current && qid !== activeQuestionIdRef.current) {
          return
        }

        setCurrentAnswer((prev) => ({
          question_id: qid || prev?.question_id || '',
          text: event.full_answer || prev?.text || '',
          is_streaming: false,
          is_completed: true,
          ttft_ms: event.ttft_ms,
          total_latency_ms: event.total_latency_ms,
          sources: event.sources || prev?.sources || [],
        }))

        setSessionState('ANSWER')
        break
      }

      case 'ERROR':
        setErrorMessage(event.message || 'An unexpected error occurred')
        if (event.error_code === 'SESSION_ERROR') {
          setSessionState('ERROR')
        }
        break

      default:
        break
    }
  }, [])

  // Keep refs to connect and handleBackendEvent
  const handleBackendEventRef = useRef(handleBackendEvent)
  handleBackendEventRef.current = handleBackendEvent

  const connectRef = useRef<() => void>(() => {})

  // Connection manager
  const connect = useCallback(() => {
    if (socketRef.current && (socketRef.current.readyState === WebSocket.OPEN || socketRef.current.readyState === WebSocket.CONNECTING)) {
      return
    }

    setSessionState('CONNECTING')
    isManuallyClosedRef.current = false

    try {
      const targetUrl = sessionIdRef.current ? `${url}/${sessionIdRef.current}` : url
      const socket = new WebSocket(targetUrl)
      socketRef.current = socket

      socket.onopen = () => {
        reconnectAttemptsRef.current = 0
        setErrorMessage(null)
        if (pendingStartSessionRoleRef.current) {
          const roleToStart = pendingStartSessionRoleRef.current
          pendingStartSessionRoleRef.current = null
          socket.send(JSON.stringify({
            action: 'START_SESSION',
            job_role: roleToStart,
            language: speechLanguageRef.current,
          }))
        } else if (sessionIdRef.current) {
          setSessionState('LISTENING')
          setIsListening(true)
          socket.send(JSON.stringify({ action: 'START_LISTENING', session_id: sessionIdRef.current }))
        } else {
          setSessionState('CONNECTED')
        }
      }

      socket.onmessage = (event) => {
        try {
          const parsed: BackendEvent = JSON.parse(event.data)
          handleBackendEventRef.current(parsed)
        } catch {
          // Ignore malformed JSON
        }
      }

      socket.onclose = () => {
        if (isManuallyClosedRef.current) {
          setSessionState('DISCONNECTED')
          return
        }

        setSessionState('DISCONNECTED')

        // Reconnect with bounded exponential backoff
        if (reconnectAttemptsRef.current < 5) {
          const delay = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current), 10000)
          reconnectAttemptsRef.current += 1
          reconnectTimeoutRef.current = setTimeout(() => {
            connectRef.current()
          }, delay)
        } else {
          setErrorMessage('Connection lost. Please reconnect manually.')
          setSessionState('ERROR')
        }
      }

      socket.onerror = () => {
        // Handled via onclose
      }
    } catch {
      setSessionState('ERROR')
      setErrorMessage('Failed to establish WebSocket connection')
    }
  }, [url])

  connectRef.current = connect

  // Initial connect
  useEffect(() => {
    if (autoConnect) {
      connect()
    }
    return () => {
      isManuallyClosedRef.current = true
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current)
      }
      if (socketRef.current) {
        socketRef.current.close()
      }
    }
  }, [autoConnect, connect])

  // Actions
  const startSession = useCallback(
    (role?: string) => {
      const selectedRole = role || jobRole
      setJobRole(selectedRole)
      startCapture().catch((err) => {
        console.warn('Microphone capture start warning:', err)
      })
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        sendMessage({
          action: 'START_SESSION',
          job_role: selectedRole,
          language: speechLanguageRef.current,
        })
      } else {
        pendingStartSessionRoleRef.current = selectedRole
        connectRef.current()
      }
    },
    [jobRole, sendMessage, startCapture]
  )

  const endSession = useCallback(() => {
    pendingStartSessionRoleRef.current = null
    stopCapture()
    if (sessionId) {
      sendMessage({
        action: 'END_SESSION',
        session_id: sessionId,
      })
    }
    setSessionId(null)
    sessionIdRef.current = null
    setSessionState('ENDED')
    setIsListening(false)
    setPartialTranscript('')
    setErrorMessage(null)
  }, [sessionId, sendMessage, stopCapture])

  const reconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
    }
    reconnectAttemptsRef.current = 0
    connect()
  }, [connect])

  return {
    sessionState,
    sessionId,
    jobRole,
    isListening,
    isMicCapturing,
    micPermission,
    micError,
    audioLevel,
    speechStatus,
    speechLanguage,
    currentQuestion,
    partialTranscript,
    currentAnswer,
    searchQuery,
    errorMessage: errorMessage || micError,
    startSession,
    endSession,
    startCapture,
    stopCapture,
    changeLanguage,
    restartSpeech,
    submitQuestion,
    reconnect,
  }
}
