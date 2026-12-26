import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'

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
  readyState: number = 1
  onopen: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  sentMessages: string[] = []

  static latestInstance: MockWebSocket | null = null

  constructor(url: string) {
    this.url = url
    MockWebSocket.latestInstance = this
    this.readyState = 1
    setTimeout(() => {
      if (this.onopen) this.onopen()
    }, 0)
  }

  send(data: string) {
    this.sentMessages.push(data)
  }

  close() {
    this.readyState = WebSocket.CLOSED
  }
}

describe('App Component', () => {
  let originalWebSocket: typeof WebSocket

  beforeEach(() => {
    originalWebSocket = globalThis.WebSocket
    // @ts-expect-error Mocking WebSocket
    globalThis.WebSocket = MockWebSocket
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'ok' }),
    }))
  })

  afterEach(() => {
    globalThis.WebSocket = originalWebSocket
    vi.unstubAllGlobals()
  })

  it('renders application title, connection status, and navigates to role setup', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: /REAL-TIME AI INTERVIEW/i })).toBeInTheDocument()
    expect(screen.getByTestId('connection-status')).toBeInTheDocument()
    expect(screen.getByTestId('start-session-button')).toBeInTheDocument()

    // Clicking top right Start Session button shifts to setup page
    fireEvent.click(screen.getByTestId('start-session-button'))
    expect(screen.getByText(/SELECT TARGET INTERVIEW ROLE/i)).toBeInTheDocument()
  })

  it('enforces mandatory role and JD validation, then starts session when filled', async () => {
    render(<App />)

    // Wait for mock websocket connection to establish
    await new Promise((r) => setTimeout(r, 20))

    // Navigate to setup
    const startNavBtn = screen.getByTestId('start-session-button')
    fireEvent.click(startNavBtn)

    // Select role
    const backendBtn = screen.getByText('Backend Developer')
    fireEvent.click(backendBtn)

    // Attempting to click Get Job without JD should trigger validation error
    const getJobBtn = screen.getByRole('button', { name: /Get Job/i })
    fireEvent.click(getJobBtn)

    expect(screen.getByRole('alert')).toHaveTextContent(/mandatory/i)

    // Click Paste Sample JD to populate mandatory job description
    const sampleJdBtn = screen.getByRole('button', { name: /Paste Sample JD/i })
    fireEvent.click(sampleJdBtn)

    // Now click Get Job
    fireEvent.click(getJobBtn)

    await waitFor(() => {
      expect(MockWebSocket.latestInstance).toBeDefined()
      expect(
        MockWebSocket.latestInstance?.sentMessages.some((m) =>
          m.includes('Backend Developer')
        )
      ).toBe(true)
    })
  })
})

