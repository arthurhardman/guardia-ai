import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import { CLASSE_PT, type AnaliseOut, type Classe, type Decisao, type IndicadorFonar } from '../api/types'
import { Alerta, Button, Card, CardTitle, Input, Label, Select, Textarea } from './ui'

const ACOES: Decisao['acao'][] = ['aceitar', 'ajustar', 'descartar']

export function FormDecisao({ a, catalogo }: { a: AnaliseOut; catalogo: IndicadorFonar[] }) {
  const sugeridos = a.analise?.indicadores.map((i) => i.codigo) ?? []
  const [acao, setAcao] = useState<Decisao['acao']>('aceitar')
  const [classe, setClasse] = useState<Classe>(a.predicao.classe)
  const [indicadores, setIndicadores] = useState<string[]>(sugeridos)
  const [justificativa, setJustificativa] = useState('')
  const [profissional, setProfissional] = useState('')
  const [erros, setErros] = useState<string[]>([])
  const m = useMutation({ mutationFn: (d: Decisao) => api.decidir(a.analise_id, d) })

  const enviar = () => {
    const e: string[] = []
    if (justificativa.trim().length < 10) e.push('A justificativa precisa de pelo menos 10 caracteres.')
    if (!profissional.trim()) e.push('Informe a profissional responsável.')
    setErros(e)
    if (e.length) return
    m.mutate({ acao, classe_final: classe, indicadores_finais: indicadores, justificativa, profissional })
  }
  const alternar = (c: string) => setIndicadores((xs) => (xs.includes(c) ? xs.filter((x) => x !== c) : [...xs, c]))

  return (
    <Card>
      <CardTitle sub="A IA sugere; quem decide é você. A decisão fica na auditoria ao lado da sugestão, que nunca é editada.">Decisão da profissional</CardTitle>
      <fieldset className="mb-4">
        <legend className="mb-1 text-xs font-medium text-slate-600">Ação</legend>
        <div className="flex gap-2">
          {ACOES.map((x) => (
            <label key={x} className={`cursor-pointer rounded-lg border px-3 py-1.5 text-sm capitalize ${acao === x ? 'border-marca-500 bg-marca-50 text-marca-700' : 'border-slate-300'}`}>
              <input type="radio" name="acao" value={x} checked={acao === x} onChange={() => setAcao(x)} className="sr-only" />{x}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <Label htmlFor="classe_final">Classe de risco final</Label>
          <Select id="classe_final" value={classe} onChange={(e) => setClasse(e.target.value as Classe)}>
            {(Object.keys(CLASSE_PT) as Classe[]).map((c) => <option key={c} value={c}>{CLASSE_PT[c]}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="profissional">Profissional responsável</Label>
          <Input id="profissional" value={profissional} onChange={(e) => setProfissional(e.target.value)} />
        </div>
      </div>
      <fieldset className="mt-4">
        <legend className="mb-1 text-xs font-medium text-slate-600">Indicadores confirmados</legend>
        <div className="grid max-h-48 gap-1 overflow-y-auto rounded-lg border border-slate-200 p-2 sm:grid-cols-2">
          {catalogo.map((i) => (
            <label key={i.codigo} className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={indicadores.includes(i.codigo)} onChange={() => alternar(i.codigo)} />
              <span className={i.grave ? 'font-semibold text-red-800' : ''}>{i.codigo}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="mt-4">
        <Label htmlFor="justificativa">Justificativa (obrigatória)</Label>
        <Textarea id="justificativa" rows={3} value={justificativa} onChange={(e) => setJustificativa(e.target.value)} />
      </div>
      {erros.length > 0 && <div className="mt-3"><Alerta tom="perigo">{erros.map((e) => <p key={e}>{e}</p>)}</Alerta></div>}
      {m.error && <div className="mt-3"><Alerta tom="perigo">{(m.error as ApiError).mensagens?.join(' ') ?? String(m.error)}</Alerta></div>}
      <div className="mt-4 flex items-center gap-3">
        <Button onClick={enviar} disabled={m.isPending}>{m.isPending ? 'Registrando…' : 'Registrar decisão'}</Button>
        {m.isSuccess && <span className="text-sm text-emerald-700">✓ Decisão registrada na auditoria (análise {a.analise_id.slice(0, 8)}…).</span>}
      </div>
    </Card>
  )
}
