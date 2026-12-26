/**
 * Frontend Event Protocol and Types matching Backend Step 9 specification.
 */

export type SessionState =
  | 'CONNECTING'
  | 'CONNECTED'
  | 'DISCONNECTED'
  | 'LISTENING'
  | 'QUESTION'
  | 'SEARCHING'
  | 'THINKING'
  | 'ANSWER'
  | 'ENDED'
  | 'ERROR'

export interface SourceMetadataItem {
  title: string
  url: string
  domain: string
  published_date?: string | null
  is_authoritative?: boolean
}

export interface BackendEvent {
  type: string
  session_id?: string | null
  question_id?: string | null
  timestamp?: number
  // Payload fields
  client_id?: string
  status?: string
  job_role?: string
  is_listening?: boolean
  transcript?: string
  sequence_number?: number
  confidence?: number
  is_final?: boolean
  query?: string
  sources?: SourceMetadataItem[]
  source_metadata?: {
    search_results?: SourceMetadataItem[]
    [key: string]: unknown
  }
  chunk?: string
  full_answer?: string
  finish_reason?: string
  ttft_ms?: number
  total_latency_ms?: number
  search_latency_ms?: number
  error_code?: string
  message?: string
}

export interface ClientActionMessage {
  action: 'START_SESSION' | 'END_SESSION' | 'START_LISTENING' | 'STOP_LISTENING' | 'SUBMIT_QUESTION' | 'PING'
  session_id?: string | null
  job_role?: string
  transcript?: string
  language?: string
}

export interface QuestionData {
  question_id: string
  transcript: string
  sequence_number: number
  confidence: number
  is_final: boolean
  timestamp: number
}

export interface AnswerData {
  question_id: string
  text: string
  is_streaming: boolean
  is_completed: boolean
  ttft_ms?: number
  total_latency_ms?: number
  sources: SourceMetadataItem[]
}
