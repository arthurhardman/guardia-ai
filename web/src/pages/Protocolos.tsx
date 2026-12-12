import { useState } from 'react'
import Markdown from 'react-markdown'
import { useMutation } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import type { Contexto } from '../api/types'
import { Alerta, Button, Card, CardTitle, Input, Label, Select, Skeleton } from '../components/ui'

export default function Protocolos() {
  const [pergunta, setPergunta] = useState('')
  const [contexto, setContexto] = useState<Contexto>('todos')
  const m = useMutation({ mutationFn: () => api.perguntar(pergunta, contexto) })
  const erro = m.error as ApiError | null

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Pergunte aos protocolos</h1>
        <p className="text-sm text-slate-500">Respostas baseadas só nos documentos oficiais indexados, sempre com a página citada.</p>
      </div>
      <Card>
        <form className="grid gap-3 md:grid-cols-[1fr_180px_auto] md:items-end" onSubmit={(e) => { e.preventDefault(); if (pergunta.trim().length >= 3) m.mutate() }}>
          <div>
            <Label htmlFor="pergunta">Pergunta</Label>
            <Input id="pergunta" placeholder="Ex.: quando encaminhar gestante hipertensa ao alto risco?" value={pergunta} onChange={(e) => setPergunta(e.target.value)} />
          </div>
          <div>
            <Label htmlFor="contexto">Buscar em</Label>
            <Select id="contexto" value={contexto} onChange={(e) => setContexto(e.target.value as Contexto)}>
              <option value="todos">Todos</option>
              <option value="saude">Saúde</option>
              <option value="seguranca">Segurança</option>
            </Select>
          </div>
          <Button type="submit" disabled={m.isPending}>{m.isPending ? 'Buscando…' : 'Perguntar'}</Button>
        </form>
      </Card>
      {erro && <Alerta tom="perigo" titulo="Não foi possível consultar">{erro.mensagens.join(' ')}</Alerta>}
      {m.isPending && <Skeleton className="h-40" />}
      {m.data && (
        <>
          {m.data.erro && <Alerta tom="alerta">{m.data.erro}</Alerta>}
          {m.data.resposta && (
            <Card><CardTitle>Resposta</CardTitle><div className="prose-parecer text-sm"><Markdown>{m.data.resposta}</Markdown></div></Card>
          )}
          {m.data.trechos.length > 0 && (
            <Card>
              <CardTitle sub="Similaridade de cosseno entre a pergunta e o trecho (1 = idêntico).">Trechos usados</CardTitle>
              <ul className="divide-y divide-slate-100">
                {m.data.trechos.map((t, k) => (
                  <li key={k} className="py-3 text-sm">
                    <p className="font-medium">{t.citacao} <span className="text-xs font-normal text-slate-500">· similaridade {t.score.toFixed(2)}</span></p>
                    <p className="mt-1 whitespace-pre-line text-slate-600">{t.texto}</p>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </div>
  )
}
