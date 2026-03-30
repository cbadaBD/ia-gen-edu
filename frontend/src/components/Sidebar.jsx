import React, { useState, useEffect } from 'react'
import { Trophy, Flame, FileText, Award, LogOut, ChevronRight, LayoutDashboard, BookOpen, FilePlus, Settings } from 'lucide-react'
import axios from 'axios'

export default function Sidebar({ setUser, onAction, activeFilter }) {
  const [stats, setStats] = useState(null)

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const res = await axios.get('/api/auth/stats', {
          headers: { Authorization: `Bearer ${localStorage.getItem('token')}` }
        })
        setStats(res.data)
      } catch (err) {
        console.error('Error fetching stats', err)
      }
    }
    fetchStats()
  }, [])

  const handleLogout = () => {
    localStorage.removeItem('token')
    setUser(null)
  }

  if (!stats) return <div className="w-64 h-screen bg-slate-900 border-r border-slate-800 animate-pulse" />

  const { level, racha, stats: userStats } = stats

  return (
    <div className="w-64 h-screen bg-slate-900/70 backdrop-blur-xl border-r border-slate-800/60 flex flex-col p-5 sticky top-0 overflow-y-auto flex-shrink-0">
      
      {/* Branding */}
      <div className="flex items-center gap-3 mb-8">
        <div className="w-9 h-9 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-xl flex items-center justify-center shadow-lg shadow-indigo-500/30 flex-shrink-0">
          <Trophy className="text-white w-5 h-5" />
        </div>
        <div>
          <h2 className="font-bold text-base leading-tight">Master Panel</h2>
          <span className="text-[10px] text-indigo-400 font-bold tracking-widest uppercase">Premium</span>
        </div>
      </div>

      {/* Level Progress Card */}
      <div className="bg-slate-800/50 rounded-2xl p-4 border border-slate-700/40 mb-5">
        <div className="flex justify-between items-center mb-2">
          <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
            {level.nombre}
          </span>
          <span className="text-[10px] text-indigo-400 font-bold">{userStats.puntos} PTS</span>
        </div>
        <div className="h-1.5 w-full bg-slate-700 rounded-full overflow-hidden mb-1">
          <div
            className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 transition-all duration-700 rounded-full"
            style={{ width: `${level.progreso * 100}%` }}
          />
        </div>
        <div className="flex justify-between text-[10px] text-slate-600 font-bold">
          <span>{userStats.puntos} PTS</span>
          <span>Next Lvl</span>
        </div>
      </div>

      {/* Stats Row */}
      <div className="grid grid-cols-2 gap-2 mb-6">
        <StatBox icon={<Flame className={`w-4 h-4 ${racha > 0 ? 'text-orange-400' : 'text-slate-600'}`} />} val={`${racha} Días`} label="Racha" />
        <StatBox icon={<FileText className="w-4 h-4 text-indigo-400" />} val={userStats.docs_generados} label="Docs" />
      </div>

      {/* Achievements */}
      <div className="mb-7">
        <p className="text-[10px] font-bold text-slate-500 uppercase tracking-[0.2em] mb-3 flex items-center gap-1.5">
          <Award size={11} /> Logros: 0/8
        </p>
        <div className="grid grid-cols-4 gap-1.5">
          {['🌱', '📝', '✨', '🏆', '🎯', '🔥', '💡', '⭐'].map((e, i) => (
            <div key={i} className="w-8 h-8 bg-slate-800/60 rounded-lg flex items-center justify-center text-sm opacity-40 hover:opacity-80 transition-opacity cursor-default">
              {e}
            </div>
          ))}
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1">
        <NavItem
          icon={<LayoutDashboard size={18} />}
          label="Dashboard"
          active={activeFilter === 'all'}
          onClick={() => onAction?.('dashboard')}
        />
        <NavItem
          icon={<FilePlus size={18} />}
          label="Unidad Didáctica"
          active={activeFilter === 'unidad'}
          onClick={() => onAction?.('nueva_unidad')}
        />
        <NavItem
          icon={<FilePlus size={18} />}
          label="Sesión de Aprendizaje"
          active={activeFilter === 'sesion'}
          onClick={() => onAction?.('nueva_sesion')}
        />
        <NavItem
          icon={<Award size={18} />}
          label="Mis Badges"
          onClick={() => onAction?.('badges')}
        />
        <NavItem
          icon={<Settings size={18} />}
          label="Ajustes"
          onClick={() => onAction?.('settings')}
        />
      </nav>

      {/* Logout */}
      <button
        onClick={handleLogout}
        className="mt-6 flex items-center gap-3 text-slate-500 hover:text-red-400 font-medium transition-colors p-2 rounded-xl hover:bg-red-500/10 text-sm"
      >
        <LogOut className="w-4 h-4" />
        <span>Cerrar Sesión</span>
      </button>
    </div>
  )
}

function StatBox({ icon, val, label }) {
  return (
    <div className="bg-slate-800/30 p-3 rounded-xl border border-slate-700/30 flex flex-col items-center gap-1">
      {icon}
      <span className="text-sm font-bold text-white">{val}</span>
      <span className="text-[9px] uppercase text-slate-500 font-bold tracking-widest">{label}</span>
    </div>
  )
}

function NavItem({ icon, label, active = false, onClick }) {
  return (
    <div
      onClick={onClick}
      className={`flex items-center justify-between p-3 rounded-xl cursor-pointer transition-all group
        ${active
          ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-500/20'
          : 'text-slate-400 hover:bg-slate-800 hover:text-white'
        }`}
    >
      <div className="flex items-center gap-3">
        {icon}
        <span className="font-semibold text-sm">{label}</span>
      </div>
      <ChevronRight
        size={14}
        className={`transition-all ${active ? 'opacity-100' : 'opacity-0 group-hover:opacity-60 group-hover:translate-x-0.5'}`}
      />
    </div>
  )
}
