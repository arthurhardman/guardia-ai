import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import { CLASSE_PT } from '../api/types'
import { Alerta, Badge, Button, Card, CardTitle, Skeleton } from '../components/ui'

function Metrica({ rotulo, valor, ajuda }: { rotulo: string; valor: string; ajuda?: string }) {
  return (
    <Card className="p-4">
      <p className="text-xs text-slate-500" title={ajuda}>{rotulo}</p>
      <p className="text-2xl font-semibold text-slate-900">{valor}</p>
    </Card>
  )
}

export default function Auditoria() {
  const q = useQuery({ queryKey: ['auditoria'], queryFn: api.auditoria })
  const [sel, setSel] = useState<string | null>(null)
  const det = useQuery({ queryKey: ['analise', sel], queryFn: () => api.analise(sel!), enabled: !!sel })

  if (q.isPending) return <Skeleton className="h-64" />
  if (q.isError) return <Alerta tom="perigo" titulo="Não foi possível carregar a auditoria"><Button variante="secundaria" onClick={() => q.refetch()}>Tentar de novo</Button></Alerta>
  const a = q.data
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Auditoria</h1>
        <p className="text-sm text-slate-500">Cada análise e cada decisão humana ficam registradas, só acrescentando — nada é editado.</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <Metrica rotulo="Análises" valor={String(a.total)} />
        <Metrica rotulo="Com decisão humana" valor={String(a.com_decisao)} />
        <Metrica rotulo="Taxa de correção humana" valor={`${Math.round(a.taxa_correcao * 100)}%`}
          ajuda="Decisões em que a profissional mudou a classe, os indicadores ou descartou a análise." />
      </div>
      {a.itens.length === 0 ? <Alerta tom="info">Nenhuma análise registrada ainda.</Alerta> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500">
              <tr>{['Quando', 'Id', 'Sugestão IA', 'Indicadores IA', '', 'Decisão', 'Classe final', 'Profissional'].map((h, k) => <th key={k} className="px-4 py-2 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {a.itens.map((i) => (
                <tr key={i.id} onClick={() => setSel(i.id)} className={`cursor-pointer hover:bg-marca-50 ${sel === i.id ? 'bg-marca-50' : ''}`}>
                  <td className="px-4 py-2 whitespace-nowrap">{new Date(i.ts).toLocaleString('pt-BR')}</td>
                  <td className="px-4 py-2 font-mono text-xs">{i.id.slice(0, 8)}</td>
                  <td className="px-4 py-2">{CLASSE_PT[i.classe_sugerida]}</td>
                  <td className="px-4 py-2 text-xs">{i.indicadores_sugeridos.join(', ')}</td>
                  <td className="px-4 py-2">{i.prioridade && <span title="prioridade sugerida">🚩</span>}</td>
                  <td className="px-4 py-2">{i.decisao ? <Badge tom={i.decisao.acao === 'aceitar' ? 'ok' : 'alerta'}>{i.decisao.acao}</Badge> : <span className="text-xs text-slate-400">— pendente</span>}</td>
                  <td className="px-4 py-2">{i.decisao ? CLASSE_PT[i.decisao.classe_final] : ''}</td>
                  <td className="px-4 py-2">{i.decisao?.profissional}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      {sel && (
        <Card>
          <CardTitle sub="Registro completo como está no arquivo de auditoria (JSONL).">Análise {sel.slice(0, 8)}</CardTitle>
          {det.isError ? (
            <Alerta tom="perigo" titulo="Não foi possível abrir este registro">
              <p>{(det.error as ApiError).mensagens?.join(' ') ?? String(det.error)}</p>
              <Button variante="secundaria" className="mt-2" onClick={() => det.refetch()}>Tentar de novo</Button>
            </Alerta>
          ) : det.isPending ? <Skeleton className="h-40" /> : (
            <pre className="max-h-[32rem] overflow-auto rounded-lg bg-slate-900 p-4 text-xs text-slate-100">{JSON.stringify(det.data, null, 2)}</pre>
          )}
        </Card>
      )}
    </div>
  )
}
