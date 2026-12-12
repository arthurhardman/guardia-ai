export const AVISO = 'Análise de apoio gerada por IA. Não é diagnóstico nem decisão: a conduta é da profissional responsável.'

export function Aviso() {
  return (
    <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs text-amber-900">
      ⚠️ {AVISO}
    </div>
  )
}
