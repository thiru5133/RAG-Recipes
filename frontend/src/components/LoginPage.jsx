import { useState } from 'react'
import { ArrowRight } from 'lucide-react'

export default function LoginPage({ onSubmit }) {
  const [name, setName] = useState('')
  const [error, setError] = useState(false)

  const handleSubmit = (e) => {
    e.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) {
      setError(true)
      return
    }
    onSubmit(trimmed)
  }

  return (
    <div className="h-screen w-screen flex items-center justify-center bg-bg text-text px-6">
      <div className="w-full max-w-[380px]">
        {/* Brand */}
        <div className="flex flex-col items-center mb-8">
          <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-accent to-[#B9863A] flex items-center justify-center font-serif font-semibold text-2xl text-[#1B1509] mb-4">
            M
          </div>
          <h1 className="font-serif text-[26px] font-semibold">Mise</h1>
          <p className="text-[13px] text-faint mt-1">Recipe RAG assistant</p>
        </div>

        {/* Card */}
        <form
          onSubmit={handleSubmit}
          className="bg-surface border border-border rounded-lg p-6 flex flex-col gap-4"
        >
          <div>
            <h2 className="text-[15px] font-semibold mb-1">What should we call you?</h2>
            <p className="text-[12.5px] text-muted leading-relaxed">
              Your name shows up in the sidebar and personalizes your sessions.
            </p>
          </div>

          <div>
            <label className="text-[12px] font-semibold text-muted mb-1.5 block">Your name</label>
            <input
              autoFocus
              type="text"
              value={name}
              onChange={(e) => {
                setName(e.target.value)
                if (error) setError(false)
              }}
              placeholder="e.g. Thiru"
              className={`w-full bg-surface2 border rounded-sm text-text text-[14px] px-3 py-2.5 placeholder:text-faint ${
                error ? 'border-red-400' : 'border-border'
              }`}
            />
            {error && (
              <div className="text-[11.5px] text-red-400 mt-1.5">
                Enter a name to continue.
              </div>
            )}
          </div>

          <button
            type="submit"
            className="w-full flex items-center justify-center gap-2 py-2.5 rounded-sm bg-accent text-[#1B1509] text-[13.5px] font-bold mt-1"
          >
            Continue
            <ArrowRight size={15} strokeWidth={2.4} />
          </button>
        </form>

        <p className="text-center text-[11.5px] text-faint mt-5">
          No password needed — this just personalizes your workspace.
        </p>
      </div>
    </div>
  )
}
