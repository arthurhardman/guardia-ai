/** Codifica amostras mono em WAV PCM 16 bits little-endian — o formato que o Azure Speech aceita. */
export function codificarWav(amostras: Float32Array, taxa: number): Blob {
  const dados = amostras.length * 2
  const buf = new ArrayBuffer(44 + dados)
  const v = new DataView(buf)
  const txt = (o: number, s: string) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)))
  txt(0, 'RIFF'); v.setUint32(4, 36 + dados, true); txt(8, 'WAVE')
  txt(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true) // PCM
  v.setUint16(22, 1, true) // mono
  v.setUint32(24, taxa, true); v.setUint32(28, taxa * 2, true) // byte rate
  v.setUint16(32, 2, true); v.setUint16(34, 16, true) // block align, bits
  txt(36, 'data'); v.setUint32(40, dados, true)
  amostras.forEach((s, i) => {
    const x = Math.max(-1, Math.min(1, s))
    v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true)
  })
  return new Blob([buf], { type: 'audio/wav' })
}
