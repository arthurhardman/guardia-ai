import { screen } from '@testing-library/react'
import { vi } from 'vitest'
import { Rotas } from '../App'
import { renderApp } from '../test/render'

vi.mock('../api/client', () => ({
  api: { saude: vi.fn().mockResolvedValue({ status: 'ok', llm_backend: 'mock', trechos_indice: 1787 }) },
  ApiError: class extends Error {},
}))

test('layout shows navigation, disclaimer and API status', async () => {
  renderApp(<Rotas />)
  const nav = screen.getAllByRole('navigation', { name: 'Navegação principal' })[0]
  for (const r of ['Atendimento', 'Pergunte aos protocolos', 'Auditoria', 'Bastidores']) {
    expect(nav).toHaveTextContent(r)
  }
  expect(screen.getByText(/Não é diagnóstico/)).toBeInTheDocument()
  expect(await screen.findByText(/API ok · LLM mock · 1787 trechos/)).toBeInTheDocument()
})
