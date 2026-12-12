import { useEffect, useId, useState } from 'react'

/** Desenha um diagrama mermaid. A biblioteca é carregada sob demanda (empacotada, sem CDN). */
export function Mermaid({ codigo }: { codigo: string }) {
  const id = useId().replace(/:/g, '')
  const [svg, setSvg] = useState('')
  const [erro, setErro] = useState(false)
  useEffect(() => {
    let vivo = true
    import('mermaid').then(async ({ default: mermaid }) => {
      mermaid.initialize({ startOnLoad: false, theme: 'neutral', securityLevel: 'strict' })
      try {
        const r = await mermaid.render(`m${id}`, codigo)
        if (vivo) setSvg(r.svg)
      } catch { if (vivo) setErro(true) }
    }).catch(() => { if (vivo) setErro(true) })
    return () => { vivo = false }
  }, [codigo, id])
  if (erro) return <pre className="overflow-x-auto text-xs">{codigo}</pre>
  return <div className="flex justify-center overflow-x-auto [&_svg]:max-w-full" dangerouslySetInnerHTML={{ __html: svg }} />
}
