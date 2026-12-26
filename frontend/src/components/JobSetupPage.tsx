import React, { useState } from 'react'
import {
  Briefcase,
  FileText,
  Building2,
  Sparkles,
  ArrowRight,
  ArrowLeft,
  CheckCircle2,
  Mic,
  Zap,
  Flame,
  AlertCircle,
} from 'lucide-react'

interface JobSetupPageProps {
  initialRole?: string
  speechLanguage?: string
  onChangeLanguage?: (lang: string) => void
  onBack: () => void
  onStartSession: (fullRoleContext: string) => void
}

const COMMON_ROLES = [
  'Software Engineer',
  'Backend Developer',
  'Frontend Developer',
  'Full Stack Engineer',
  'ML / AI Engineer',
  'Systems / DevOps Engineer',
]

const EXPERIENCE_LEVELS = ['Junior (0-2 Yrs)', 'Mid-Level (3-5 Yrs)', 'Senior (5-8 Yrs)', 'Staff / Lead (8+ Yrs)']

export const JobSetupPage: React.FC<JobSetupPageProps> = ({
  initialRole = 'Software Engineer',
  speechLanguage = 'en-IN',
  onChangeLanguage,
  onBack,
  onStartSession,
}) => {
  const [role, setRole] = useState(initialRole)
  const [company, setCompany] = useState('')
  const [experience, setExperience] = useState('Senior (5-8 Yrs)')
  const [jobDescription, setJobDescription] = useState('')
  const [error, setError] = useState<string | null>(null)

  const handleUseSampleJD = () => {
    setRole('Backend Developer')
    setCompany('Top Tier Tech')
    setJobDescription(
      'Senior Backend Engineer Requirements:\n' +
      '- 5+ years with distributed systems, microservices, and concurrency\n' +
      '- Deep expertise in Python/FastAPI, Go, or Java; PostgreSQL, Redis, Kafka\n' +
      '- High-throughput low-latency APIs, database indexing, caching strategies\n' +
      '- System design, scalability tradeoffs, and cloud infra (AWS/GCP/Docker)'
    )
    setError(null)
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!role.trim()) {
      setError('Target Interview Role select ya enter karna mandatory hai!')
      return
    }
    if (!jobDescription.trim()) {
      setError('Job Description (JD) paste karna mandatory hai! Kripya JD requirements paste karein ya "Paste Sample JD" par click karein.')
      return
    }
    setError(null)

    // Combine role, company, experience, and JD into rich context for the AI prompt
    const parts = [role.trim()]
    if (company.trim()) parts.push(`at ${company.trim()}`)
    if (experience) parts.push(`(${experience})`)
    parts.push(`| Job Description / Key Tech Requirements: ${jobDescription.trim()}`)
    const combinedRole = parts.join(' ')
    onStartSession(combinedRole)
  }

  return (
    <div className="max-w-3xl mx-auto py-4 px-4 sm:px-6">
      {/* Top Back navigation */}
      <button
        type="button"
        onClick={onBack}
        className="inline-flex items-center space-x-2 text-xs font-mono text-zinc-400 hover:text-amber-400 mb-6 transition-colors group cursor-pointer"
      >
        <ArrowLeft className="w-4 h-4 group-hover:-translate-x-1 transition-transform" />
        <span>Back to System Overview</span>
      </button>

      {/* Main Setup Card with Obsidian & Violet-Amber Glassmorphism */}
      <div className="rounded-3xl border border-white/10 bg-[#0d0f17]/90 p-8 sm:p-10 shadow-2xl backdrop-blur-2xl relative overflow-hidden">
        {/* Ambient Warm Lighting */}
        <div className="absolute top-0 right-0 w-80 h-80 bg-amber-500/10 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-0 w-80 h-80 bg-purple-600/10 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10">
          {/* Header */}
          <div className="flex items-center space-x-3 mb-2">
            <div className="p-2.5 rounded-xl bg-gradient-to-tr from-amber-500 to-rose-600 text-white shadow-lg shadow-amber-500/25">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <span className="text-[11px] font-mono uppercase tracking-wider text-amber-400 font-semibold">
                STEP 1 OF 2 • INTERVIEW PROFILE
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Setup Target Role & Job Description
              </h2>
            </div>
          </div>
          <p className="text-sm text-zinc-400 mt-2 leading-relaxed">
            Provide the target role and paste the job description below. DIDI MADAT KARO MERI will tailor its terminology, depth, and technical answers directly to this exact role.
          </p>

          <form noValidate onSubmit={handleSubmit} className="mt-8 space-y-6">
            {/* Error Banner when required fields are missing */}
            {error && (
              <div
                role="alert"
                className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/40 text-rose-300 text-xs font-mono flex items-center gap-3 shadow-lg shadow-rose-950/30"
              >
                <AlertCircle className="w-5 h-5 text-rose-400 shrink-0" />
                <span className="leading-relaxed font-semibold">{error}</span>
              </div>
            )}

            {/* 1. Target Role & Quick Presets */}
            <div>
              <div className="flex items-center justify-between mb-2.5">
                <label className="text-xs font-bold uppercase tracking-wider text-zinc-300 font-mono flex items-center gap-1.5">
                  <Briefcase className="w-4 h-4 text-amber-400" />
                  SELECT TARGET INTERVIEW ROLE
                </label>
                <span className="text-[11px] font-mono text-amber-400 font-semibold">Required</span>
              </div>

              {/* Quick Select Buttons */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 mb-3">
                {COMMON_ROLES.map((commonRole) => {
                  const isSelected = role === commonRole
                  return (
                    <button
                      type="button"
                      key={commonRole}
                      onClick={() => {
                        setRole(commonRole)
                        setError(null)
                      }}
                      className={`p-3 rounded-xl border text-left text-xs font-medium transition-all cursor-pointer ${
                        isSelected
                          ? 'border-amber-500/80 bg-amber-950/40 text-amber-300 shadow-md shadow-amber-950/50'
                          : 'border-white/5 bg-zinc-900/60 text-zinc-400 hover:border-white/20 hover:text-zinc-200'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span>{commonRole}</span>
                        {isSelected && <CheckCircle2 className="w-3.5 h-3.5 text-amber-400 shrink-0" />}
                      </div>
                    </button>
                  )
                })}
              </div>

              <input
                type="text"
                value={role}
                onChange={(e) => {
                  setRole(e.target.value)
                  if (e.target.value.trim()) setError(null)
                }}
                placeholder="Or specify custom role title..."
                required
                className={`w-full bg-[#12141e] border rounded-xl px-4 py-3 text-sm text-white placeholder-zinc-500 focus:outline-none transition-colors ${
                  error && !role.trim() ? 'border-rose-500/80 focus:border-rose-400' : 'border-white/10 focus:border-amber-500'
                }`}
              />
            </div>

            {/* 2. Target Company & Experience Level */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-bold uppercase tracking-wider text-zinc-300 font-mono mb-2 flex items-center gap-1.5">
                  <Building2 className="w-4 h-4 text-purple-400" />
                  Target Company / Domain
                </label>
                <input
                  type="text"
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                  placeholder="e.g. Google, Stripe, AI Startup (Optional)"
                  className="w-full bg-[#12141e] border border-white/10 rounded-xl px-4 py-3 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-purple-500 transition-colors"
                />
              </div>

              <div>
                <label className="text-xs font-bold uppercase tracking-wider text-zinc-300 font-mono mb-2 flex items-center gap-1.5">
                  <Zap className="w-4 h-4 text-rose-400" />
                  Experience Level
                </label>
                <select
                  value={experience}
                  onChange={(e) => setExperience(e.target.value)}
                  className="w-full bg-[#12141e] border border-white/10 rounded-xl px-4 py-3 text-sm text-white focus:outline-none focus:border-rose-500 transition-colors cursor-pointer"
                >
                  {EXPERIENCE_LEVELS.map((lvl) => (
                    <option key={lvl} value={lvl} className="bg-zinc-900 text-white">
                      {lvl}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* 3. Job Description Textarea */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-bold uppercase tracking-wider text-zinc-300 font-mono flex items-center gap-1.5">
                  <FileText className="w-4 h-4 text-emerald-400" />
                  Job Description & Tech Stack (JD)
                </label>
                <div className="flex items-center space-x-3">
                  <span className="text-[11px] font-mono text-amber-400 font-semibold">Required</span>
                  <button
                    type="button"
                    onClick={handleUseSampleJD}
                    className="text-[11px] font-mono text-amber-400 hover:text-amber-300 underline cursor-pointer"
                  >
                    Paste Sample JD
                  </button>
                </div>
              </div>
              <textarea
                value={jobDescription}
                onChange={(e) => {
                  setJobDescription(e.target.value)
                  if (e.target.value.trim()) setError(null)
                }}
                rows={5}
                required
                placeholder="Paste the job description or required skills here (e.g., Python, Kubernetes, Redis, high-concurrency distributed caching, API design)..."
                className={`w-full bg-[#12141e] border rounded-xl p-4 text-sm text-white placeholder-zinc-500 focus:outline-none transition-colors font-mono leading-relaxed ${
                  error && !jobDescription.trim() ? 'border-rose-500/80 focus:border-rose-400' : 'border-white/10 focus:border-emerald-500'
                }`}
              />
              <p className="text-[11px] text-zinc-500 mt-1">
                The AI system will calibrate every answer to specifically highlight concepts mentioned in this JD.
              </p>
            </div>

            {/* 4. Speech Recognition Language Dialect */}
            {onChangeLanguage && (
              <div className="flex items-center justify-between p-4 rounded-xl border border-white/5 bg-[#12141e]/70">
                <div className="flex items-center space-x-2.5">
                  <Mic className="w-4 h-4 text-cyan-400" />
                  <div>
                    <p className="text-xs font-semibold text-zinc-200">Interviewer Accent & Dialect</p>
                    <p className="text-[11px] text-zinc-400">Select language model for continuous speech ear</p>
                  </div>
                </div>
                <select
                  value={speechLanguage}
                  onChange={(e) => onChangeLanguage(e.target.value)}
                  className="bg-zinc-900 text-amber-300 border border-white/10 rounded-lg px-3 py-1.5 text-xs font-mono focus:outline-none focus:border-amber-500 cursor-pointer"
                >
                  <option value="en-US">English (US)</option>
                  <option value="en-IN">English (India)</option>
                  <option value="en-GB">English (UK)</option>
                  <option value="hi-IN">Hindi (hi-IN)</option>
                </select>
              </div>
            )}

            {/* 5. Big Glowing "Get Job" Button (As explicitly requested by user) */}
            <div className="pt-2">
              <button
                type="submit"
                data-testid="start-session-button"
                className="w-full group relative inline-flex items-center justify-center p-4 rounded-2xl font-bold text-white bg-gradient-to-r from-amber-500 via-rose-600 to-purple-600 hover:from-amber-400 hover:via-rose-500 hover:to-purple-500 shadow-xl shadow-amber-500/20 hover:shadow-amber-500/35 hover:scale-[1.01] active:scale-[0.99] transition-all duration-200 cursor-pointer"
              >
                <span className="flex items-center space-x-3 text-base sm:text-lg">
                  <Flame className="w-6 h-6 text-amber-200 animate-pulse" />
                  <span>Get Job</span>
                  <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
                </span>
              </button>
              <p className="text-center text-[11px] font-mono text-zinc-500 mt-2">
                Clicking &quot;Get Job&quot; activates the continuous ear and switches to the 100% transparent glass arena.
              </p>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
