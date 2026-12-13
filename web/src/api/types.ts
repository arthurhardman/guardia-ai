// Espelho dos contratos da API (guardia/api/schemas.py). Mudou lá? Mude aqui.
export type Classe = 'low risk' | 'mid risk' | 'high risk'

export interface Vitals {
  idade: number
  pa_sistolica: number
  pa_diastolica: number
  glicemia_mmol: number
  temperatura_c: number
  freq_cardiaca: number
}

export interface Fator { feature: string; rotulo: string; valor: number; contribuicao: number }

export interface Predicao {
  classe: Classe
  probabilidades: Record<Classe, number>
  limiar_alto: number
  fatores: Fator[]
  model_name: string
}

export interface ForaDaFaixa { rotulo: string; valor: number; minimo: number; maximo: number; unidade: string }
/** Sinais vitais fora do padrão dos dados de treino (Isolation Forest + faixas vistas no treino). */
export interface Anomalia { anomalo: boolean; score: number; alerta: boolean; fora_da_faixa: ForaDaFaixa[] }

export interface Indicador { codigo: string; evidencia: string; confianca: 'baixa' | 'media' | 'alta' }
export interface AnaliseRelato { resumo: string; indicadores: Indicador[]; informacao_suficiente: boolean }
export interface Trecho { doc: string; arquivo: string; pagina: number; texto: string; score: number; citacao: string }
export interface TraceItem { no: string; entrada_resumo: string; saida_resumo: string; ms: number }

export interface AnaliseOut {
  analise_id: string
  predicao: Predicao
  anomalia: Anomalia | null
  analise: AnaliseRelato | null
  trechos: Trecho[]
  parecer: string
  prioridade: boolean
  relato_anon: string
  anon_contagem: Record<string, number>
  consulta_rag: string
  guardrail_removidos: string[]
  erros: string[]
  trace: TraceItem[]
  prompts: { analisador: string; redator: string }
}

export interface Decisao {
  acao: 'aceitar' | 'ajustar' | 'descartar'
  classe_final: Classe
  indicadores_finais: string[]
  justificativa: string
  profissional: string
}

export interface Exemplo { nome: string; vitals: Partial<Vitals>; relato: string }
export interface Saude { status: 'ok'; llm_backend: string; trechos_indice: number; transcricao: boolean }
export interface PerguntaOut { resposta: string; trechos: Trecho[]; erro: string | null }
export type Contexto = 'todos' | 'saude' | 'seguranca'

export interface ItemAuditoria {
  id: string
  ts: string
  classe_sugerida: Classe
  indicadores_sugeridos: string[]
  prioridade: boolean
  decisao: { acao: Decisao['acao']; classe_final: Classe; profissional: string; ts: string } | null
}
export interface Auditoria { total: number; com_decisao: number; taxa_correcao: number; itens: ItemAuditoria[] }

export interface Bastidores {
  arestas: { origem: string; destino: string; condicional: boolean }[]
  mermaid: string
  config: Record<string, unknown>
  modelo: Record<string, unknown> | null
}

export const CLASSE_PT: Record<Classe, string> = {
  'low risk': 'Baixo risco',
  'mid risk': 'Risco médio',
  'high risk': 'Alto risco',
}

export interface IndicadorFonar { codigo: string; pergunta: string; grave: boolean }
