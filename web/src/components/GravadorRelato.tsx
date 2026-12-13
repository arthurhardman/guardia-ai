import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import { gravarAudio, type GravacaoControle } from '../audio/gravador'
import { Alerta, Button } from './ui'

const MAX = 60 // segundos: limite da REST de áudio curto do Azure Speech (plano F0)

/** Botão de ditar o relato. Só aparece se a API tiver o Azure Speech configurado. */
export function GravadorRelato({ onTexto }: { onTexto: (texto: string) => void }) {
  const saude = useQuery({ queryKey: ['saude'], queryFn: api.saude })
  const [estado, setEstado] = useState<'parado' | 'gravando' | 'transcrevendo'>('parado')
  const [resta, setResta] = useState(MAX)
  const [erro, setErro] = useState<string | null>(null)
  const ctrl = useRef<GravacaoControle | null>(null)

  useEffect(() => () => ctrl.current?.cancelar(), [])
  useEffect(() => {
    if (estado !== 'gravando') return
    const t = setInterval(() => setResta((s) => Math.max(0, s - 1)), 1000)
    return () => clearInterval(t)
  }, [estado])

  if (!saude.data?.transcricao) return null

  const parar = async () => {
    const c = ctrl.current
    if (!c) return
    ctrl.current = null
    setEstado('transcrevendo')
    try {
      const { texto } = await api.transcrever(await c.parar())
      if (texto) onTexto(texto)
    } catch (e) {
      setErro(e instanceof ApiError ? e.mensagens.join(' ') : 'Não foi possível transcrever o áudio.')
    } finally {
      setEstado('parado')
    }
  }

  const gravar = async () => {
    setErro(null)
    setResta(MAX)
    try {
      ctrl.current = await gravarAudio(MAX, () => void parar())
      setEstado('gravando')
    } catch {
      setErro('Sem acesso ao microfone. Permita o uso do microfone no navegador.')
    }
  }

  return (
    <div className="mt-2 space-y-2">
      {estado === 'parado' && <Button variante="secundaria" onClick={gravar}>🎤 Gravar relato</Button>}
      {estado === 'gravando' && <Button variante="secundaria" onClick={parar}>⏹ Parar ({resta}s)</Button>}
      {estado === 'transcrevendo' && <span className="text-xs text-slate-500">Transcrevendo…</span>}
      {erro && <Alerta tom="alerta" titulo="Não foi possível transcrever">{erro}</Alerta>}
      <p className="text-xs text-slate-500">Até {MAX} s. O áudio vai ao Azure Speech para virar texto e não é guardado.</p>
    </div>
  )
}
