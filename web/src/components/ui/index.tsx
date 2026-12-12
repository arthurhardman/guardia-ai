// Componentes básicos no estilo shadcn/ui, só com Tailwind (sem dependências extras).
import type { ButtonHTMLAttributes, HTMLAttributes, InputHTMLAttributes, LabelHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

type Variante = 'primaria' | 'secundaria' | 'fantasma'
export function Button({ variante = 'primaria', className, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante }) {
  const v = {
    primaria: 'bg-marca-700 text-white hover:bg-marca-600 shadow-sm',
    secundaria: 'bg-white text-slate-800 border border-slate-300 hover:bg-slate-50',
    fantasma: 'text-slate-600 hover:bg-slate-100',
  }[variante]
  return <button className={cx('inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition disabled:opacity-50 disabled:pointer-events-none focus-visible:outline-2 focus-visible:outline-marca-500', v, className)} {...p} />
}

export function Card({ className, ...p }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx('rounded-xl border border-slate-200 bg-white p-5 shadow-sm', className)} {...p} />
}

export function CardTitle({ children, sub }: { children: ReactNode; sub?: ReactNode }) {
  return (
    <div className="mb-3">
      <h2 className="text-base font-semibold text-slate-900">{children}</h2>
      {sub && <p className="text-xs text-slate-500 mt-0.5">{sub}</p>}
    </div>
  )
}

export function Label(p: LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className="block text-xs font-medium text-slate-600 mb-1" {...p} />
}

const campo = 'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-marca-500 focus:outline-none focus:ring-2 focus:ring-marca-200'
export const Input = (p: InputHTMLAttributes<HTMLInputElement>) => <input className={campo} {...p} />
export const Textarea = (p: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea className={campo} {...p} />
export const Select = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select className={campo} {...p} />

type Tom = 'neutro' | 'perigo' | 'alerta' | 'ok' | 'marca'
export function Badge({ tom = 'neutro', children }: { tom?: Tom; children: ReactNode }) {
  const t = {
    neutro: 'bg-slate-100 text-slate-700', perigo: 'bg-red-100 text-red-800', alerta: 'bg-amber-100 text-amber-800',
    ok: 'bg-emerald-100 text-emerald-800', marca: 'bg-marca-100 text-marca-700',
  }[tom]
  return <span className={cx('inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium', t)}>{children}</span>
}

export function Alerta({ tom = 'alerta', titulo, children }: { tom?: 'alerta' | 'perigo' | 'info'; titulo?: ReactNode; children?: ReactNode }) {
  const t = { alerta: 'border-amber-300 bg-amber-50 text-amber-900', perigo: 'border-red-300 bg-red-50 text-red-900', info: 'border-sky-300 bg-sky-50 text-sky-900' }[tom]
  return (
    <div role={tom === 'perigo' ? 'alert' : 'status'} className={cx('rounded-lg border px-4 py-3 text-sm', t)}>
      {titulo && <p className="font-semibold">{titulo}</p>}
      {children && <div className={titulo ? 'mt-1' : ''}>{children}</div>}
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('animate-pulse rounded-lg bg-slate-200', className)} />
}

export { cx }
