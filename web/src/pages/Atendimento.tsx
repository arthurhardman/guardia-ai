import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import type { Vitals } from '../api/types'
import { FormDecisao } from '../components/FormDecisao'
import { GravadorRelato } from '../components/GravadorRelato'
import { ResultadoAnalise } from '../components/ResultadoAnalise'
import { Alerta, Button, Card, CardTitle, Input, Label, Select, Skeleton, Textarea } from '../components/ui'
import { useUltimaAnalise } from '../ultimaAnalise'

const CAMPOS: { k: keyof Vitals; rotulo: string; passo: number }[] = [
  { k: 'idade', rotulo: 'Idade', passo: 1 },
  { k: 'pa_sistolica', rotulo: 'PA sistólica (mmHg)', passo: 1 },
  { k: 'pa_diastolica', rotulo: 'PA diastólica (mmHg)', passo: 1 },
  { k: 'glicemia_mmol', rotulo: 'Glicemia (mmol/L)', passo: 0.1 },
  { k: 'temperatura_c', rotulo: 'Temperatura (°C)', passo: 0.1 },
  { k: 'freq_cardiaca', rotulo: 'Frequência cardíaca (bpm)', passo: 1 },
]
const PADRAO: Vitals = { idade: 28, pa_sistolica: 110, pa_diastolica: 70, glicemia_mmol: 7, temperatura_c: 36.7, freq_cardiaca: 78 }

export default function Atendimento() {
  const { ultima, setUltima } = useUltimaAnalise()
  const [vitals, setVitals] = useState<Record<keyof Vitals, string>>(
    Object.fromEntries(Object.entries(PADRAO).map(([k, v]) => [k, String(v)])) as Record<keyof Vitals, string>)
  const [relato, setRelato] = useState('')
  const [exemplo, setExemplo] = useState('')
  const exemplos = useQuery({ queryKey: ['exemplos'], queryFn: api.exemplos })
  const catalogo = useQuery({ queryKey: ['fonar'], queryFn: api.fonar })
  const analise = useMutation({
    mutationFn: (v: { vitals: Vitals; relato: string }) => api.analisar(v.vitals, v.relato),
    onSuccess: (a) => setUltima(a),
  })

  const carregar = (nome: string) => {
    setExemplo(nome)
    const ex = exemplos.data?.find((e) => e.nome === nome)
    if (!ex) return
    setVitals({ ...Object.fromEntries(Object.entries({ ...PADRAO, ...ex.vitals }).map(([k, v]) => [k, String(v)])) } as Record<keyof Vitals, string>)
    setRelato(ex.relato)
  }
  const analisar = () => {
    const v = Object.fromEntries(CAMPOS.map((c) => [c.k, Number(vitals[c.k])])) as unknown as Vitals
    analise.mutate({ vitals: v, relato })
  }
  const erro = analise.error as ApiError | null
  const resultado = analise.isSuccess ? analise.data : analise.isIdle ? ultima : null

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Atendimento pré-natal</h1>
        <p className="text-sm text-slate-500">Sinais vitais e relato (opcional) da gestante. Dados sintéticos para demonstração.</p>
      </div>

      <Card>
        <div className="mb-4 max-w-xs">
          <Label htmlFor="exemplo">Carregar exemplo</Label>
          <Select id="exemplo" value={exemplo} onChange={(e) => carregar(e.target.value)}>
            <option value="">—</option>
            {exemplos.data?.map((e) => <option key={e.nome} value={e.nome}>{e.nome}</option>)}
          </Select>
        </div>
        <CardTitle>1. Sinais vitais</CardTitle>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
          {CAMPOS.map((c) => (
            <div key={c.k}>
              <Label htmlFor={c.k}>{c.rotulo}</Label>
              <Input id={c.k} type="number" step={c.passo} value={vitals[c.k]}
                onChange={(e) => setVitals({ ...vitals, [c.k]: e.target.value })} />
            </div>
          ))}
        </div>
        <div className="mt-5">
          <CardTitle sub="Nomes, CPF, telefone e endereço são mascarados antes de qualquer envio à IA.">2. Relato (opcional)</CardTitle>
          <Label htmlFor="relato">Relato da paciente</Label>
          <Textarea id="relato" rows={4} value={relato} onChange={(e) => setRelato(e.target.value)} />
          <GravadorRelato onTexto={(t) => setRelato((r) => (r.trim() ? `${r.trimEnd()} ${t}` : t))} />
        </div>
        <div className="mt-4 flex items-center gap-3">
          <Button onClick={analisar} disabled={analise.isPending}>{analise.isPending ? 'Analisando…' : 'Analisar'}</Button>
          {analise.isPending && <span className="text-xs text-slate-500">modelo → relato → protocolos → parecer</span>}
        </div>
      </Card>

      {erro && (erro.status === 0 ? (
        <Alerta tom="perigo" titulo="Não foi possível falar com a API.">
          <p>Confira se a API está no ar (<code>/api/saude</code> neste mesmo endereço).</p>
          <Button variante="secundaria" className="mt-2" onClick={analisar}>Tentar de novo</Button>
        </Alerta>
      ) : (
        <Alerta tom="perigo" titulo="Não foi possível analisar">{erro.mensagens.map((m) => <p key={m}>{m}</p>)}</Alerta>
      ))}

      {analise.isPending && <div className="space-y-3"><Skeleton className="h-24" /><Skeleton className="h-56" /></div>}
      {resultado && !analise.isPending && catalogo.isError && (
        <Alerta tom="alerta" titulo="Não foi possível carregar o catálogo de indicadores">
          <p>Sem ele, a gravidade dos indicadores e a lista para confirmar na decisão ficam indisponíveis.</p>
          <Button variante="secundaria" className="mt-2" onClick={() => catalogo.refetch()}>Recarregar catálogo</Button>
        </Alerta>
      )}
      {resultado && !analise.isPending && (
        <>
          <ResultadoAnalise a={resultado} catalogo={catalogo.data ?? []} />
          <FormDecisao key={resultado.analise_id} a={resultado} catalogo={catalogo.data ?? []} />
        </>
      )}
    </div>
  )
}
