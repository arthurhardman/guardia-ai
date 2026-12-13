import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import { gravarAudio, type GravacaoControle } from '../audio/gravador'
import { Alerta, Button } from './ui'

// A REST de áudio curto do Azure Speech recusa áudio acima de 60 s; paramos em 55 s porque
// o início do MediaRecorder e o timer atrasam alguns décimos.
const MAX = 55

/** Botão de ditar o relato. Só aparece se a API tiver o Azure Speech configurado. */
export function GravadorRelato({ onTexto }: { onTexto: (texto: string) => void }) {
  const saude = useQuery({ queryKey: ['saude'], queryFn: api.saude })
  const [estado, setEstado] = useState<'parado' | 'iniciando' | 'gravando' | 'transcrevendo'>('parado')
  const [resta, setResta] = useState(MAX)
  const [erro, setErro] = useState<string | null>(null)
  const ctrl = useRef<GravacaoControle | null>(null)
  const iniciando = useRef(false) // trava síncrona: o estado só muda depois do próximo render
  const montado = useRef(true)

  useEffect(() => {
    montado.current = true
    return () => {
      montado.current = false
      ctrl.current?.cancelar()
      ctrl.current = null
    }
  }, [])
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
    if (iniciando.current || ctrl.current) return // duplo clique durante o pedido de permissão
    iniciando.current = true
    setErro(null)
    setResta(MAX)
    setEstado('iniciando')
    try {
      const c = await gravarAudio(MAX, () => void parar())
      if (!montado.current) {
        c.cancelar() // saiu da tela enquanto o navegador pedia o microfone: libera e não envia nada
        return
      }
      ctrl.current = c
      setEstado('gravando')
    } catch {
      if (montado.current) {
        setErro('Sem acesso ao microfone. Permita o uso do microfone no navegador.')
        setEstado('parado')
      }
    } finally {
      iniciando.current = false
    }
  }

  return (
    <div className="mt-2 space-y-2">
      {(estado === 'parado' || estado === 'iniciando') && (
        <Button variante="secundaria" onClick={gravar} disabled={estado === 'iniciando'}>🎤 Gravar relato</Button>
      )}
      {estado === 'gravando' && <Button variante="secundaria" onClick={parar}>⏹ Parar ({resta}s)</Button>}
      {estado === 'transcrevendo' && <span className="text-xs text-slate-500">Transcrevendo…</span>}
      {erro && <Alerta tom="alerta" titulo="Não foi possível transcrever">{erro}</Alerta>}
      <p className="text-xs text-slate-500">Até {MAX} s. O áudio vai ao Azure Speech para virar texto e não é guardado.</p>
    </div>
  )
}
