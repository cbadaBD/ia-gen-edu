import { useState, useEffect } from 'react'
import { Wand2, Loader2, CheckCircle2, ChevronLeft, ChevronRight, X, Zap } from 'lucide-react'
import axios from 'axios'

const authHeader = () => ({ Authorization: `Bearer ${localStorage.getItem('token')}` })

export default function GenerationWizard({ isOpen, onClose, type, onComplete }) {
  const [step, setStep] = useState(1)
  const [loading, setLoading] = useState(false)
  const [streamText, setStreamText] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)

  const [dataOptions, setDataOptions] = useState({ areas: [], grados: [], temas_por_area: {} })
  const [competenciasPorArea, setCompetenciasPorArea] = useState([])
  const [temasDisponibles, setTemasDisponibles] = useState([])

  const [formData, setFormData] = useState({
    area: '', grado: '', competencias: [], temas: '', temas_adicionales: '',
    num_sesiones: 6, producto_final: '',
    titulo_unidad: '', tema: '', titulo_sesion: '', seccion: 'A', duracion: '90 min', metodologia: 'ERCA',
    vincular_unidad: false, unidad_id: ''
  })
  const [unidadesGuardadas, setUnidadesGuardadas] = useState([])
  const [sesionesDeUnidad, setSesionesDeUnidad] = useState([])

  useEffect(() => {
    if (!isOpen) return
    setStep(1)
    setFormData({ 
      area: '', grado: '', competencias: [], temas: '', temas_adicionales: '',
      num_sesiones: 6, producto_final: '', 
      titulo_unidad: '', tema: '', titulo_sesion: '', seccion: 'A', duracion: '90 min', metodologia: 'ERCA',
      vincular_unidad: false, unidad_id: ''
    })
    setSesionesDeUnidad([])
    
    axios.get('/api/data/options').then(res => {
      setDataOptions({ areas: res.data.areas, grados: res.data.grados, temas_por_area: res.data.temas_por_area || {} })
    }).catch(console.error)

    if (type === 'sesion') {
      axios.get('/api/data/documents?type=unidad&limit=50', { headers: authHeader() })
        .then(res => setUnidadesGuardadas(res.data))
        .catch(console.error)
    }
  }, [isOpen, type])

  useEffect(() => {
    if (!formData.area) { setCompetenciasPorArea([]); return }
    axios.get(`/api/data/competencias?area=${encodeURIComponent(formData.area)}`)
      .then(res => setCompetenciasPorArea(res.data || []))
      .catch(() => setCompetenciasPorArea([]))
    setFormData(f => ({ ...f, competencias: [], tema: '' }))
    setTemasDisponibles([])
  }, [formData.area])

  useEffect(() => {
    if (!formData.area || !formData.grado) { setTemasDisponibles([]); return }
    axios.get(`/api/data/temas?area=${encodeURIComponent(formData.area)}&grado=${encodeURIComponent(formData.grado)}`)
      .then(res => setTemasDisponibles(res.data.temas || []))
      .catch(() => setTemasDisponibles([]))
  }, [formData.area, formData.grado])

  if (!isOpen) return null

  const steps = type === 'unidad'
    ? [{ id: 1, title: 'Área y Grado' }, { id: 2, title: 'Competencias y Contexto' }, { id: 3, title: 'Confirmar y Generar' }]
    : [{ id: 1, title: 'Área y Grado' }, { id: 2, title: 'Temática y Metodología' }, { id: 3, title: 'Confirmar y Generar' }]
  const totalSteps = steps.length

  const handleChange = e => {
    const { name, value, type: eType, checked } = e.target
    const val = eType === 'checkbox' ? checked : value
    
    if (name === 'unidad_id' && val) {
      const u = unidadesGuardadas.find(doc => doc.id === val)
      if (u) {
        const areaFromTitle = u.title.split(' - ')[1] || ''
        
        let foundSesiones = []
        if (u.content && u.content.secuencia_de_sesiones) {
          const lines = u.content.secuencia_de_sesiones.split('\n')
          foundSesiones = lines
            .filter(l => l.startsWith('| ') && !l.includes(' | Título | ') && !l.includes('| :---'))
            .map(l => {
              const parts = l.split('|').map(s => s.trim())
              return parts[2] // parts[0] is empty, parts[1] is number, parts[2] is titulo
            })
            .filter(Boolean)
          
          if (foundSesiones.length === 0) {
            foundSesiones = lines
              .filter(l => l.startsWith('Sesión '))
              .map(l => l.split(': ')[1])
              .filter(Boolean)
          }
        }
        
        setSesionesDeUnidad(foundSesiones)

        setFormData(f => ({ 
          ...f, 
          unidad_id: val, 
          titulo_unidad: u.title,
          area: areaFromTitle || f.area,
          titulo_sesion: foundSesiones[0] || f.titulo_sesion,
          tema: foundSesiones[0] || f.tema
        }))
      }
    } else if (name === 'titulo_sesion' && formData.vincular_unidad && sesionesDeUnidad.length > 0) {
      setFormData(f => ({ ...f, titulo_sesion: val, tema: val }))
    } else {
      setFormData(f => ({ ...f, [name]: val }))
    }
  }

  const isStep1Valid = formData.area && formData.grado

  const toggleCompetencia = (num) => {
    const s = String(num)
    const n = formData.competencias.includes(s)
      ? formData.competencias.filter(v => v !== s)
      : [...formData.competencias, s]
    setFormData(f => ({ ...f, competencias: n }))
  }

  const handleGenerate = async () => {
    setLoading(true)
    try {
      const endpoint = type === 'unidad' ? '/api/generate/unidad' : '/api/generate/sesion'
      const competenciasTexto = competenciasPorArea
        .filter(c => formData.competencias.includes(String(c.numero)))
        .map(c => `COMPETENCIA ${c.numero}. ${c.nombre}`)
      const payload = type === 'unidad'
        ? { area: formData.area, grado: formData.grado, titulo_unidad: formData.titulo_unidad, competencias: competenciasTexto, temas: formData.temas + (formData.temas_adicionales ? ', ' + formData.temas_adicionales : ''), num_sesiones: formData.num_sesiones, producto_final: formData.producto_final }
        : { area: formData.area, grado: formData.grado, titulo_unidad: formData.titulo_unidad, titulo_sesion: formData.titulo_sesion || formData.tema, seccion: formData.seccion, duracion: formData.duracion, tema: formData.tema, metodologia: formData.metodologia }
      const res = await axios.post(endpoint, payload, { headers: authHeader() })
      onComplete(res.data)
      onClose()
    } catch (err) {
      if (err.response?.status === 401) alert('Tu sesión ha expirado.')
      else alert('Error en la generación: ' + (err.response?.data?.detail || err.message))
    } finally { setLoading(false) }
  }

  const handleGenerateStream = async () => {
    setIsStreaming(true)
    setStreamText('')
    const competenciasTexto = competenciasPorArea
      .filter(c => formData.competencias.includes(String(c.numero)))
      .map(c => `COMPETENCIA ${c.numero}. ${c.nombre}`)
    const payload = {
      prompt: type === 'unidad'
        ? `Genera una UNIDAD DIDÁCTICA completa para el área de ${formData.area}, grado ${formData.grado}. Título: ${formData.titulo_unidad}. Competencias seleccionadas: ${competenciasTexto.join(', ')}. Temas: ${formData.temas} ${formData.temas_adicionales}. Número de sesiones: ${formData.num_sesiones}. Producto final: ${formData.producto_final}.`
        : `Genera una SESIÓN DE APRENDIZAJE para la unidad "${formData.titulo_unidad}". Título de la sesión: ${formData.titulo_sesion || formData.tema}. Área: ${formData.area}, Grado: ${formData.grado}, Sección: ${formData.seccion}, Duración: ${formData.duracion}. Tema específico: ${formData.tema}. Metodología a usar: ${formData.metodologia}.`
    }
    try {
      const response = await fetch('/api/generate/unidad/stream', {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeader() }, body: JSON.stringify(payload),
      })
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let fullText = '', docId = null, finalContent = null
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const text = decoder.decode(value)
        for (const line of text.split('\n')) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6))
              if (data.chunk) { fullText += data.chunk; setStreamText(fullText) }
              if (data.done && data.id) {
                docId = data.id
                if (data.content) finalContent = data.content
              }
            } catch {}
          }
        }
      }
      if (docId) { 
        const resultPayload = finalContent || { id: docId, contenido_crudo: fullText, titulo: `Unidad Didáctica - ${formData.area}` }
        onComplete(resultPayload)
        onClose() 
      }
    } catch (err) { alert('Error en streaming: ' + err.message) }
    finally { setIsStreaming(false) }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xl transition-all duration-300">
      <div className="w-full max-w-xl bg-[#141824] border border-white/10 rounded-[2.5rem] shadow-[0_25px_50px_-12px_rgba(0,0,0,0.5)] relative overflow-hidden">
        
        {/* Top progress bar */}
        <div className="absolute top-0 left-0 h-0.5 bg-gradient-to-r from-indigo-500 to-purple-500 transition-all duration-500 rounded-full"
          style={{ width: `${(step / totalSteps) * 100}%` }} />

        <div className="p-8">
          {/* Header */}
          <div className="flex justify-between items-start mb-7">
            <div>
              <h2 className="text-xl font-bold text-white">
                Generador de {type === 'unidad' ? 'Unidad Didáctica' : 'Sesión de Aprendizaje'}
              </h2>
              <p className="text-slate-400 text-xs mt-1">Paso {step} de {totalSteps}: {steps[step - 1].title}</p>
            </div>
            <button onClick={onClose} className="p-2 hover:bg-slate-700 rounded-full transition-colors text-slate-400 hover:text-white">
              <X size={18} />
            </button>
          </div>

          {/* Step indicators */}
          <div className="flex items-center gap-2 mb-8">
            {steps.map((s, i) => (
              <div key={s.id} className="flex items-center gap-2">
                <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-bold transition-all
                  ${step > s.id ? 'bg-indigo-500 text-white' : step === s.id ? 'bg-indigo-600 text-white ring-2 ring-indigo-400/30' : 'bg-slate-700 text-slate-500'}`}>
                  {step > s.id ? '✓' : s.id}
                </div>
                {i < steps.length - 1 && (
                  <div className={`h-0.5 w-8 rounded-full transition-all ${step > s.id ? 'bg-indigo-500' : 'bg-slate-700'}`} />
                )}
              </div>
            ))}
          </div>

          {/* Content */}
          <div className="min-h-[240px] mb-7">
            {(loading || isStreaming) ? (
              <div className="flex flex-col items-center justify-center h-60 gap-4">
                <Loader2 className="w-10 h-10 text-indigo-500 animate-spin" />
                <p className="text-base font-medium animate-pulse">Generando con IA...</p>
                {isStreaming && streamText && (
                  <div className="w-full bg-slate-800 rounded-xl p-4 max-h-40 overflow-y-auto text-xs text-slate-300 font-mono whitespace-pre-wrap">
                    {streamText}
                  </div>
                )}
                {!isStreaming && <p className="text-slate-500 text-sm">Esto puede tomar hasta 30 segundos</p>}
              </div>
            ) : (
              <div className="space-y-5">
                {/* Step 1 */}
                {step === 1 && (
                  <div className="space-y-5">
                    {type === 'sesion' && (
                      <div className="bg-slate-800/40 p-4 rounded-2xl border border-white/5 space-y-3">
                        <label className="flex items-center gap-3 cursor-pointer group">
                          <input 
                            type="checkbox" 
                            name="vincular_unidad" 
                            checked={formData.vincular_unidad} 
                            onChange={handleChange}
                            className="w-4 h-4 rounded border-slate-700 bg-slate-900 text-indigo-500 focus:ring-indigo-500/20"
                          />
                          <span className="text-sm font-medium text-slate-300 group-hover:text-white transition-colors">
                            Vincular con una Unidad Didáctica existente
                          </span>
                        </label>

                        {formData.vincular_unidad && (
                          <div className="animate-in fade-in slide-in-from-top-2">
                            <SelectField 
                              label="Seleccionar Unidad" 
                              name="unidad_id" 
                              value={formData.unidad_id} 
                              onChange={handleChange} 
                              options={unidadesGuardadas.map(u => ({ value: u.id, label: u.title }))} 
                            />
                          </div>
                        )}
                      </div>
                    )}

                    {type === 'unidad' && (
                      <InputField label="Título de la Unidad" name="titulo_unidad" value={formData.titulo_unidad} onChange={handleChange} placeholder="Ej: La Materia y sus Propiedades" />
                    )}

                    <div className="grid grid-cols-2 gap-4">
                      <SelectField label="Área Curricular" name="area" value={formData.area} onChange={handleChange} options={dataOptions.areas} />
                      <SelectField label="Grado / Curso" name="grado" value={formData.grado} onChange={handleChange} options={dataOptions.grados} />
                      {formData.area && (
                        <div className="col-span-2 bg-indigo-500/10 border border-indigo-500/20 rounded-xl px-4 py-2.5 text-xs text-indigo-300">
                          Las competencias disponibles se cargarán para <strong>{formData.area}</strong>.
                        </div>
                      )}
                    </div>
                    {type === 'unidad' && (
                      <InputField label="Producto de la Unidad" name="producto_final" value={formData.producto_final} onChange={handleChange} placeholder="Ej: Video, Ensayo, Pódcast..." />
                    )}
                  </div>
                )}

                {/* Step 2 - Unidad */}
                {step === 2 && type === 'unidad' && (
                  <div className="space-y-4">
                    <div>
                      <label className="text-xs font-bold text-slate-400 mb-2 block">
                        Competencias de <span className="text-indigo-400">{formData.area}</span>
                      </label>
                      {competenciasPorArea.length === 0 ? (
                        <div className="text-slate-500 text-xs bg-slate-800 p-3 rounded-xl">No se encontraron competencias para esta área.</div>
                      ) : (
                        <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                          {competenciasPorArea.map(c => {
                            const sel = formData.competencias.includes(String(c.numero))
                            return (
                              <div key={c.numero} onClick={() => toggleCompetencia(c.numero)}
                                className={`p-3 rounded-xl border transition-all cursor-pointer flex items-start gap-3 text-xs
                                  ${sel ? 'bg-indigo-500/15 border-indigo-500/40 text-white' : 'bg-slate-800/40 border-slate-700/40 text-slate-400 hover:border-slate-600'}`}>
                                <div className={`mt-0.5 w-3.5 h-3.5 rounded border flex-shrink-0 flex items-center justify-center transition-colors
                                  ${sel ? 'bg-indigo-500 border-indigo-500' : 'border-slate-600'}`}>
                                  {sel && <CheckCircle2 size={10} className="text-white" />}
                                </div>
                                {c.numero}. {c.nombre}
                              </div>
                            )
                          })}
                        </div>
                      )}
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      {temasDisponibles.length > 0 && (
                        <SelectField label={`Temas sugeridos`} name="temas" value={formData.temas} onChange={handleChange} options={temasDisponibles} />
                      )}
                      <InputField label="Temas adicionales (opcional)" name="temas_adicionales" value={formData.temas_adicionales} onChange={handleChange} placeholder="Ejemplo: Otros temas específicos..." />
                      <InputField label="Número de sesiones" name="num_sesiones" type="number" value={formData.num_sesiones} onChange={handleChange} />
                    </div>
                  </div>
                )}

                {/* Step 2 - Sesión */}
                {step === 2 && type === 'sesion' && (
                  <div className="space-y-4">
                    {formData.vincular_unidad && sesionesDeUnidad.length > 0 ? (
                      <SelectField 
                        label="Sesión a desarrollar (Título)" 
                        name="titulo_sesion" 
                        value={formData.titulo_sesion} 
                        onChange={handleChange} 
                        options={sesionesDeUnidad} 
                      />
                    ) : (
                      <InputField label="Título de la Sesión" name="titulo_sesion" value={formData.titulo_sesion} onChange={handleChange} placeholder="Ej: Identificamos las propiedades de la materia" />
                    )}

                    <div className="grid grid-cols-2 gap-3">
                      <InputField label="Sección" name="seccion" value={formData.seccion} onChange={handleChange} placeholder="Ej: A, B, C" />
                      <InputField label="Duración" name="duracion" value={formData.duracion} onChange={handleChange} placeholder="Ej: 90 minutos, 2 horas" />
                    </div>
                    <InputField label="Título de la Unidad" name="titulo_unidad" value={formData.titulo_unidad} onChange={handleChange} placeholder="Ej: Cuidamos el medio ambiente" disabled={formData.vincular_unidad} />
                    
                    {temasDisponibles.length > 0 && !formData.vincular_unidad
                      ? <SelectField label={`Tema sugerido — ${formData.area} / ${formData.grado}`} name="tema" value={formData.tema} onChange={handleChange} options={temasDisponibles} />
                      : <InputField label="Tema de la Sesión" name="tema" value={formData.tema} onChange={handleChange} placeholder="Ej. Las plantas medicinales" disabled={formData.vincular_unidad} />
                    }
                    <SelectField label="Metodología Activa" name="metodologia" value={formData.metodologia} onChange={handleChange} options={['ERCA', 'ABP', 'Aula Invertida']} />
                  </div>
                )}

                {/* Step 3 - Summary */}
                {step === 3 && (
                  <div className="bg-indigo-500/8 border border-indigo-500/20 p-5 rounded-2xl space-y-4">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="text-emerald-400 w-5 h-5 flex-shrink-0" />
                      <div>
                        <h3 className="font-bold text-white">Resumen de Configuración</h3>
                        <p className="text-slate-400 text-xs">Revisa antes de iniciar la generación.</p>
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <PItem label="Área" val={formData.area} />
                      <PItem label="Grado" val={formData.grado} />
                      <PItem label="Tipo" val={type === 'unidad' ? 'Unidad Didáctica' : 'Sesión de Aprendizaje'} />
                      {type === 'unidad' && <PItem label="N° Sesiones" val={formData.num_sesiones} />}
                    </div>
                    {type === 'unidad' && (
                      <div className="space-y-2">
                        <PItem label="Competencias"
                          val={competenciasPorArea.filter(c => formData.competencias.includes(String(c.numero))).map(c => `${c.numero}. ${c.nombre}`).join(' | ') || 'Ninguna'} />
                        <PItem label="Producto Final" val={formData.producto_final || 'La IA definirá uno apropiado'} />
                      </div>
                    )}
                    {type === 'sesion' && (
                      <div className="space-y-2">
                        <PItem label="Unidad" val={formData.titulo_unidad} />
                        <PItem label="Tema" val={formData.tema} />
                        <PItem label="Metodología" val={formData.metodologia} />
                      </div>
                    )}
                    {type === 'unidad' && (
                      <div className="bg-indigo-900/20 rounded-xl px-3 py-2.5 flex items-center gap-2 text-xs text-indigo-300">
                        <Zap size={13} /> Puedes generar con <strong>streaming</strong> para ver el texto en tiempo real.
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Footer navigation */}
          <div className="flex justify-between items-center pt-5 border-t border-slate-700/50">
            <button
              onClick={() => setStep(s => Math.max(s - 1, 1))}
              disabled={step === 1 || loading || isStreaming}
              className="flex items-center gap-1.5 text-slate-500 hover:text-white disabled:opacity-0 transition-all font-semibold text-sm group"
            >
              <ChevronLeft size={16} className="group-hover:-translate-x-0.5 transition-transform" /> Atrás
            </button>

            <div className="flex gap-2">
              {step < totalSteps ? (
                <button
                  onClick={() => setStep(s => Math.min(s + 1, totalSteps))}
                  disabled={loading || isStreaming || (step === 1 && !isStep1Valid)}
                  className="bg-indigo-600 hover:bg-indigo-500 text-white px-7 py-2.5 rounded-xl transition-all flex items-center gap-2 font-bold text-sm disabled:opacity-40 shadow-lg shadow-indigo-500/20 group"
                >
                  Siguiente <ChevronRight size={16} className="group-hover:translate-x-0.5 transition-transform" />
                </button>
              ) : (
                <>
                  {type === 'unidad' && (
                    <button onClick={handleGenerateStream} disabled={loading || isStreaming}
                      className="border border-indigo-500/50 text-indigo-400 hover:bg-indigo-500/10 px-4 py-2.5 rounded-xl transition-all flex items-center gap-2 font-semibold text-sm disabled:opacity-40">
                      <Zap size={14} /> Streaming
                    </button>
                  )}
                  <button onClick={handleGenerate} disabled={loading || isStreaming}
                    className="bg-indigo-600 hover:bg-indigo-500 px-7 py-2.5 rounded-xl transition-all flex items-center gap-2 font-bold text-sm shadow-lg shadow-indigo-500/20 disabled:opacity-40">
                    {loading ? 'Generando...' : 'Generar'} <Wand2 size={15} />
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function InputField({ label, ...props }) {
  return (
    <div className="space-y-1.5">
      <label className="text-xs font-bold text-slate-400">{label}</label>
      <input className="w-full bg-slate-800/70 border border-slate-700/60 rounded-xl px-3.5 py-2.5 text-sm focus:outline-none focus:border-indigo-500 transition-colors placeholder:text-slate-600 text-white" {...props} />
    </div>
  )
}

function SelectField({ label, options, ...props }) {
  return (
    <div className="space-y-1.5">
      <label className="text-xs font-bold text-slate-400">{label}</label>
      <select className="w-full bg-slate-800/70 border border-slate-700/60 rounded-xl px-3.5 py-2.5 text-sm focus:outline-none focus:border-indigo-500 transition-colors appearance-none text-white" {...props}>
        <option value="" disabled>Selecciona una opción...</option>
        {options.map((opt, i) => (
          <option key={i} value={typeof opt === 'object' ? opt.value : opt}>
            {typeof opt === 'object' ? opt.label : opt}
          </option>
        ))}
      </select>
    </div>
  )
}

function PItem({ label, val }) {
  return (
    <div className="bg-slate-800/50 p-2.5 rounded-xl border border-slate-700/40">
      <label className="text-[9px] font-bold text-slate-500 uppercase tracking-widest block mb-0.5">{label}</label>
      <p className="text-slate-200 text-xs font-medium leading-snug">{val || 'No especificado'}</p>
    </div>
  )
}
