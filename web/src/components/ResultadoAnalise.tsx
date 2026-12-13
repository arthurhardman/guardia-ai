import Markdown from 'react-markdown'
import { CLASSE_PT, type AnaliseOut, type Classe, type IndicadorFonar } from '../api/types'
import { ShapChart } from './ShapChart'
import { Alerta, Badge, Card, CardTitle, cx } from './ui'

const num = (n: number) => n.toLocaleString('pt-BR', { maximumFractionDigits: 1 })

const COR: Record<Classe, string> = { 'low risk': 'bg-emerald-500', 'mid risk': 'bg-amber-500', 'high risk': 'bg-red-600' }

export function ResultadoAnalise({ a, catalogo }: { a: AnaliseOut; catalogo: IndicadorFonar[] }) {
  const p = a.predicao
  const def = (codigo: string) => catalogo.find((i) => i.codigo === codigo)
  return (
    <div className="space-y-4">
      {a.prioridade && (
        <Alerta tom="perigo" titulo="🚩 Prioridade sugerida">
          Alto risco materno e/ou indicador grave no relato. A decisão é da profissional.
        </Alerta>
      )}
      {a.erros.map((e) => <Alerta key={e} tom="alerta" titulo="Etapa com falha">{e}</Alerta>)}
      {a.anomalia?.alerta && (
        <Alerta tom="alerta" titulo="Sinais vitais fora do padrão dos dados de treino">
          <p>O modelo de risco nunca viu um caso assim. Confira a digitação e confie menos na previsão.</p>
          <ul className="mt-1 list-disc pl-5">
            {a.anomalia.fora_da_faixa.map((f) => (
              <li key={f.rotulo}>{`${f.rotulo}: ${num(f.valor)} ${f.unidade} (no treino: ${num(f.minimo)} a ${num(f.maximo)})`}</li>
            ))}
            {a.anomalia.anomalo && <li>combinação atípica entre os sinais vitais</li>}
          </ul>
        </Alerta>
      )}

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <CardTitle sub={`modelo ${p.model_name} · limiar de alto risco ${p.limiar_alto.toFixed(2)}`}>Risco materno</CardTitle>
          <p className="text-3xl font-bold text-slate-900">{CLASSE_PT[p.classe]}</p>
          <p className="mb-4 text-xs text-slate-500"><code>{p.classe}</code></p>
          <div className="space-y-2">
            {(Object.keys(CLASSE_PT) as Classe[]).map((c) => (
              <div key={c}>
                <div className="flex justify-between text-xs text-slate-600"><span>{CLASSE_PT[c]}</span><span>{Math.round(p.probabilidades[c] * 100)}%</span></div>
                <div className="h-2 rounded-full bg-slate-100">
                  <div className={cx('h-2 rounded-full', COR[c])} style={{ width: `${p.probabilidades[c] * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
        </Card>
        <Card className="lg:col-span-3">
          <CardTitle sub="Positivo empurrou para a classe sugerida; negativo puxou para longe.">Por que o modelo sugeriu isso (SHAP)</CardTitle>
          <ShapChart fatores={p.fatores} />
        </Card>
      </div>

      <Card>
        <CardTitle sub="Analisado pela IA a partir do relato anonimizado.">Relato</CardTitle>
        {!a.analise ? (
          <p className="text-sm text-slate-500">Sem relato informado ou análise indisponível.</p>
        ) : (
          <div className="space-y-3">
            <p className="text-sm"><span className="font-medium">Resumo:</span> {a.analise.resumo}</p>
            {!a.analise.informacao_suficiente && <Alerta tom="info">A IA considerou o relato vago demais para avaliar risco de violência.</Alerta>}
            {a.analise.indicadores.length === 0 && <p className="text-sm text-slate-500">Nenhum indicador de risco de violência encontrado.</p>}
            <ul className="space-y-2">
              {a.analise.indicadores.map((i) => {
                const d = def(i.codigo)
                return (
                  <li key={i.codigo} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      {d && <Badge tom={d.grave ? 'perigo' : 'alerta'}>{d.grave ? 'grave' : 'atenção'}</Badge>}
                      <code className="text-xs font-semibold">{i.codigo}</code>
                      <span className="text-sm text-slate-600">{d?.pergunta}</span>
                    </div>
                    <blockquote className="mt-2 border-l-4 border-marca-200 pl-3 text-sm italic text-slate-700">“{i.evidencia}”</blockquote>
                    <p className="mt-1 text-xs text-slate-500">confiança {i.confianca}</p>
                  </li>
                )
              })}
            </ul>
          </div>
        )}
      </Card>

      <Card>
        <CardTitle sub="Gerado pela IA com base no modelo, no relato e nos protocolos citados.">Parecer de apoio</CardTitle>
        <div className="prose-parecer text-sm"><Markdown>{a.parecer}</Markdown></div>
        <details className="mt-4 rounded-lg bg-slate-50 p-3 text-sm">
          <summary className="cursor-pointer font-medium">Fontes consultadas ({a.trechos.length})</summary>
          <ul className="mt-3 space-y-3">
            {a.trechos.map((t, k) => (
              <li key={k}>
                <p className="font-medium">{t.citacao} <span className="text-xs font-normal text-slate-500">· similaridade {t.score.toFixed(2)}</span></p>
                <p className="mt-1 whitespace-pre-line text-slate-600">{t.texto}</p>
              </li>
            ))}
          </ul>
        </details>
      </Card>
    </div>
  )
}
