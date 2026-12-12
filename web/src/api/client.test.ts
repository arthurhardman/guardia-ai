import { afterEach, vi } from 'vitest'
import { api, ApiError } from './client'

afterEach(() => vi.unstubAllGlobals())

test.each([502, 503, 504])('proxy %i (API fora do ar atrás do nginx/vite) vira erro de conexão', async (status) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>Bad Gateway</html>', { status })))
  const e = await api.saude().catch((x) => x)
  expect(e).toBeInstanceOf(ApiError)
  expect(e.status).toBe(0)
  expect(e.mensagens).toEqual(['Não foi possível falar com a API.'])
})

test('422 traz as mensagens da API', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: ['idade: inválida'] }), { status: 422 })))
  const e = await api.saude().catch((x) => x)
  expect(e.status).toBe(422)
  expect(e.mensagens).toEqual(['idade: inválida'])
})
