import { useState, useRef, useEffect } from 'react'
import { streamQuery, clearMemory } from '../api'
import { Send, Trash2, Bot, User, ChevronDown, ChevronUp, FileText, Loader2 } from 'lucide-react'
import ReactMarkdown from 'react-markdown'

export default function Chat() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [expandedSources, setExpandedSources] = useState({})
  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const toggleSources = (msgId) =>
    setExpandedSources(prev => ({ ...prev, [msgId]: !prev[msgId] }))

  const handleSend = async () => {
    const question = input.trim()
    if (!question || loading) return

    const userMsgId = Date.now()
    const aiBotId = userMsgId + 1

    setMessages(prev => [
      ...prev,
      { id: userMsgId, role: 'user', content: question },
      { id: aiBotId, role: 'assistant', content: '', sources: [], streaming: true },
    ])
    setInput('')
    setLoading(true)

    let answer = ''
    await streamQuery(
      question,
      (token) => {
        answer += token
        setMessages(prev => prev.map(m => m.id === aiBotId ? { ...m, content: answer } : m))
      },
      (sources) => {
        setMessages(prev => prev.map(m => m.id === aiBotId ? { ...m, sources } : m))
      },
      () => {
        setMessages(prev => prev.map(m => m.id === aiBotId ? { ...m, streaming: false } : m))
        setLoading(false)
        inputRef.current?.focus()
      },
      (err) => {
        setMessages(prev => prev.map(m => m.id === aiBotId
          ? { ...m, content: `Error: ${err}`, streaming: false, error: true } : m))
        setLoading(false)
      }
    )
  }

  const handleClear = async () => {
    await clearMemory()
    setMessages([])
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend() }
  }

  return (
    <div className="flex flex-col h-full bg-slate-950">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
        <div>
          <h1 className="text-base font-semibold text-slate-100">Knowledge Chat</h1>
          <p className="text-xs text-slate-500">Ask anything about your documents</p>
        </div>
        {messages.length > 0 && (
          <button onClick={handleClear} className="flex items-center gap-1.5 px-3 py-1.5 text-xs text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded-lg transition-colors">
            <Trash2 size={12} /> Clear chat
          </button>
        )}
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center pb-24">
            <div className="w-16 h-16 bg-blue-900/30 border border-blue-800 rounded-2xl flex items-center justify-center mb-4">
              <Bot size={28} className="text-blue-400" />
            </div>
            <h2 className="text-lg font-semibold text-slate-200 mb-2">How can I help you?</h2>
            <p className="text-sm text-slate-500 max-w-sm">Ask questions about your uploaded documents. I'll find and cite the relevant sections.</p>
            <div className="grid grid-cols-1 gap-2 mt-6 w-full max-w-sm">
              {['Summarize the key findings in the documents', 'What are the main topics covered?', 'Explain the architecture of this system'].map(q => (
                <button key={q} onClick={() => setInput(q)}
                  className="text-left px-4 py-2.5 bg-slate-900 border border-slate-800 hover:border-slate-600 rounded-xl text-sm text-slate-400 hover:text-slate-200 transition-colors">
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
            <div className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${msg.role === 'user' ? 'bg-blue-600' : 'bg-slate-700'}`}>
              {msg.role === 'user' ? <User size={13} className="text-white" /> : <Bot size={13} className="text-slate-300" />}
            </div>

            <div className={`max-w-[75%] ${msg.role === 'user' ? 'items-end' : 'items-start'} flex flex-col gap-2`}>
              <div className={`rounded-2xl px-4 py-3 text-sm ${
                msg.role === 'user'
                  ? 'bg-blue-600 text-white rounded-tr-sm'
                  : `bg-slate-900 border border-slate-800 text-slate-200 rounded-tl-sm ${msg.error ? 'border-red-800 bg-red-900/20' : ''}`
              }`}>
                {msg.role === 'assistant' ? (
                  <div className={`prose prose-sm max-w-none ${msg.streaming && !msg.content ? 'cursor' : ''}`}>
                    {msg.content
                      ? <ReactMarkdown>{msg.content}</ReactMarkdown>
                      : <span className="text-slate-500 cursor">Thinking</span>}
                  </div>
                ) : (
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                )}
              </div>

              {/* Sources */}
              {msg.sources?.length > 0 && (
                <div className="w-full">
                  <button
                    onClick={() => toggleSources(msg.id)}
                    className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 transition-colors"
                  >
                    <FileText size={11} />
                    {msg.sources.length} source{msg.sources.length > 1 ? 's' : ''}
                    {expandedSources[msg.id] ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
                  </button>

                  {expandedSources[msg.id] && (
                    <div className="mt-2 space-y-2">
                      {msg.sources.map((src) => (
                        <div key={src.index} className="bg-slate-900 border border-slate-800 rounded-xl p-3">
                          <div className="flex items-center gap-2 mb-1.5">
                            <span className="w-5 h-5 rounded-full bg-blue-900 text-blue-300 text-xs flex items-center justify-center font-semibold shrink-0">
                              {src.index}
                            </span>
                            <span className="text-xs font-medium text-slate-300 truncate">{src.source}</span>
                            {src.page && <span className="text-xs text-slate-500 shrink-0">p.{src.page}</span>}
                            {src.content_type === 'image_caption' && (
                              <span className="text-xs bg-purple-900/40 text-purple-300 border border-purple-800 px-1.5 py-0.5 rounded shrink-0">image</span>
                            )}
                          </div>
                          <p className="text-xs text-slate-500 leading-relaxed line-clamp-3">{src.snippet}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="px-6 py-4 border-t border-slate-800">
        <div className="flex gap-3 bg-slate-900 border border-slate-700 rounded-2xl px-4 py-3 focus-within:border-blue-600 transition-colors">
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question about your documents..."
            rows={1}
            className="flex-1 bg-transparent text-sm text-slate-100 placeholder-slate-500 resize-none focus:outline-none leading-relaxed"
            style={{ maxHeight: '120px' }}
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || loading}
            className="w-8 h-8 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 disabled:cursor-not-allowed rounded-xl flex items-center justify-center transition-colors shrink-0 self-end"
          >
            {loading ? <Loader2 size={14} className="text-white animate-spin" /> : <Send size={14} className="text-white" />}
          </button>
        </div>
        <p className="text-xs text-slate-600 mt-2 text-center">Enter to send · Shift+Enter for new line</p>
      </div>
    </div>
  )
}
