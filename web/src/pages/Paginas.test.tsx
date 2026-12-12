import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { vi, beforeEach } from 'vitest'
import Protocolos from './Protocolos'
import Auditoria from './Auditoria'
import Bastidores from './Bastidores'
import { renderApp } from '../test/render'
import type { AnaliseOut } from '../api/types'

vi.mock('../components/Mermaid', () => ({ Mermaid: ({ codigo }: { codigo: string }) => <pre data-testid="mermaid">{codigo}</pre> }))
vi.mock('../api/client', async (orig) => {
  const real = await orig<typeof import('../api/client')>()
  return { ...real, api: { perguntar: vi.fn(), auditoria: vi.fn(), bastidores: vi.fn(), analise: vi.fn() } }
})
const { api } = await import('../api/client')
const m = api as unknown as Record<string, ReturnType<typeof vi.fn>>

const BAST = { arestas: [{ origem: 'explicar', destino: 'buscar_protocolos', condicional: true }], mermaid: 'graph TD; a-->b',
  config: { llm_backend: 'mock', anthropic_api_key_definida: false }, modelo: { model_name: 'RandomForest', recall_high_test: 0.87 } }

beforeEach(() => { vi.clearAllMocks(); m.bastidores.mockResolvedValue(BAST) })

test('protocolos shows answer and sources', async () => {
  const u = userEvent.setup()
  m.perguntar.mockResolvedValue({ resposta: 'Encaminhar ao alto risco [Manual, p. 22]', erro: null,
    trechos: [{ doc: 'Manual', arquivo: 'm.pdf', pagina: 22, texto: 'Hipertensão arterial crônica', score: 0.71, citacao: '[Manual, p. 22]' }] })
  renderApp(<Protocolos />)
  await u.type(screen.getByLabelText('Pergunta'), 'quando encaminhar?')
  await u.selectOptions(screen.getByLabelText('Buscar em'), 'saude')
  await u.click(screen.getByRole('button', { name: 'Perguntar' }))
  expect(await screen.findByText(/Encaminhar ao alto risco/)).toBeInTheDocument()
  expect(screen.getByText('Hipertensão arterial crônica')).toBeInTheDocument()
  expect(m.perguntar).toHaveBeenCalledWith('quando encaminhar?', 'saude')
})

test('protocolos shows api error message', async () => {
  const u = userEvent.setup()
  m.perguntar.mockResolvedValue({ resposta: '', trechos: [], erro: 'Base de protocolos não carregada.' })
  renderApp(<Protocolos />)
  await u.type(screen.getByLabelText('Pergunta'), 'pré-eclâmpsia')
  await u.click(screen.getByRole('button', { name: 'Perguntar' }))
  expect(await screen.findByText(/Base de protocolos não carregada/)).toBeInTheDocument()
})

test('auditoria shows rate and rows', async () => {
  m.auditoria.mockResolvedValue({ total: 2, com_decisao: 1, taxa_correcao: 0.5, itens: [
    { id: 'aaaa1111-x', ts: '2026-12-12T10:00:00+00:00', classe_sugerida: 'high risk', indicadores_sugeridos: ['AMEACA'], prioridade: true,
      decisao: { acao: 'ajustar', classe_final: 'mid risk', profissional: 'Enf. Ana', ts: '' } },
    { id: 'bbbb2222-y', ts: '2026-12-12T09:00:00+00:00', classe_sugerida: 'low risk', indicadores_sugeridos: [], prioridade: false, decisao: null },
  ] })
  renderApp(<Auditoria />)
  expect(await screen.findByText('50%')).toBeInTheDocument()
  expect(screen.getByText('aaaa1111')).toBeInTheDocument()
  expect(screen.getByText('Enf. Ana')).toBeInTheDocument()
  expect(screen.getByText(/pendente/)).toBeInTheDocument()
})

test('bastidores without analysis asks to run one', async () => {
  renderApp(<Bastidores />)
  expect(await screen.findByText(/Rode uma análise na tela Atendimento/)).toBeInTheDocument()
  expect(await screen.findByTestId('mermaid')).toHaveTextContent('graph TD')
  expect(screen.getByText(/RandomForest/)).toBeInTheDocument()
})

test('bastidores with last analysis shows trace ms and prompts', async () => {
  const u = userEvent.setup()
  const ultima = { analise_id: 'abc', relato_anon: 'relato [NOME]', consulta_rag: 'consulta x', trechos: [], guardrail_removidos: [],
    trace: [{ no: 'prever_risco', entrada_resumo: 'in', saida_resumo: 'high risk', ms: 63.8 }],
    prompts: { analisador: 'PROMPT DO ANALISADOR', redator: 'PROMPT DO REDATOR' } } as unknown as AnaliseOut
  renderApp(<Bastidores />, { ultima })
  expect(await screen.findByText('prever_risco')).toBeInTheDocument()
  expect(screen.getByText('63.8 ms')).toBeInTheDocument()
  expect(screen.getByText('consulta x')).toBeInTheDocument()
  await u.click(screen.getByRole('tab', { name: 'Redator do parecer' }))
  expect(screen.getByText('PROMPT DO REDATOR')).toBeInTheDocument()
})

test('bastidores api down shows error with retry', async () => {
  const u = userEvent.setup()
  const { ApiError } = await import('../api/client')
  m.bastidores.mockReset().mockRejectedValueOnce(new ApiError(0, ['Não foi possível falar com a API.'])).mockResolvedValue(BAST)
  renderApp(<Bastidores />)
  await u.click(await screen.findByRole('button', { name: 'Tentar de novo' }))
  expect(await screen.findByTestId('mermaid')).toHaveTextContent('graph TD')
})

test('auditoria detail failure shows message, not blank', async () => {
  const u = userEvent.setup()
  const { ApiError } = await import('../api/client')
  m.auditoria.mockResolvedValue({ total: 1, com_decisao: 0, taxa_correcao: 0, itens: [
    { id: 'cccc3333-z', ts: '2026-12-12T09:00:00+00:00', classe_sugerida: 'low risk', indicadores_sugeridos: [], prioridade: false, decisao: null }] })
  m.analise.mockRejectedValue(new ApiError(404, ['Análise não encontrada.']))
  renderApp(<Auditoria />)
  await u.click(await screen.findByText('cccc3333'))
  expect(await screen.findByText('Análise não encontrada.')).toBeInTheDocument()
})
