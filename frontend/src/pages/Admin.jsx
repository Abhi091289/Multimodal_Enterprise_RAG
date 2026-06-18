import { useState, useEffect } from 'react'
import { getAdminStats, runEval, getEvalResults, getEvalStatus } from '../api'
import { BarChart2, RefreshCw, CheckCircle, AlertCircle, Loader2, Database, FileText, Users } from 'lucide-react'

function ScoreBar({ label, value }) {
  const pct = Math.round((value || 0) * 100)
  const color = pct >= 80 ? 'bg-green-500' : pct >= 60 ? 'bg-yellow-500' : 'bg-red-500'
  const textColor = pct >= 80 ? 'text-green-400' : pct >= 60 ? 'text-yellow-400' : 'text-red-400'
  return (
    <div>
      <div className="flex justify-between items-center mb-1.5">
        <span className="text-xs text-slate-400">{label}</span>
        <span className={`text-sm font-semibold ${textColor}`}>{(value || 0).toFixed(2)}</span>
      </div>
      <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all duration-700 ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

function StatCard({ icon: Icon, label, value, sub, color = 'bg-blue-900/30 text-blue-400 border-blue-800' }) {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
      <div className={`w-8 h-8 rounded-lg ${color} border flex items-center justify-center mb-3`}>
        <Icon size={15} />
      </div>
      <p className="text-2xl font-semibold text-slate-100">{value ?? '—'}</p>
      <p className="text-xs font-medium text-slate-300 mt-0.5">{label}</p>
      {sub && <p className="text-xs text-slate-500 mt-0.5">{sub}</p>}
    </div>
  )
}

export default function Admin() {
  const [stats, setStats] = useState(null)
  const [evalResults, setEvalResults] = useState(null)
  const [evalRunning, setEvalRunning] = useState(false)
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState('')

  const fetchAll = async () => {
    try {
      const [statsRes, evalRes, statusRes] = await Promise.allSettled([
        getAdminStats(), getEvalResults(), getEvalStatus()
      ])
      if (statsRes.status === 'fulfilled') setStats(statsRes.value.data)
      if (evalRes.status === 'fulfilled') setEvalResults(evalRes.value.data)
      if (statusRes.status === 'fulfilled') setEvalRunning(statusRes.value.data.is_running)
    } catch (e) { console.error(e) }
    finally { setLoading(false) }
  }

  useEffect(() => { fetchAll() }, [])

  // Poll while eval is running
  useEffect(() => {
    if (!evalRunning) return
    const interval = setInterval(async () => {
      try {
        const { data } = await getEvalStatus()
        setEvalRunning(data.is_running)
        if (!data.is_running) { fetchAll(); setMessage('Evaluation complete!') }
      } catch (e) {}
    }, 3000)
    return () => clearInterval(interval)
  }, [evalRunning])

  const handleRunEval = async () => {
    try {
      await runEval()
      setEvalRunning(true)
      setMessage('Evaluation started...')
    } catch (e) {
      setMessage(e.response?.data?.detail || 'Failed to start evaluation')
    }
  }

  const scores = evalResults?.latest?.scores
  const lowQ = evalResults?.latest?.low_confidence_queries || []

  return (
    <div className="h-full overflow-y-auto bg-slate-950 p-6">
      <div className="max-w-5xl mx-auto">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-xl font-semibold text-slate-100">Admin Dashboard</h1>
            <p className="text-sm text-slate-500">Knowledge base stats and RAGAS evaluation</p>
          </div>
          <button onClick={fetchAll} className="flex items-center gap-1.5 px-3 py-2 text-xs text-slate-400 hover:text-slate-200 bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-lg transition-colors">
            <RefreshCw size={12} /> Refresh
          </button>
        </div>

        {/* Stat cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <StatCard icon={Database} label="Total Chunks" value={stats?.vector_store?.total_chunks} color="bg-blue-900/30 text-blue-400 border-blue-800" />
          <StatCard icon={FileText} label="Documents" value={stats?.vector_store?.unique_documents} color="bg-green-900/30 text-green-400 border-green-800" />
          <StatCard icon={Users} label="Departments" value={stats?.vector_store?.departments?.length} sub={stats?.vector_store?.departments?.join(', ')} color="bg-purple-900/30 text-purple-400 border-purple-800" />
          <StatCard icon={BarChart2} label="Eval Runs" value={evalResults?.total_runs} sub={evalResults?.latest?.timestamp?.slice(0,10)} color="bg-amber-900/30 text-amber-400 border-amber-800" />
        </div>

        {/* RAGAS Panel */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
          {/* Scores */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-slate-200">RAGAS Evaluation Scores</h2>
              <button
                onClick={handleRunEval}
                disabled={evalRunning}
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 text-white rounded-lg transition-colors"
              >
                {evalRunning ? <><Loader2 size={11} className="animate-spin" />Running...</> : <><RefreshCw size={11} />Run Eval</>}
              </button>
            </div>

            {message && (
              <p className="text-xs text-blue-400 bg-blue-900/20 border border-blue-800 rounded-lg px-3 py-2 mb-4">{message}</p>
            )}

            {scores ? (
              <div className="space-y-4">
                <ScoreBar label="Faithfulness" value={scores.faithfulness} />
                <ScoreBar label="Answer Relevancy" value={scores.answer_relevancy} />
                <ScoreBar label="Context Precision" value={scores.context_precision} />
                <ScoreBar label="Context Recall" value={scores.context_recall} />
              </div>
            ) : (
              <div className="text-center py-8 text-slate-500">
                <BarChart2 size={28} className="mx-auto mb-2 opacity-40" />
                <p className="text-sm">No evaluation results yet.</p>
                <p className="text-xs mt-1">Click "Run Eval" to evaluate pipeline quality.</p>
              </div>
            )}
          </div>

          {/* Low confidence queries */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
            <h2 className="text-sm font-semibold text-slate-200 mb-4">
              Low Confidence Queries
              {lowQ.length > 0 && (
                <span className="ml-2 text-xs bg-red-900/40 text-red-300 border border-red-800 px-2 py-0.5 rounded-full">{lowQ.length}</span>
              )}
            </h2>

            {lowQ.length === 0 ? (
              <div className="text-center py-8 text-slate-500">
                <CheckCircle size={24} className="mx-auto mb-2 text-green-600 opacity-60" />
                <p className="text-sm">{scores ? 'All queries are high-confidence.' : 'Run evaluation to see results.'}</p>
              </div>
            ) : (
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {lowQ.map((q, i) => (
                  <div key={i} className="bg-slate-800 border border-slate-700 rounded-xl p-3">
                    <div className="flex items-start gap-2">
                      <AlertCircle size={13} className="text-amber-400 mt-0.5 shrink-0" />
                      <p className="text-xs text-slate-300 leading-relaxed">{q.question}</p>
                    </div>
                    <div className="flex gap-3 mt-2">
                      {q.faithfulness != null && (
                        <span className="text-xs text-slate-500">Faith: <span className="text-amber-400">{q.faithfulness?.toFixed(2)}</span></span>
                      )}
                      {q.answer_relevancy != null && (
                        <span className="text-xs text-slate-500">Rel: <span className="text-amber-400">{q.answer_relevancy?.toFixed(2)}</span></span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Eval config info */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-3">Evaluation Configuration</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              { label: 'Judge Model', value: evalResults?.latest?.judge_model || 'llama-3.1-8b-instant' },
              { label: 'Judge Provider', value: 'Groq (Free)' },
              { label: 'Questions', value: evalResults?.latest?.num_questions || '5 (sample)' },
              { label: 'Metrics', value: '4 RAGAS metrics' },
            ].map(({ label, value }) => (
              <div key={label} className="bg-slate-800 rounded-lg p-3">
                <p className="text-xs text-slate-500 mb-1">{label}</p>
                <p className="text-xs font-medium text-slate-300">{value}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
