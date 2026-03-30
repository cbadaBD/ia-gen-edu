import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import Sidebar from '../components/Sidebar'
import GenerationWizard from '../components/GenerationWizard'
import { Sparkles, ArrowRight, BookOpen, Clock, FileText } from 'lucide-react'
import axios from 'axios'

const authHeader = () => ({ Authorization: `Bearer ${localStorage.getItem('token')}` })

export default function Dashboard({ user, setUser }) {
  const navigate = useNavigate()
  const [wizard, setWizard] = useState({ open: false, type: 'unidad' })
  const [recentDocs, setRecentDocs] = useState([])
  const [loadingDocs, setLoadingDocs] = useState(true)
  const [filter, setFilter] = useState('all') // 'all', 'unidad', 'sesion'

  useEffect(() => {
    const fetchRecentDocs = async () => {
      try {
        const res = await axios.get('/api/data/documents', { headers: authHeader() })
        setRecentDocs(res.data)
      } catch (err) {
        console.error('Error fetching docs', err)
      } finally {
        setLoadingDocs(false)
      }
    }
    fetchRecentDocs()
  }, [])

  const handleComplete = (data) => {
    navigate('/editor', { state: { content: data } })
  }

  const handleAction = (action) => {
    if (action === 'nueva_unidad') setFilter('unidad')
    if (action === 'nueva_sesion') setFilter('sesion')
    if (action === 'dashboard') setFilter('all')
  }

  const filteredDocs = filter === 'all'
    ? recentDocs
    : recentDocs.filter(d => d.type === filter)

  return (
    <div className="flex h-screen bg-dark">
      <Sidebar setUser={setUser} onAction={handleAction} activeFilter={filter} />

      <main className="flex-1 overflow-y-auto p-10">
        {/* Header */}
        <header className="mb-10 flex justify-between items-end">
          <div>
            <h1 className="text-4xl font-bold mb-1">¡Hola Maestro! 👋</h1>
            <p className="text-slate-400">Asistente Generador de Documentos Docentes</p>
          </div>
          <div className="bg-indigo-500/10 border border-indigo-500/20 px-4 py-2 rounded-2xl flex items-center gap-2">
            <Sparkles className="text-indigo-400 w-5 h-5" />
            <span className="text-indigo-400 font-bold uppercase tracking-tight text-sm">IA Ready</span>
          </div>
        </header>

        {/* Action Cards – only shown on Dashboard view */}
        {filter === 'all' && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-12">
            <ActionCard
              title="Unidad Didáctica"
              desc="Genera una planificación curricular completa con metas, competencias y secuencia de sesiones."
              icon={<BookOpen className="w-10 h-10 text-indigo-400" />}
              accentClass="border-slate-700 hover:border-indigo-500/40"
              onClick={() => setWizard({ open: true, type: 'unidad' })}
            />
            <ActionCard
              title="Sesión de Aprendizaje"
              desc="Crea el detalle de una clase específica, incluyendo actividades de inicio, desarrollo y cierre."
              icon={<Clock className="w-10 h-10 text-emerald-400" />}
              accentClass="border-slate-700 hover:border-emerald-500/40"
              linkColor="text-emerald-400"
              onClick={() => setWizard({ open: true, type: 'sesion' })}
            />
          </div>
        )}

        {/* Recent Activity */}
        <section>
          <h2 className="text-2xl font-bold mb-6">
            {filter === 'unidad' ? 'Unidades Didácticas' :
             filter === 'sesion' ? 'Sesiones de Aprendizaje' :
             'Recientes'}
          </h2>
          <div className="space-y-3">
            {loadingDocs ? (
              <div className="flex justify-center p-12">
                <div className="w-8 h-8 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin" />
              </div>
            ) : filteredDocs.length > 0 ? (
              filteredDocs.map(doc => (
                <div
                  key={doc.id}
                  onClick={() => navigate('/editor', { state: { content: doc.content } })}
                  className="bg-slate-800/30 border border-slate-700/50 p-5 rounded-2xl flex items-center justify-between hover:bg-slate-800/60 transition-all cursor-pointer group"
                >
                  <div className="flex items-center gap-4">
                    <div className="w-10 h-10 bg-slate-900 rounded-xl flex items-center justify-center flex-shrink-0">
                      <FileText className="text-slate-500 group-hover:text-indigo-400 transition-colors" size={18} />
                    </div>
                    <div>
                      <h3 className="font-semibold text-white">{doc.title}</h3>
                      <p className="text-xs text-slate-500 mt-0.5">
                        {doc.type?.toUpperCase()} • {new Date(doc.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  <ArrowRight size={16} className="text-slate-600 group-hover:text-white group-hover:translate-x-1 transition-all" />
                </div>
              ))
            ) : (
              <div className="text-center p-14 bg-slate-800/10 rounded-3xl border border-dashed border-slate-700">
                <p className="text-slate-500">
                  {filter === 'unidad' ? 'No has generado unidades didácticas aún.' :
                   filter === 'sesion' ? 'No has generado sesiones de aprendizaje aún.' :
                   '¡Comienza generando tu primer documento!'}
                </p>
              </div>
            )}
          </div>
        </section>

        <GenerationWizard
          isOpen={wizard.open}
          type={wizard.type}
          onClose={() => setWizard({ ...wizard, open: false })}
          onComplete={handleComplete}
        />
      </main>
    </div>
  )
}

function ActionCard({ title, desc, icon, accentClass, linkColor = 'text-indigo-400', onClick }) {
  return (
    <div
      onClick={onClick}
      className={`p-8 rounded-3xl bg-slate-800/20 border border-white/5 ${accentClass} transition-all cursor-pointer group hover:bg-slate-800/40 hover:-translate-y-1 shadow-lg shadow-black/20`}
    >
      <div className="mb-6 flex">
        <div className="w-14 h-14 bg-slate-900/80 rounded-2xl flex items-center justify-center border border-white/10 group-hover:border-indigo-500/20 transition-all">
          {icon}
        </div>
      </div>
      <h3 className="text-2xl font-bold mb-3 text-white">{title}</h3>
      <p className="text-slate-400 text-sm leading-relaxed mb-8 group-hover:text-slate-300 transition-colors h-10 overflow-hidden line-clamp-2">
        {desc}
      </p>
      <div className={`flex items-center gap-2 ${linkColor} font-bold text-sm group-hover:gap-3 transition-all`}>
        <span>Comenzar</span>
        <ArrowRight size={18} />
      </div>
    </div>
  )
}
