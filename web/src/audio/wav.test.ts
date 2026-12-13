import { codificarWav } from './wav'

test('codifica PCM 16 bits mono com cabeçalho WAV', async () => {
  const blob = codificarWav(new Float32Array([0, 1, -1]), 16000)
  expect(blob.type).toBe('audio/wav')
  expect(blob.size).toBe(44 + 6)
  const v = new DataView(await blob.arrayBuffer())
  const txt = (o: number) => String.fromCharCode(...[0, 1, 2, 3].map((i) => v.getUint8(o + i)))
  expect(txt(0)).toBe('RIFF')
  expect(txt(8)).toBe('WAVE')
  expect(v.getUint16(22, true)).toBe(1) // canais
  expect(v.getUint32(24, true)).toBe(16000) // taxa
  expect(v.getUint16(34, true)).toBe(16) // bits
  expect(v.getUint32(40, true)).toBe(6) // bytes de dados
  expect([v.getInt16(44, true), v.getInt16(46, true), v.getInt16(48, true)]).toEqual([0, 32767, -32768])
})

test('limita amostras fora de [-1, 1]', async () => {
  const v = new DataView(await codificarWav(new Float32Array([2, -3]), 16000).arrayBuffer())
  expect([v.getInt16(44, true), v.getInt16(46, true)]).toEqual([32767, -32768])
})
