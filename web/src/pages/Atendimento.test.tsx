import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { vi, beforeEach } from 'vitest'
import Atendimento from './Atendimento'
import { renderApp } from '../test/render'
import { ApiError } from '../api/client'
import type { AnaliseOut } from '../api/types'

const ANALISE: AnaliseOut = {
  analise_id: 'abc12345-0000', prioridade: true, relato_anon: 'Meu companheiro [NOME] disse que se eu for embora ele me mata.',
  anon_contagem: { NOME: 1 }, consulta_rag: 'gestação de risco alto', guardrail_removidos: [], erros: [],
  predicao: { classe: 'high risk', probabilidades: { 'low risk': 0.01, 'mid risk': 0.01, 'high risk': 0.98 }, limiar_alto: 0.35, model_name: 'RandomForest',
    fatores: [{ feature: 'SystolicBP', rotulo: 'PA sistólica', valor: 158, contribuicao: 0.27 }] },
  analise: { resumo: 'Relato de ameaça.', informacao_suficiente: true,
    indicadores: [{ codigo: 'AMEACA_MORTE', evidencia: 'se eu for embora ele me mata', confianca: 'alta' }] },
  trechos: [{ doc: 'FONAR', arquivo: 'f.pdf', pagina: 4, texto: 'texto do trecho', score: 0.6, citacao: '[FONAR, p. 4]' }],
  parecer: '**Síntese:** alto risco [FONAR, p. 4]', trace: [], prompts: { analisador: '', redator: '' },
  anomalia: null,
}

vi.mock('../api/client', async (orig) => {
  const real = await orig<typeof import('../api/client')>()
  return {
    ...real,
    api: {
      exemplos: vi.fn(), fonar: vi.fn(), analisar: vi.fn(), decidir: vi.fn(), saude: vi.fn(), transcrever: vi.fn(),
    },
  }
})
vi.mock('../audio/gravador', () => ({
  gravarAudio: vi.fn(async () => ({ parar: async () => new Blob(['wav'], { type: 'audio/wav' }), cancelar: () => {} })),
}))
const { api } = await import('../api/client')
const m = api as unknown as Record<string, ReturnType<typeof vi.fn>>

beforeEach(() => {
  vi.clearAllMocks()
  m.exemplos.mockResolvedValue([{ nome: 'caso_alto_risco', vitals: { idade: 34, pa_sistolica: 158 }, relato: 'Meu companheiro Ricardo bebe.' }])
  m.fonar.mockResolvedValue([{ codigo: 'AMEACA_MORTE', pergunta: 'Houve ameaça de morte?', grave: true }])
  m.saude.mockResolvedValue({ status: 'ok', llm_backend: 'mock', trechos_indice: 10, transcricao: false })
})

test('fills example and shows result', async () => {
  const u = userEvent.setup()
  m.analisar.mockResolvedValue(ANALISE)
  renderApp(<Atendimento />)
  await screen.findByRole('option', { name: 'caso_alto_risco' })
  await u.selectOptions(screen.getByLabelText('Carregar exemplo'), 'caso_alto_risco')
  expect(screen.getByLabelText('Relato da paciente')).toHaveValue('Meu companheiro Ricardo bebe.')
  expect(screen.getByLabelText('PA sistólica (mmHg)')).toHaveValue(158)
  await u.click(screen.getByRole('button', { name: 'Analisar' }))
  expect(await screen.findByText('Alto risco', { selector: 'p' })).toBeInTheDocument()
  expect(screen.getByText(/Prioridade sugerida/)).toBeInTheDocument()
  expect(screen.getByText('AMEACA_MORTE', { selector: 'code' })).toBeInTheDocument()
  expect(screen.getByText(/se eu for embora ele me mata/)).toBeInTheDocument()
  expect(screen.getAllByText(/\[FONAR, p\. 4\]/).length).toBeGreaterThan(0)
  expect(m.analisar.mock.calls[0][0].pa_sistolica).toBe(158)
})

