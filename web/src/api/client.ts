import type {
  AnaliseOut, Auditoria, Bastidores, Contexto, Decisao, Exemplo, IndicadorFonar, PerguntaOut, Saude, Vitals,
} from './types'

/** Erro vindo da API (status HTTP) ou da rede (status 0 = API inacessível). */
export class ApiError extends Error {
  status: number
  mensagens: string[]
  constructor(status: number, mensagens: string[]) {
    super(mensagens.join('; '))
    this.status = status
    this.mensagens = mensagens
  }
}

const SEM_API = 'Não foi possível falar com a API.'
const PROXY_SEM_API = [502, 503, 504]

async function chamar<T>(caminho: string, init?: RequestInit): Promise<T> {
  let r: Response
  try {
    r = await fetch(`/api${caminho}`, {
      ...init,
      // JSON por padrão; corpo binário (áudio) leva o próprio Content-Type.
      headers: { ...(typeof init?.body === 'string' ? { 'Content-Type': 'application/json' } : {}), ...(init?.headers ?? {}) },
    })
  } catch {
    throw new ApiError(0, [SEM_API])
  }
  // 502/503/504 vêm do proxy (nginx no Docker, Vite no dev) quando a API está fora do ar.
  if (PROXY_SEM_API.includes(r.status)) throw new ApiError(0, [SEM_API])
  if (!r.ok) {
    let mensagens = [`Erro ${r.status}`]
    try {
      const corpo = await r.json()
      const d = corpo?.detail
      mensagens = Array.isArray(d) ? d.map(String) : d ? [String(d)] : mensagens
    } catch { /* corpo não-JSON */ }
    throw new ApiError(r.status, mensagens)
  }
  return r.json() as Promise<T>
}

const post = <T>(caminho: string, corpo: unknown) =>
  chamar<T>(caminho, { method: 'POST', body: JSON.stringify(corpo) })

export const api = {
  analisar: (vitals: Vitals, relato: string) => post<AnaliseOut>('/analises', { vitals, relato }),
  decidir: (id: string, d: Decisao) => post<{ ok: true }>(`/analises/${id}/decisao`, d),
  analise: (id: string) => chamar<{ analise: Record<string, unknown>; decisao: Record<string, unknown> | null }>(`/analises/${id}`),
  perguntar: (pergunta: string, contexto: Contexto) => post<PerguntaOut>('/protocolos/perguntar', { pergunta, contexto }),
  auditoria: () => chamar<Auditoria>('/auditoria'),
  bastidores: () => chamar<Bastidores>('/bastidores'),
  saude: () => chamar<Saude>('/saude'),
  exemplos: () => chamar<Exemplo[]>('/exemplos'),
  fonar: () => chamar<IndicadorFonar[]>('/fonar'),
  transcrever: (wav: Blob) =>
    chamar<{ texto: string }>('/transcricoes', { method: 'POST', body: wav, headers: { 'Content-Type': 'audio/wav' } }),
}
