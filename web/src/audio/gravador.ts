// Só roda no navegador (microfone + Web Audio); por isso não tem teste unitário — o teste
// da tela Atendimento troca este módulo por um falso.
import { codificarWav } from './wav'

export const TAXA = 16000

export interface GravacaoControle {
  /** Para a gravação e devolve o WAV 16 kHz mono. */
  parar: () => Promise<Blob>
  /** Descarta a gravação e libera o microfone. */
  cancelar: () => void
}

/** Começa a gravar do microfone. Para sozinha em `maxSegundos` (chama `aoEsgotar`). */
export async function gravarAudio(maxSegundos: number, aoEsgotar?: () => void): Promise<GravacaoControle> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const rec = new MediaRecorder(stream)
  const pedacos: Blob[] = []
  rec.ondataavailable = (e) => e.data.size && pedacos.push(e.data)
  const fim = new Promise<void>((ok) => { rec.onstop = () => ok() })
  const liberar = () => stream.getTracks().forEach((t) => t.stop())
  rec.start()
  const timer = setTimeout(() => aoEsgotar?.(), maxSegundos * 1000)

  return {
    async parar() {
      clearTimeout(timer)
      if (rec.state !== 'inactive') rec.stop()
      await fim
      liberar()
      const original = await new Blob(pedacos, { type: rec.mimeType }).arrayBuffer()
      const ctx = new AudioContext()
      const audio = await ctx.decodeAudioData(original)
      await ctx.close()
      // Reamostra para 16 kHz mono (o Azure Speech REST espera esse formato).
      const off = new OfflineAudioContext(1, Math.ceil(audio.duration * TAXA), TAXA)
      const fonte = off.createBufferSource()
      fonte.buffer = audio
      fonte.connect(off.destination)
      fonte.start()
      const mono = await off.startRendering()
      return codificarWav(mono.getChannelData(0), TAXA)
    },
    cancelar() {
      clearTimeout(timer)
      if (rec.state !== 'inactive') rec.stop()
      liberar()
    },
  }
}