test('shows portuguese validation errors', async () => {
  const u = userEvent.setup()
  m.analisar.mockRejectedValue(new ApiError(422, ['pa_diastolica deve ser menor que pa_sistolica']))
  renderApp(<Atendimento />)
  await u.click(await screen.findByRole('button', { name: 'Analisar' }))
  expect(await screen.findByText('pa_diastolica deve ser menor que pa_sistolica')).toBeInTheDocument()
})

test('api down shows retry', async () => {
  const u = userEvent.setup()
  m.analisar.mockRejectedValueOnce(new ApiError(0, ['Não foi possível falar com a API.'])).mockResolvedValueOnce(ANALISE)
  renderApp(<Atendimento />)
  await u.click(await screen.findByRole('button', { name: 'Analisar' }))
  expect(await screen.findByText(/Não foi possível falar com a API/)).toBeInTheDocument()
  await u.click(screen.getByRole('button', { name: 'Tentar de novo' }))
  expect(await screen.findByText('Alto risco', { selector: 'p' })).toBeInTheDocument()
})

test('decision requires justification and confirms', async () => {
  const u = userEvent.setup()
  m.analisar.mockResolvedValue(ANALISE)
  m.decidir.mockResolvedValue({ ok: true })
  renderApp(<Atendimento />)
  await u.click(await screen.findByRole('button', { name: 'Analisar' }))
  await screen.findByText('Alto risco', { selector: 'p' })
  await u.type(screen.getByLabelText('Profissional responsável'), 'Enf. Ana')
  await u.type(screen.getByLabelText(/Justificativa/), 'curta')
  await u.click(screen.getByRole('button', { name: 'Registrar decisão' }))
  expect(await screen.findByText(/pelo menos 10 caracteres/)).toBeInTheDocument()
  expect(m.decidir).not.toHaveBeenCalled()
  await u.type(screen.getByLabelText(/Justificativa/), ' mas agora suficiente')
  await u.click(screen.getByRole('button', { name: 'Registrar decisão' }))
  await waitFor(() => expect(m.decidir).toHaveBeenCalled())
  expect(m.decidir.mock.calls[0][1]).toMatchObject({ acao: 'aceitar', classe_final: 'high risk', indicadores_finais: ['AMEACA_MORTE'] })
  expect(await screen.findByText(/Decisão registrada/)).toBeInTheDocument()
})

test('fonar catalog failure is shown, never downgrades a grave indicator', async () => {
  const u = userEvent.setup()
  m.fonar.mockReset().mockRejectedValueOnce(new ApiError(0, ['Não foi possível falar com a API.']))
    .mockResolvedValue([{ codigo: 'AMEACA_MORTE', pergunta: 'Houve ameaça de morte?', grave: true }])
  m.analisar.mockResolvedValue(ANALISE)
  renderApp(<Atendimento />)
  await u.click(screen.getByRole('button', { name: 'Analisar' }))
  expect(await screen.findByText(/catálogo de indicadores/i)).toBeInTheDocument()
  expect(screen.queryByText('atenção')).not.toBeInTheDocument()
  await u.click(screen.getByRole('button', { name: 'Recarregar catálogo' }))
  expect(await screen.findByText('grave')).toBeInTheDocument()
})

test('mostra alerta de sinais fora do padrão dos dados de treino', async () => {
  const u = userEvent.setup()
  m.analisar.mockResolvedValue({
    ...ANALISE,
    anomalia: { anomalo: true, score: -0.01, alerta: true,
      fora_da_faixa: [{ rotulo: 'PA diastólica', valor: 104, minimo: 49, maximo: 100, unidade: 'mmHg' }] },
  })
  renderApp(<Atendimento />)
  await u.click(screen.getByRole('button', { name: 'Analisar' }))
  expect(await screen.findByText('Sinais vitais fora do padrão dos dados de treino')).toBeInTheDocument()
  expect(screen.getByText(/O modelo de risco nunca viu um caso assim\. Confira a digitação e confie menos na previsão\./)).toBeInTheDocument()
  expect(screen.getByText('PA diastólica: 104 mmHg (no treino: 49 a 100)')).toBeInTheDocument()
  expect(screen.getByText(/combinação atípica entre os sinais vitais/)).toBeInTheDocument()
})

