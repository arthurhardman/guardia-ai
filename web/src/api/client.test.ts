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

test('POST JSON manda application/json; áudio manda audio/wav e o Blob cru', async () => {
  const f = vi.fn().mockImplementation(async () => new Response(JSON.stringify({ texto: 'oi' }), { status: 200 }))
  vi.stubGlobal('fetch', f)
  await api.perguntar('quando encaminhar?', 'todos')
  expect(f.mock.calls[0][1].headers).toEqual({ 'Content-Type': 'application/json' })
  const wav = new Blob(['x'], { type: 'audio/wav' })
  await api.transcrever(wav)
  expect(f.mock.calls[1][0]).toBe('/api/transcricoes')
  expect(f.mock.calls[1][1].headers).toEqual({ 'Content-Type': 'audio/wav' })
  expect(f.mock.calls[1][1].body).toBe(wav)
})
