# 03 — O modelo de ML em produção

> Objetivo: entender como um notebook vira um arquivo `.joblib` que a aplicação carrega, e o que acontece em cada previsão.

## Do dado ao artefato

```mermaid
flowchart LR
  CSV[data/raw/maternal_health_risk.csv<br/>1014 linhas] --> L[load_dataset<br/>tira duplicatas e FC inválida]
  L --> D[451 linhas]
  D --> T[train_and_select<br/>CV 5 dobras, 3 modelos]
  T --> J[models/risk_model.joblib]
  T --> M[models/metadata.json]
```

- **Limpeza** (`ml/data.py`): o dataset UCI tem **562 linhas duplicadas** (55%). Treinar com elas inflaria as métricas, porque a mesma gestante cairia em treino e teste. Sobram 452 únicas; uma com frequência cardíaca 7 bpm é descartada.
- **Seleção** (`ml/train.py:56`): Regressão Logística, Random Forest e XGBoost, todos com **peso por classe** (alto risco é minoria). O critério é o **recall de alto risco** na validação cruzada, com o F1 macro como desempate.

| Modelo | Recall alto (CV) | F1 macro (CV) |
|---|---|---|
| Regressão Logística | 0,65 | 0,54 |
| **Random Forest** ✔ | **0,76** | **0,61** |
| XGBoost | 0,72 | 0,61 |

- **Artefato:** `save_artifact` (`train.py:80`) grava o *pipeline* inteiro (pré-processamento + modelo) com joblib. O `metadata.json` guarda nome do modelo, data, contagens e métricas. A aplicação lê os dois e a tela Bastidores mostra o metadata.

## Uma previsão

`RiskPredictor.predict` ([`ml/predictor.py:91`](../../guardia/ml/predictor.py)):

1. `Vitals` valida as faixas (`predictor.py:28`) e **converte °C → °F**, porque o dataset está em Fahrenheit.
2. `predict_proba` dá as 3 probabilidades.
3. **Regra do limiar:** se P(alto) ≥ limiar → alto risco; senão, a maior entre baixo e médio.
4. **SHAP** (`predictor.py:106`) calcula quanto cada sinal vital empurrou para a classe escolhida.

## Fora do padrão dos dados de treino

Depois da previsão, o nó `checar_anomalia` ([`ml/anomaly.py`](../../guardia/ml/anomaly.py)) responde outra pergunta: **"o modelo já viu um caso assim?"**

- **Faixa do treino.** Para cada sinal vital, compara com o mínimo e o máximo do dataset. O próprio limite conta como visto.
- **Isolation Forest.** Faz cortes aleatórios nos dados. Um caso comum precisa de muitos cortes para ficar sozinho; um caso raro fica isolado em poucos. O `score` (`decision_function`) é negativo quando o caso é atípico.
- **Por que os dois?** O Isolation Forest **não extrapola**: os cortes só acontecem dentro da faixa vista, então PA 240 cai no mesmo "galho" que PA 160. A checagem de faixa cobre esse ponto cego.
- O artefato `models/anomaly.joblib` é gerado pelo `scripts/train.py`. Sem ele, a análise segue sem o sinal, e o trace diz "modelo de anomalia não treinado".

## Tarefas do Arthur

1. **Retreine.** Rode `.venv/bin/python scripts/train.py`.
   **Esperado:** imprime `Linhas: 1014 brutas → 452 únicas → 451 válidas`, a tabela de CV acima, `Escolhido: RandomForest`, `Teste — recall alto risco: 0.870` e `Anomalia: 2.0% do treino marcado`. O `trained_at` do `models/metadata.json` muda.
2. **Teste a validação.** Na tela Atendimento, digite PA diastólica 150 e sistólica 120.
   **Esperado:** erro em português, "pa_diastolica deve ser menor que pa_sistolica", e o modelo **não** roda.
3. **Leia o SHAP do caso de alto risco.** Rode `examples/caso_alto_risco.json` e olhe o nó `explicar` no trace.
   **Esperado:** PA sistólica (~+0,27) e glicemia (~+0,18) são os fatores que mais pesam, coerente com o manual de gestação de alto risco.
4. **Provoque o aviso de fora do padrão.** Analise PA 240/150, FC 190 e os outros valores padrão.
   **Esperado:** o alerta amarelo "Sinais vitais fora do padrão dos dados de treino" lista PA sistólica, PA diastólica e frequência cardíaca, com a faixa do treino. No trace, o nó `checar_anomalia` mostra `combinação atípica (score -0.0xx)`.
5. **Veja o ponto cego do Isolation Forest.** Rode no terminal:
   ```bash
   .venv/bin/python -c "from guardia.ml.anomaly import AnomalyDetector as A; from guardia.ml.predictor import Vitals as V; d=A.load('models/anomaly.joblib'); print(d.avaliar(V(idade=25,pa_sistolica=110,pa_diastolica=70,glicemia_mmol=4.8,temperatura_c=36.8,freq_cardiaca=80)))"
   ```
   **Esperado:** `anomalo=False` (o Isolation Forest não marca), mas `fora_da_faixa` traz a glicemia 4,8, abaixo do mínimo 6,0 do treino.
