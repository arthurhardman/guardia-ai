import { Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Fator } from '../api/types'

/** Barras divergentes: positivo empurrou para a classe sugerida, negativo puxou para longe. */
export function ShapChart({ fatores }: { fatores: Fator[] }) {
  // O modelo trabalha em °F (unidade do dataset); a tela de entrada usa °C.
  const unidade = (f: Fator) => (f.feature === 'BodyTemp' ? ' °F' : '')
  const dados = fatores.map((f) => ({ nome: `${f.rotulo} = ${Number(f.valor.toFixed(1))}${unidade(f)}`, valor: Number(f.contribuicao.toFixed(3)) }))
  return (
    <div className="h-56 w-full" aria-label="Contribuição de cada sinal vital (SHAP)">
      <ResponsiveContainer>
        <BarChart data={dados} layout="vertical" margin={{ left: 8, right: 16 }}>
          <XAxis type="number" tick={{ fontSize: 11 }} />
          <YAxis type="category" dataKey="nome" width={150} tick={{ fontSize: 11 }} />
          <Tooltip formatter={(v) => [String(v), 'contribuição']} />
          <ReferenceLine x={0} stroke="#94a3b8" />
          <Bar dataKey="valor" radius={4}>
            {dados.map((d) => <Cell key={d.nome} fill={d.valor >= 0 ? '#a63d62' : '#64748b'} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
