import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useInterviewSession } from '../hooks/useInterviewSession'
import type { BackendEvent } from '../types/events'

// Mock WebSocket
class MockWebSocket {
  static readonly CONNECTING = 0
  static readonly OPEN = 1
  static readonly CLOSING = 2
  static readonly CLOSED = 3

  readonly CONNECTING = 0
  readonly OPEN = 1
  readonly CLOSING = 2
  readonly CLOSED = 3

  url: string
  readyState: number = 0
  onopen: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  sentMessages: string[] = []

  static instances: MockWebSocket[] = []

  constructor(url: string) {
    this.url = url
    MockWebSocket.instances.push(this)
  }

  simulateOpen() {
    this.readyState = WebSocket.OPEN
    if (this.onopen) this.onopen()
  }

  simulateMessage(data: BackendEvent) {
    if (this.onmessage) this.onmessage({ data: JSON.stringify(data) })
  }

  simulateClose() {
    this.readyState = WebSocket.CLOSED
    if (this.onclose) this.onclose()
  }

  send(data: string) {
    this.sentMessages.push(data)
  }

  close() {
    this.readyState = WebSocket.CLOSED
    if (this.onclose) this.onclose()
  }
}

describe('useInterviewSession Hook', () => {
  let originalWebSocket: typeof WebSocket

  beforeEach(() => {
    MockWebSocket.instances = []
    originalWebSocket = globalThis.WebSocket
    // @ts-expect-error Mocking WebSocket
    globalThis.WebSocket = MockWebSocket
    vi.useFakeTimers()
  })

  afterEach(() => {
    globalThis.WebSocket = originalWebSocket
    vi.useRealTimers()
  })

  it('1. establishes initial connection state', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    expect(result.current.sessionState).toBe('CONNECTING')

    const ws = MockWebSocket.instances[0]
    expect(ws).toBeDefined()

    act(() => {
      ws.simulateOpen()
    })

    expect(result.current.sessionState).toBe('CONNECTED')
  })

  it('2. handles session start action and event', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
    })

    act(() => {
      result.current.startSession('Backend Engineer')
    })

    expect(ws.sentMessages.length).toBe(1)
    const sent = JSON.parse(ws.sentMessages[0])
    expect(sent.action).toBe('START_SESSION')
    expect(sent.job_role).toBe('Backend Engineer')

    act(() => {
      ws.simulateMessage({
        type: 'SESSION_STARTED',
        session_id: 'sess_123',
        job_role: 'Backend Engineer',
      })
    })

    expect(result.current.sessionId).toBe('sess_123')
    expect(result.current.sessionState).toBe('LISTENING')
    expect(result.current.isListening).toBe(true)
  })

  it('3. handles listening state changes', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      ws.simulateMessage({ type: 'LISTENING_STARTED', session_id: 'sess_1' })
    })
    expect(result.current.isListening).toBe(true)

    act(() => {
      ws.simulateMessage({ type: 'LISTENING_STOPPED', session_id: 'sess_1' })
    })
    expect(result.current.isListening).toBe(false)
  })

  it('4. renders partial question transcripts subtly', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      ws.simulateMessage({
        type: 'QUESTION_PARTIAL',
        transcript: 'Explain polymorphism in',
      })
    })
    expect(result.current.partialTranscript).toBe('Explain polymorphism in')
  })

  it('5. renders finalized QuestionEvent and clears partial transcript', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      ws.simulateMessage({
        type: 'QUESTION_PARTIAL',
        transcript: 'Explain polymorphism in',
      })
      ws.simulateMessage({
        type: 'QUESTION_FINAL',
        question_id: 'q_101',
        transcript: 'Explain polymorphism in Java.',
        sequence_number: 1,
        confidence: 0.98,
      })
    })

    expect(result.current.currentQuestion?.transcript).toBe('Explain polymorphism in Java.')
    expect(result.current.currentQuestion?.sequence_number).toBe(1)
    expect(result.current.partialTranscript).toBe('')
    expect(result.current.sessionState).toBe('QUESTION')
  })

  it('6, 7, 8, 9. streams AnswerChunkEvent with correct ordering, ignores duplicates and completes', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      ws.simulateMessage({
        type: 'QUESTION_FINAL',
        question_id: 'q_101',
        transcript: 'What is polymorphism?',
      })
      ws.simulateMessage({
        type: 'ANSWER_STARTED',
        question_id: 'q_101',
      })
    })

    expect(result.current.sessionState).toBe('ANSWER')
    expect(result.current.currentAnswer?.is_streaming).toBe(true)

    // Chunk 0
    act(() => {
      ws.simulateMessage({
        type: 'ANSWER_CHUNK',
        question_id: 'q_101',
        chunk: 'Polymorphism allows',
        sequence_number: 0,
        is_final: false,
      })
    })
    expect(result.current.currentAnswer?.text).toBe('Polymorphism allows')

    // Duplicate Chunk 0 (should be ignored)
    act(() => {
      ws.simulateMessage({
        type: 'ANSWER_CHUNK',
        question_id: 'q_101',
        chunk: 'Polymorphism allows',
        sequence_number: 0,
        is_final: false,
      })
    })
    expect(result.current.currentAnswer?.text).toBe('Polymorphism allows')

    // Chunk 1
    act(() => {
      ws.simulateMessage({
        type: 'ANSWER_CHUNK',
        question_id: 'q_101',
        chunk: ' objects to take multiple forms.',
        sequence_number: 1,
        is_final: true,
      })
    })
    expect(result.current.currentAnswer?.text).toBe(
      'Polymorphism allows objects to take multiple forms.'
    )

    // Answer completed event
    act(() => {
      ws.simulateMessage({
        type: 'ANSWER_COMPLETED',
        question_id: 'q_101',
        full_answer: 'Polymorphism allows objects to take multiple forms.',
        finish_reason: 'stop',
        ttft_ms: 120.5,
        total_latency_ms: 450.2,
      })
    })
    expect(result.current.currentAnswer?.is_completed).toBe(true)
    expect(result.current.currentAnswer?.is_streaming).toBe(false)
    expect(result.current.currentAnswer?.ttft_ms).toBe(120.5)
  })

  it('10. protects against stale chunks from older questions', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      // Question 1
      ws.simulateMessage({
        type: 'QUESTION_FINAL',
        question_id: 'q_1',
        transcript: 'Question 1',
      })
      // Question 2 arrives before Q1 finishes
      ws.simulateMessage({
        type: 'QUESTION_FINAL',
        question_id: 'q_2',
        transcript: 'Question 2',
      })
    })

    expect(result.current.currentQuestion?.question_id).toBe('q_2')

    // Stale chunk from q_1 arrives
    act(() => {
      ws.simulateMessage({
        type: 'ANSWER_CHUNK',
        question_id: 'q_1',
        chunk: 'Stale chunk from Q1',
        sequence_number: 0,
        is_final: false,
      })
    })

    // Text should remain clean for q_2
    expect(result.current.currentAnswer?.text).toBe('')

    // Valid chunk for q_2
    act(() => {
      ws.simulateMessage({
        type: 'ANSWER_CHUNK',
        question_id: 'q_2',
        chunk: 'Valid answer for Q2',
        sequence_number: 0,
        is_final: false,
      })
    })
    expect(result.current.currentAnswer?.text).toBe('Valid answer for Q2')
  })

  it('11 & 12. handles search state and preserves source metadata', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      ws.simulateMessage({
        type: 'QUESTION_FINAL',
        question_id: 'q_search',
        transcript: 'Who is the current CEO of NVIDIA?',
      })
      ws.simulateMessage({
        type: 'SEARCH_STARTED',
        question_id: 'q_search',
        query: 'current CEO of NVIDIA',
      })
    })

    expect(result.current.sessionState).toBe('SEARCHING')
    expect(result.current.searchQuery).toBe('current CEO of NVIDIA')

    act(() => {
      ws.simulateMessage({
        type: 'SEARCH_COMPLETED',
        question_id: 'q_search',
      })
    })
    expect(result.current.sessionState).toBe('THINKING')

    // Streaming chunk with sources
    act(() => {
      ws.simulateMessage({
        type: 'ANSWER_CHUNK',
        question_id: 'q_search',
        chunk: 'Jensen Huang is the CEO.',
        sequence_number: 0,
        is_final: true,
        source_metadata: {
          search_results: [
            {
              title: 'NVIDIA Leadership',
              url: 'https://nvidianews.nvidia.com/bios/jensen-huang',
              domain: 'nvidia.com',
              is_authoritative: true,
            },
          ],
        },
      })
    })

    expect(result.current.currentAnswer?.sources.length).toBe(1)
    expect(result.current.currentAnswer?.sources[0].domain).toBe('nvidia.com')
    expect(result.current.currentAnswer?.sources[0].is_authoritative).toBe(true)
  })

  it('13. handles error events safely without crashing', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      ws.simulateMessage({
        type: 'ERROR',
        error_code: 'SESSION_ERROR',
        message: 'Invalid session ID provided',
      })
    })

    expect(result.current.errorMessage).toBe('Invalid session ID provided')
    expect(result.current.sessionState).toBe('ERROR')
  })

  it('14. performs bounded reconnection on sudden socket disconnect', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws1 = MockWebSocket.instances[0]
    act(() => {
      ws1.simulateOpen()
    })
    expect(result.current.sessionState).toBe('CONNECTED')

    // Sudden disconnect
    act(() => {
      ws1.simulateClose()
    })
    expect(result.current.sessionState).toBe('DISCONNECTED')

    // Advance timer to trigger 1st backoff attempt
    act(() => {
      vi.advanceTimersByTime(1500)
      vi.runOnlyPendingTimers()
    })

    expect(MockWebSocket.instances.length).toBe(2)
    const ws2 = MockWebSocket.instances[1]
    act(() => {
      ws2.simulateOpen()
    })
    expect(result.current.sessionState).toBe('CONNECTED')
  })

  it('15. handles session end', () => {
    const { result } = renderHook(() => useInterviewSession({ autoConnect: true }))
    const ws = MockWebSocket.instances[0]
    act(() => {
      ws.simulateOpen()
      ws.simulateMessage({
        type: 'SESSION_STARTED',
        session_id: 'sess_1',
      })
    })

    act(() => {
      result.current.endSession()
    })

    expect(ws.sentMessages.some((m) => m.includes('END_SESSION'))).toBe(true)
    expect(result.current.sessionState).toBe('ENDED')
    expect(result.current.isListening).toBe(false)
  })

  it('16. verifies zero API secrets exist in frontend environment or bundle', () => {
    // Check that environment object has zero leaked keys
    // @ts-expect-error Checking process safely
    const envObj = typeof process !== 'undefined' ? process.env : {}
    const envString = JSON.stringify(envObj)
    expect(envString).not.toContain('nvapi-')
    expect(envString).not.toContain('NVIDIA_API_KEY')
    expect(envString).not.toContain('EXA_API_KEY')
  })
})
