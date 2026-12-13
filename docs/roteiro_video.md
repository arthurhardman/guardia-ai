# Roteiro do vídeo: Guardiã AI (até 15 min)

**Antes de gravar**
- `docker compose up -d` (interface em http://localhost:8080) com `ANTHROPIC_API_KEY` no `.env` e `GUARDIA_LLM_BACKEND=claude`.
- Esvazie a auditoria de demonstração: `mv audit/audit.jsonl audit/antes-do-video.jsonl`.
- Deixe abertos: a interface, o README no GitHub, `notebooks/02_modelos.ipynb` e `docs/relatorio.pdf`.
- Rode uma análise antes, para o primeiro carregamento (modelo e embeddings) não aparecer no vídeo.

| Tempo | Bloco | O que mostrar | O que falar |
|---|---|---|---|
| 0:00–1:00 | **Problema** | slide ou README, seção "O problema" | No pré-natal, a mesma profissional precisa perceber risco clínico e risco de violência. Hoje são instrumentos separados. A Guardiã AI junta os dois num parecer de apoio, com fontes, e a decisão continua sendo dela. |
| 1:00–2:30 | **Arquitetura** | diagrama mermaid do README ou o grafo na tela Bastidores | Fluxo LangGraph de 9 nós: anonimizar, ML, checagem de fora do padrão, SHAP, LLM no relato, RAG, parecer, guardrail, auditoria. Mostrar a aresta tracejada: sem relato, a LLM não é chamada. |
| 2:30–4:30 | **Dados e ML** | notebook 02: tabela de CV, matriz de confusão, tabela de limiar | 1.014 linhas, mas 562 duplicadas: sem limpar, as métricas mentem. Três modelos, critério recall de alto risco. Random Forest. Limiar 0,35: recall 0,91; nenhum alto risco do teste virou "baixo". |
| 4:30–7:30 | **Demo: caso de alto risco** | Atendimento → exemplo `caso_alto_risco` → Analisar | Ler o relato (com o nome "Ricardo"). Mostrar: prioridade sugerida, alto risco com P=0,98, barras SHAP (PA sistólica e glicemia), indicadores FONAR com a frase literal como evidência, parecer com citações `[Manual…, p. N]` e `[FONAR…, p. N]`, e o aviso no fim. |
| 7:30–8:30 | **Decisão humana** | formulário de decisão → "ajustar", retirar um indicador, justificar → Registrar | A IA sugere, a profissional decide. A justificativa é obrigatória e o parecer da IA nunca é editado. |
| 8:30–9:30 | **Auditoria** | página Auditoria: tabela, taxa de correção, JSON do registro | Mostrar `relato_anon` com `[NOME]`: o nome real não aparece em lugar nenhum. A taxa de correção humana mede quanto a IA erra na prática. |
| 9:30–11:00 | **Bastidores** | página Bastidores: trace com ms, prompt do analisador, consulta ao RAG, configuração | Cada nó com seu tempo; a LLM é a parte lenta. Mostrar o prompt real e que a configuração aparece sem a chave. |
| 11:00–12:00 | **RAG** | Pergunte aos protocolos: "quando encaminhar gestante hipertensa ao alto risco?" e depois "ameaça de morte pelo companheiro" com filtro "seguranca" | Resposta com citação e trechos com similaridade. O filtro de contexto subiu o hit@1 de 0,80 para 0,87. |
| 12:00–13:00 | **Segurança** | caso sem relato, PA diastólica > sistólica (erro em português) e, opcional, `.env` sem chave → "LLM indisponível" | Sem diagnóstico, sem prescrição (guardrail). Entrada inválida é barrada. Com a LLM fora do ar, ML e protocolos seguem funcionando, com aviso. |
| 13:00–14:00 | **Avaliação e limitações** | relatório, seções 8 e 10 | Extração FONAR: Claude × linha de base, com recall dos graves. Limites: dataset pequeno e estrangeiro, relatos sintéticos, anonimização por regras. |
| 14:00–14:45 | **Fechamento** | `docker compose up` + README | Um comando sobe tudo; 77+ testes automatizados sem rede. Ferramenta de apoio, não de decisão. |

## Colinha de números

| Item | Valor |
|---|---|
| Dataset | 1.014 linhas → 452 únicas → **451 válidas** (562 duplicatas) |
| CV recall alto risco | LR 0,65 · **RF 0,76** · XGB 0,72 |
| Teste (classe de maior probabilidade) | recall alto 0,87 · F1 macro 0,62 |
| Teste com limiar 0,35 (aplicação) | **recall alto 0,91** · precisão 0,72 |
| Erros de alto risco no teste | 0 viraram "baixo"; 3 viraram "médio" |
| SHAP, alto risco | glicemia > PA sistólica > temperatura |
| RAG | 3 PDFs, 1.787 trechos · hit@1 0,87 · hit@5 1,00 (com filtro) |
| FONAR, baseline mock | F1 0,86 · recall graves 0,93 · Claude: F1 0,91 · recall graves 1,00 |
| Indicadores FONAR | 16, sendo 8 graves |
