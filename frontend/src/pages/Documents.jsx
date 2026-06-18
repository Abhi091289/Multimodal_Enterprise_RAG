import { useState, useEffect, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { uploadFile, getJobStatus, listDocuments, deleteDocument } from '../api'
import { useAuth } from '../AuthContext'
import { Upload, FileText, Trash2, CheckCircle, XCircle, Loader2, CloudUpload } from 'lucide-react'

const STAGES = ['queued','parsing','captioning_images','chunking','embedding','done']
const STAGE_LABELS = { queued:'Queued', parsing:'Parsing', captioning_images:'Captioning images', chunking:'Chunking', embedding:'Embedding', done:'Done', error:'Error' }

export default function Documents() {
  const { user, isAdmin } = useAuth()
  const [documents, setDocuments] = useState([])
  const [jobs, setJobs] = useState([])
  const [department, setDepartment] = useState(user?.departments?.[0] || 'public')
  const [useGemini, setUseGemini] = useState(false)
  const [loadingDocs, setLoadingDocs] = useState(true)

  const fetchDocs = async () => {
    try {
      const { data } = await listDocuments()
      setDocuments(data.documents || [])
    } catch (e) { console.error(e) }
    finally { setLoadingDocs(false) }
  }

  useEffect(() => { fetchDocs() }, [])

  // Poll active jobs
  useEffect(() => {
    const pending = jobs.filter(j => !['done','error'].includes(j.stage))
    if (!pending.length) return
    const interval = setInterval(async () => {
      const updated = await Promise.all(
        pending.map(async j => {
          try {
            const { data } = await getJobStatus(j.job_id)
            return data
          } catch { return j }
        })
      )
      setJobs(prev => prev.map(j => {
        const u = updated.find(u => u.job_id === j.job_id)
        return u || j
      }))
      const allDone = updated.every(j => ['done','error'].includes(j.stage))
      if (allDone) { fetchDocs(); clearInterval(interval) }
    }, 1500)
    return () => clearInterval(interval)
  }, [jobs])

  const onDrop = useCallback(async (acceptedFiles) => {
    for (const file of acceptedFiles) {
      try {
        const { data } = await uploadFile(file, department, useGemini)
        setJobs(prev => [...prev, { job_id: data.job_id, filename: data.filename, stage: 'queued', progress: 0 }])
      } catch (e) {
        alert(`Upload failed for ${file.name}: ${e.response?.data?.detail || e.message}`)
      }
    }
  }, [department, useGemini])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'application/vnd.openxmlformats-officedocument.presentationml.presentation': ['.pptx'],
      'text/plain': ['.txt'],
      'text/html': ['.html'],
      'text/markdown': ['.md'],
      'audio/mpeg': ['.mp3'],
      'audio/wav': ['.wav'],
    },
    maxSize: 50 * 1024 * 1024,
  })

  const handleDelete = async (source) => {
    if (!confirm(`Delete "${source}" and all its chunks?`)) return
    try {
      await deleteDocument(source)
      setDocuments(prev => prev.filter(d => d.source !== source))
    } catch (e) { alert('Delete failed: ' + (e.response?.data?.detail || e.message)) }
  }

  const progressPct = (stage, progress) => {
    if (stage === 'done') return 100
    if (stage === 'error') return 100
    return progress || (STAGES.indexOf(stage) / (STAGES.length - 1)) * 90
  }

  const deptOptions = isAdmin
    ? ['public','engineering','finance','legal','hr']
    : user?.departments || ['public']

  return (
    <div className="h-full overflow-y-auto bg-slate-950 p-6">
      <div className="max-w-4xl mx-auto">
        <h1 className="text-xl font-semibold text-slate-100 mb-1">Document Library</h1>
        <p className="text-sm text-slate-500 mb-6">Upload documents to the knowledge base. Supported: PDF, DOCX, PPTX, TXT, MP3, WAV</p>

        {/* Upload area */}
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 mb-6">
          <div className="flex gap-4 mb-4 flex-wrap">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Department</label>
              <select
                value={department}
                onChange={e => setDepartment(e.target.value)}
                className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-blue-500"
              >
                {deptOptions.map(d => <option key={d} value={d}>{d.charAt(0).toUpperCase() + d.slice(1)}</option>)}
              </select>
            </div>
            <div className="flex items-end">
              <label className="flex items-center gap-2 cursor-pointer">
                <div
                  onClick={() => setUseGemini(g => !g)}
                  className={`relative w-9 h-5 rounded-full transition-colors ${useGemini ? 'bg-blue-600' : 'bg-slate-700'}`}
                >
                  <div className={`absolute top-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform ${useGemini ? 'translate-x-4' : 'translate-x-0.5'}`} />
                </div>
                <span className="text-xs text-slate-400">Use Gemini vision (online)</span>
              </label>
            </div>
          </div>

          <div
            {...getRootProps()}
            className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
              isDragActive ? 'border-blue-500 bg-blue-900/10' : 'border-slate-700 hover:border-slate-600'
            }`}
          >
            <input {...getInputProps()} />
            <CloudUpload size={32} className={`mx-auto mb-3 ${isDragActive ? 'text-blue-400' : 'text-slate-500'}`} />
            <p className="text-sm text-slate-300 font-medium">
              {isDragActive ? 'Drop files here' : 'Drag & drop files, or click to browse'}
            </p>
            <p className="text-xs text-slate-500 mt-1">PDF, DOCX, PPTX, TXT, MD, MP3, WAV · Max 50MB</p>
          </div>
        </div>

        {/* Active jobs */}
        {jobs.length > 0 && (
          <div className="mb-6 space-y-3">
            <h2 className="text-sm font-medium text-slate-300">Active uploads</h2>
            {jobs.map(job => (
              <div key={job.job_id} className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2 min-w-0">
                    {job.stage === 'done' && <CheckCircle size={14} className="text-green-400 shrink-0" />}
                    {job.stage === 'error' && <XCircle size={14} className="text-red-400 shrink-0" />}
                    {!['done','error'].includes(job.stage) && <Loader2 size={14} className="text-blue-400 animate-spin shrink-0" />}
                    <span className="text-sm text-slate-300 truncate">{job.filename}</span>
                  </div>
                  <span className={`text-xs px-2 py-0.5 rounded font-medium shrink-0 ml-2 ${
                    job.stage === 'done' ? 'bg-green-900/40 text-green-300' :
                    job.stage === 'error' ? 'bg-red-900/40 text-red-300' :
                    'bg-blue-900/40 text-blue-300'
                  }`}>
                    {STAGE_LABELS[job.stage] || job.stage}
                  </span>
                </div>
                <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      job.stage === 'error' ? 'bg-red-500' : 'bg-blue-500'
                    }`}
                    style={{ width: `${progressPct(job.stage, job.progress)}%` }}
                  />
                </div>
                {job.stage === 'done' && job.result && (
                  <p className="text-xs text-slate-500 mt-1.5">
                    {job.result.text_chunks} text chunks + {job.result.image_chunks} image captions indexed
                  </p>
                )}
                {job.stage === 'error' && <p className="text-xs text-red-400 mt-1.5">{job.error}</p>}
              </div>
            ))}
          </div>
        )}

        {/* Document list */}
        <div>
          <h2 className="text-sm font-medium text-slate-300 mb-3">
            Knowledge base ({documents.length} documents)
          </h2>

          {loadingDocs ? (
            <div className="flex items-center gap-2 text-sm text-slate-500 py-8 justify-center">
              <Loader2 size={16} className="animate-spin" /> Loading documents...
            </div>
          ) : documents.length === 0 ? (
            <div className="text-center py-12 text-slate-500">
              <FileText size={32} className="mx-auto mb-2 opacity-40" />
              <p className="text-sm">No documents yet. Upload some above.</p>
            </div>
          ) : (
            <div className="space-y-2">
              {documents.map(doc => (
                <div key={doc.source} className="flex items-center gap-3 bg-slate-900 border border-slate-800 rounded-xl px-4 py-3 hover:border-slate-700 transition-colors">
                  <FileText size={16} className="text-slate-500 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-slate-200 truncate">{doc.source}</p>
                    <p className="text-xs text-slate-500">{doc.chunk_count} chunks · {doc.department}</p>
                  </div>
                  <span className={`text-xs px-2 py-0.5 rounded font-medium shrink-0 ${
                    doc.department === 'public' ? 'bg-slate-800 text-slate-400' :
                    'bg-blue-900/40 text-blue-300'
                  }`}>{doc.department}</span>
                  {isAdmin && (
                    <button
                      onClick={() => handleDelete(doc.source)}
                      className="p-1.5 text-slate-600 hover:text-red-400 hover:bg-red-900/20 rounded-lg transition-colors"
                    >
                      <Trash2 size={13} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