test('sem alerta de anomalia quando dentro do padrão', async () => {
  const u = userEvent.setup()
  m.analisar.mockResolvedValue({ ...ANALISE, anomalia: { anomalo: false, score: 0.15, alerta: false, fora_da_faixa: [] } })
  renderApp(<Atendimento />)
  await u.click(screen.getByRole('button', { name: 'Analisar' }))
  await screen.findByText('Alto risco', { selector: 'p' })
  expect(screen.queryByText('Sinais vitais fora do padrão dos dados de treino')).not.toBeInTheDocument()
})

test('botão de gravar só aparece com transcrição configurada', async () => {
  renderApp(<Atendimento />)
  await waitFor(() => expect(m.saude).toHaveBeenCalled())
  expect(screen.queryByRole('button', { name: /Gravar relato/ })).not.toBeInTheDocument()
})

test('texto transcrito entra no relato', async () => {
  const u = userEvent.setup()
  m.saude.mockResolvedValue({ status: 'ok', llm_backend: 'mock', trechos_indice: 10, transcricao: true })
  m.transcrever.mockResolvedValue({ texto: 'Ele me empurrou.' })
  renderApp(<Atendimento />)
  await u.type(screen.getByLabelText('Relato da paciente'), 'Começo.')
  await u.click(await screen.findByRole('button', { name: /Gravar relato/ }))
  await u.click(await screen.findByRole('button', { name: /Parar/ }))
  await waitFor(() => expect(screen.getByLabelText('Relato da paciente')).toHaveValue('Começo. Ele me empurrou.'))
  expect(m.transcrever).toHaveBeenCalledTimes(1)
})

test('erro de transcrição não apaga o relato', async () => {
  const u = userEvent.setup()
  m.saude.mockResolvedValue({ status: 'ok', llm_backend: 'mock', trechos_indice: 10, transcricao: true })
  m.transcrever.mockRejectedValue(new ApiError(422, ['Não entendi o áudio. Fale mais perto do microfone e tente de novo.']))
  renderApp(<Atendimento />)
  await u.type(screen.getByLabelText('Relato da paciente'), 'Começo.')
  await u.click(await screen.findByRole('button', { name: /Gravar relato/ }))
  await u.click(await screen.findByRole('button', { name: /Parar/ }))
  expect(await screen.findByText(/Não entendi o áudio/)).toBeInTheDocument()
  expect(screen.getByLabelText('Relato da paciente')).toHaveValue('Começo.')
})

describe('gravador', () => {
  const comTranscricao = () =>
    m.saude.mockResolvedValue({ status: 'ok', llm_backend: 'mock', trechos_indice: 10, transcricao: true })
  const pendente = () => {
    let resolver!: (c: unknown) => void
    const p = new Promise((ok) => { resolver = ok })
    return { p, resolver }
  }

  test('duplo clique enquanto o navegador pede o microfone abre uma gravação só', async () => {
    const { gravarAudio } = await import('../audio/gravador')
    const g = vi.mocked(gravarAudio)
    const d = pendente()
    g.mockReturnValueOnce(d.p as never)
    comTranscricao()
    const u = userEvent.setup()
    renderApp(<Atendimento />)
    const botao = await screen.findByRole('button', { name: /Gravar relato/ })
    await u.click(botao)
    await u.click(botao).catch(() => {})
    expect(g).toHaveBeenCalledTimes(1)
    expect(g).toHaveBeenCalledWith(55, expect.any(Function))
  })

  test('sair da tela antes da permissão libera o microfone e não envia nada', async () => {
    const { gravarAudio } = await import('../audio/gravador')
    const g = vi.mocked(gravarAudio)
    const d = pendente()
    g.mockReturnValueOnce(d.p as never)
    comTranscricao()
    const u = userEvent.setup()
    const tela = renderApp(<Atendimento />)
    await u.click(await screen.findByRole('button', { name: /Gravar relato/ }))
    tela.unmount()
    const cancelar = vi.fn()
    d.resolver({ parar: vi.fn(async () => new Blob(['x'])), cancelar })
    await waitFor(() => expect(cancelar).toHaveBeenCalled())
    expect(m.transcrever).not.toHaveBeenCalled()
  })
})
