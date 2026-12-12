import { useState } from 'react'
import { NavLink, Outlet } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Aviso } from './Aviso'
import { cx } from './ui'

const ITENS = [
  { para: '/', rotulo: 'Atendimento', icone: '🩺' },
  { para: '/protocolos', rotulo: 'Pergunte aos protocolos', icone: '📚' },
  { para: '/auditoria', rotulo: 'Auditoria', icone: '🧾' },
  { para: '/bastidores', rotulo: 'Bastidores', icone: '⚙️' },
]

function StatusApi() {
  const { data, isError } = useQuery({ queryKey: ['saude'], queryFn: api.saude, refetchInterval: 30_000, retry: false })
  if (isError) return <span className="text-xs text-red-600">● API fora do ar</span>
  if (!data) return <span className="text-xs text-slate-400">● conectando…</span>
  return <span className="text-xs text-emerald-700">● API ok · LLM {data.llm_backend} · {data.trechos_indice} trechos</span>
}

export function Layout() {
  const [aberto, setAberto] = useState(false)
  const nav = (
    <nav aria-label="Navegação principal" className="flex flex-col gap-1">
      {ITENS.map((i) => (
        <NavLink key={i.para} to={i.para} end onClick={() => setAberto(false)}
          className={({ isActive }) => cx('flex items-center gap-3 rounded-lg px-3 py-2 text-sm',
            isActive ? 'bg-marca-100 text-marca-700 font-semibold' : 'text-slate-600 hover:bg-slate-100')}>
          <span aria-hidden>{i.icone}</span>{i.rotulo}
        </NavLink>
      ))}
    </nav>
  )
  return (
    <div className="min-h-screen flex flex-col">
      <Aviso />
      <div className="flex flex-1">
        <aside className="hidden md:flex w-64 shrink-0 flex-col gap-6 border-r border-slate-200 bg-white p-5">
          <Marca />
          {nav}
          <div className="mt-auto"><StatusApi /></div>
        </aside>
        <div className="flex-1 min-w-0">
          <header className="md:hidden flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
            <Marca />
            <button aria-label="Abrir menu" onClick={() => setAberto(!aberto)} className="rounded-lg p-2 hover:bg-slate-100">☰</button>
          </header>
          {aberto && <div className="md:hidden border-b border-slate-200 bg-white p-3">{nav}</div>}
          <main className="mx-auto max-w-6xl p-4 md:p-8"><Outlet /></main>
        </div>
      </div>
    </div>
  )
}

function Marca() {
  return (
    <div className="flex items-center gap-2">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-marca-700 text-lg text-white">🛡️</span>
      <div>
        <p className="font-semibold leading-tight text-slate-900">Guardiã AI</p>
        <p className="text-[11px] text-slate-500 leading-tight">apoio ao pré-natal</p>
      </div>
    </div>
  )
}
