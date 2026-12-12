import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import { Mermaid } from '../components/Mermaid'
import { Alerta, Button, Card, CardTitle, Skeleton, cx } from '../components/ui'
import { useUltimaAnalise } from '../ultimaAnalise'

const ABAS = [
  { k: 'analisador', rotulo: 'Analisador de relato' },
  { k: 'redator', rotulo: 'Redator do parecer' },
  { k: 'relato', rotulo: 'Relato anonimizado' },
] as const

export default function Bastidores() {
  const b = useQuery({ queryKey: ['bastidores'], queryFn: api.bastidores })
  const { ultima } = useUltimaAnalise()
  const [aba, setAba] = useState<(typeof ABAS)[number]['k']>('analisador')
  const maxMs = Math.max(1, ...(ultima?.trace.map((t) => t.ms) ?? [1]))
  const total = ultima?.trace.reduce((s, t) => s + t.ms, 0) ?? 0
  const textoAba = ultima ? { analisador: ultima.prompts.analisador, redator: ultima.prompts.redator, relato: ultima.relato_anon }[aba] : ''

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Bastidores</h1>
        <p className="text-sm text-slate-500">O que acontece por trás de uma análise: o grafo, cada etapa, os prompts e a configuração.</p>
      </div>

      <Card>
        <CardTitle sub="Gerado pelo próprio LangGraph (GET /api/bastidores). Linha tracejada = aresta condicional.">O grafo</CardTitle>
        {b.isError ? (
          <Alerta tom="perigo" titulo="Não foi possível carregar os bastidores">
            <p>{(b.error as ApiError).mensagens?.join(' ') ?? String(b.error)}</p>
            <Button variante="secundaria" className="mt-2" onClick={() => b.refetch()}>Tentar de novo</Button>
          </Alerta>
        ) : b.data ? <Mermaid codigo={b.data.mermaid} /> : <Skeleton className="h-64" />}
      </Card>

      <Card>
        <CardTitle sub={ultima ? `Tempo total ${total.toFixed(0)} ms · análise ${ultima.analise_id}` : undefined}>Última análise, etapa por etapa</CardTitle>
        {!ultima ? <Alerta tom="info">Rode uma análise na tela Atendimento para ver o trace aqui.</Alerta> : (
          <div className="space-y-5">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-slate-500"><tr><th className="py-1">Nó</th><th>Entrada</th><th>Saída</th><th className="w-48">Tempo</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {ultima.trace.map((t) => (
                  <tr key={t.no} className="align-top">
                    <td className="py-2 pr-3 font-mono text-xs font-semibold">{t.no}</td>
                    <td className="py-2 pr-3 text-xs text-slate-600">{t.entrada_resumo}</td>
                    <td className="py-2 pr-3 text-xs text-slate-600">{t.saida_resumo}</td>
                    <td className="py-2">
                      <div className="h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-marca-500" style={{ width: `${(t.ms / maxMs) * 100}%` }} /></div>
                      <span className="text-xs text-slate-500">{t.ms.toFixed(1)} ms</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div>
              <p className="text-xs font-medium text-slate-600">Consulta enviada ao RAG</p>
              <p className="rounded-lg bg-slate-50 p-2 font-mono text-xs">{ultima.consulta_rag}</p>
            </div>
            {ultima.guardrail_removidos.length > 0 && <Alerta tom="alerta" titulo="Frases removidas pelo guardrail">{ultima.guardrail_removidos.join(' | ')}</Alerta>}
            <div>
              <div role="tablist" className="flex gap-1 border-b border-slate-200">
                {ABAS.map((x) => (
                  <button key={x.k} role="tab" aria-selected={aba === x.k} onClick={() => setAba(x.k)}
                    className={cx('px-3 py-2 text-sm', aba === x.k ? 'border-b-2 border-marca-600 font-semibold text-marca-700' : 'text-slate-500')}>{x.rotulo}</button>
                ))}
              </div>
              <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-b-lg bg-slate-900 p-4 text-xs text-slate-100">{textoAba || '(não executado nesta análise)'}</pre>
            </div>
          </div>
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle sub="Variáveis de ambiente → .env → padrão (guardia/config.py). A chave nunca aparece.">Configuração em uso</CardTitle>
          <pre className="overflow-auto text-xs">{b.data ? JSON.stringify(b.data.config, null, 2) : '…'}</pre>
        </Card>
        <Card>
          <CardTitle sub="models/metadata.json">Modelo de ML carregado</CardTitle>
          <pre className="overflow-auto text-xs">{b.data?.modelo ? JSON.stringify(
            Object.fromEntries(['model_name', 'trained_at', 'n_raw', 'n_unique', 'n_invalid', 'recall_high_test']
              .filter((k) => k in b.data!.modelo!).map((k) => [k, b.data!.modelo![k]])), null, 2) : '…'}</pre>
        </Card>
      </div>
    </div>
  )
}
