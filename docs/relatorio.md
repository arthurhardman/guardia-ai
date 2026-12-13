# Guardiã AI — Relatório técnico

**Hackathon Fase 5 — IA para Devs (FIAP POSTECH)** · Cenário: triagem de gestantes no pré-natal

**Autoria:** _[preencher: nomes e RMs do grupo]_ · **Repositório:** _[preencher link]_ · **Vídeo:** _[preencher link]_

> **Aviso de uso.** A Guardiã AI é uma ferramenta de **apoio**. Não faz diagnóstico, não prescreve e não toma decisões automáticas de segurança. Todos os dados usados são públicos ou sintéticos.

## 1. Problema

Na consulta de pré-natal, a mesma profissional de saúde precisa perceber dois riscos:

- o **risco materno-clínico**, como hipertensão e glicemia alterada, que levam à gestação de alto risco;
- o **risco de violência doméstica**, que costuma se intensificar na gestação e aparece no relato da paciente.

Esses sinais normalmente são avaliados em momentos e instrumentos diferentes. O objetivo da Guardiã AI é reunir os dois num **parecer de apoio único, explicável e com fontes citadas**, deixando a decisão sempre com a profissional e registrando essa decisão para auditoria.

## 2. Solução e arquitetura

A aplicação é um fluxo **LangGraph** de 9 nós. Cada nó registra um *trace* com entrada, saída e tempo:

1. **anonimizar.** Remove nome, CPF, telefone, e-mail, CEP, data e endereço do relato, para atender a LGPD. Usa regras locais e, opcionalmente, o Azure Language antes delas. Daqui em diante só circula o texto anonimizado.
2. **prever_risco.** Um modelo de ML classifica o risco materno (baixo, médio ou alto) a partir de 6 sinais vitais.
3. **checar_anomalia.** Avisa quando os sinais vitais estão fora do padrão dos dados de treino (Isolation Forest + faixas; seção 5).
4. **explicar.** O SHAP mostra quais sinais vitais mais pesaram na classe sugerida.
5. **analisar_relato.** O Claude identifica **indicadores de risco do FONAR** (Formulário Nacional de Avaliação de Risco, Res. Conjunta CNJ/CNMP 5/2020). Cada indicador vem com a **frase literal** do relato como evidência. Este nó é pulado quando não há relato.
6. **buscar_protocolos.** RAG sobre documentos oficiais, com filtro por contexto: saúde e segurança.
7. **gerar_parecer.** O Claude redige o parecer em 5 seções, citando `[documento, p. N]`.
8. **guardrail_saida.** Remove frases com dose, prescrição ou afirmação diagnóstica e anexa o aviso fixo.
9. **registrar.** Grava a análise completa em JSONL, num registro em que só se acrescenta e nada se edita.

Em seguida a profissional **aceita, ajusta ou descarta** a sugestão, com justificativa obrigatória. A decisão é gravada ligada à análise. O parecer da IA nunca é editado.

| Camada | Tecnologia |
|---|---|
| Orquestração | LangGraph (`StateGraph`, aresta condicional, trace por nó) |
| ML | scikit-learn, XGBoost, SHAP |
| LLM | Claude `claude-haiku-5-5` via LangChain, com saída estruturada (Pydantic). Alternativas: Ollama, ou `mock` para testes |
| RAG | ChromaDB + `paraphrase-multilingual-MiniLM-L12-v2` (local) |
| API | FastAPI: análise, decisão, perguntas aos protocolos, auditoria e bastidores; erros de validação em português |
| Interface | React + TypeScript (Vite, Tailwind, TanStack Query, Recharts): Atendimento, Pergunte aos protocolos, Auditoria, Bastidores |
| Empacotamento | Docker + docker-compose: `api` (healthcheck, ingestão automática) e `web` (nginx) |

## 3. Dados e preparação

**Risco materno.** Dataset UCI 863, *Maternal Health Risk*, com dados de hospitais da zona rural de Bangladesh. São 6 variáveis: idade, PA sistólica, PA diastólica, glicemia, temperatura e frequência cardíaca. O alvo tem 3 classes.

| Etapa | Linhas |
|---|---|
| Bruto | 1.014 |
| Sem duplicatas exatas | 452 (**562 duplicatas, 55%**) |
| Sem valor fisiologicamente impossível (FC = 7 bpm) | **451** |

Remover as duplicatas foi a decisão mais importante da preparação. Com elas, cópias da mesma gestante caem no treino e no teste ao mesmo tempo, e as métricas ficam artificialmente altas. A divisão treino/teste é estratificada (80/20, semente 42). A temperatura do dataset está em °F: a interface recebe °C e converte.

**Relatos.** Criamos 30 relatos **sintéticos** rotulados com os indicadores esperados: 10 sem violência, 10 ambíguos e 10 graves. Nenhum relato real foi usado.

**Base de conhecimento.** Três documentos públicos, que somam 1.787 trechos:
- Manual de Gestação de Alto Risco (MS, 2022), contexto saúde;
- Resolução Conjunta CNJ/CNMP 5/2020 (FONAR), contexto segurança;
- Norma Técnica de Atenção Humanizada às Pessoas em Situação de Violência Sexual, contexto segurança.

## 4. Modelos e métricas

Comparamos três modelos com **validação cruzada estratificada de 5 dobras** no conjunto de treino. Todos usam peso por classe, porque alto risco é a classe minoritária.

| Modelo | Recall alto risco | F1 macro | Acurácia |
|---|---|---|---|
| Regressão Logística | 0,65 | 0,54 | 0,58 |
| **Random Forest** | **0,76** | **0,61** | **0,65** |
| XGBoost | 0,72 | 0,61 | 0,63 |

**Por que não acurácia.** O erro mais grave é dizer "baixo risco" para uma gestante de alto risco: ela pode deixar de ser encaminhada ao pré-natal de alto risco. Por isso a **métrica principal é o recall da classe alto risco**, com F1 macro como desempate, para não sacrificar as outras classes.

No conjunto de **teste** (91 casos), com a regra padrão (classe de maior probabilidade), o Random Forest atingiu **recall de alto risco 0,87**, precisão de alto risco 0,74 e F1 macro 0,62. A matriz abaixo usa essa regra.

![Matriz de confusão](figuras/confusao.png)

**Impacto dos erros.** Dos 23 casos de alto risco do teste, **nenhum foi classificado como baixo risco**. Os 3 erros foram para risco médio. A maior confusão está entre baixo e médio: 11 casos médios foram previstos como baixos. É um erro de custo menor, porque a gestante continua em acompanhamento de rotina, mas ainda assim é uma limitação.

**Limiar (a regra usada na aplicação).** A aplicação não usa a classe de maior probabilidade: ela sugere alto risco sempre que P(alto) ≥ **0,35**; abaixo disso, a maior probabilidade entre baixo e médio. No teste, essa regra dá **recall de alto risco 0,91** com precisão 0,72. Com o limiar em 0,5, ficaria em 0,74. O custo são alguns alarmes a mais, que a profissional pode descartar. O limiar é configurável (`GUARDIA_HIGH_RISK_THRESHOLD`).

![Recall e precisão por limiar](figuras/limiar.png)

## 5. Interpretabilidade

Usamos **SHAP** (`TreeExplainer`). Para a classe alto risco, os fatores que mais pesam em média são glicemia e pressão arterial. Isso bate com os critérios do Manual de Gestação de Alto Risco: diabetes e síndromes hipertensivas.

![Importância SHAP — alto risco](figuras/shap_alto.png)

A cada análise, a interface mostra os 6 fatores do caso com o sinal da contribuição. O parecer cita esses fatores, e a profissional pode conferir se o modelo "olhou" para o que faz sentido clinicamente.

### Quando o modelo está fora do que conhece

O classificador sempre responde, mesmo para um caso que nunca viu. Por isso a aplicação avisa quando os sinais vitais estão **fora do padrão dos dados de treino**, com dois sinais complementares:

- **Valor fora da faixa do treino.** O dataset tem faixas estreitas: PA diastólica de 49 a 100 mmHg, frequência cardíaca de 60 a 90 bpm, glicemia de 6,0 a 19,0 mmol/L e temperatura de 36,7 a 39,4 °C.
- **Combinação atípica**, detectada por um **Isolation Forest** (aprendizado não supervisionado; 300 árvores; `contamination` 0,02, o que marca 2% do treino).

Na calibração vimos por que um só sinal não basta. O Isolation Forest só faz cortes dentro da faixa vista no treino. Por isso PA 240/150 com FC 190 recebeu quase o mesmo score (−0,011) que o caso de alto risco de exemplo (−0,007). Uma glicemia normal de 4,8 mmol/L, abaixo de tudo o que o modelo viu, nem chegou a ser marcada.

O aviso não muda a classe nem a prioridade e não é alerta clínico. Ele diz à profissional que confira a digitação e confie menos na previsão. O próprio exemplo de alto risco dispara o aviso, porque PA diastólica 104 e FC 92 estão acima do máximo do treino. O exemplo de baixo risco também dispara, porque 36,6 °C está abaixo da menor temperatura do dataset: o dataset não tem temperaturas normais baixas.

## 6. LLM

O Claude é usado em duas etapas, ambas com **temperatura baixa (0,2)** e **saída estruturada** (Pydantic):

- **Análise do relato.** O prompt inclui o catálogo de 16 indicadores do FONAR, 8 deles marcados como graves (ameaça com arma, ameaça de morte, estrangulamento, violência sexual, descumprimento de medida protetiva, escalada, acesso a arma e violência na gestação). A resposta passa por uma **validação no código**: são descartados os códigos fora do catálogo e as evidências que não são trechos literais do relato. Isso reduz alucinação.
- **Parecer.** Seções fixas: Síntese, Fatores do modelo, Pontos de atenção no relato, O que dizem os protocolos e Lacunas de informação. Toda afirmação sobre protocolo deve citar `[documento, p. N]`. Quando a informação não está nos trechos, o modelo deve escrever "Informação insuficiente nos protocolos consultados."

**Prioridade sugerida.** A interface destaca a análise quando há alto risco materno **ou** algum indicador grave. É um sinal de atenção, não uma decisão.

## 7. RAG

Os PDFs são lidos página por página. Cada trecho (1.000 caracteres, 150 de sobreposição) guarda documento, página e contexto. Na análise o grafo faz **duas buscas**: saúde (sempre) e segurança (quando a LLM encontrou indicador). Sem o filtro, o Manual de Gestação, que é muito maior, dominava também as perguntas sobre violência.

| Avaliação: 15 perguntas, documento esperado entre os k primeiros | hit@1 | hit@3 | hit@5 |
|---|---|---|---|
| Sem filtro de contexto | 0,80 | 0,93 | 0,93 |
| **Com filtro de contexto** | **0,87** | 0,93 | **1,00** |

## 8. Avaliação da extração de indicadores

Comparamos os indicadores extraídos com os rótulos dos 30 relatos sintéticos. Medimos precisão, recall e F1 (micro), e à parte o **recall dos indicadores graves**, pelo mesmo raciocínio do ML: deixar passar uma ameaça de morte é o erro mais caro.

| Extrator | Precisão | Recall | F1 | Recall graves | Alarmes em relatos sem violência |
|---|---|---|---|---|---|
| Linha de base por palavras-chave (`mock`) | 0,84 | 0,87 | 0,86 | 0,93 | 2 de 10 |
| Claude `claude-haiku-5-5` | 0,84 | **1,00** | **0,91** | **1,00** | 1 de 10 |

Os erros da linha de base mostram por que usar uma LLM. "Gravidez" disparou o indicador de violência na gestação em relatos sem violência, porque a regra não entende contexto. "Ele me bate" não foi reconhecido, por falta do verbo na lista. As métricas do `mock` são **otimistas**: as palavras-chave e os relatos foram escritos pela mesma equipe.

O Claude encontrou todos os indicadores esperados, inclusive todos os graves (recall 1,00), em 36,6 s para os 30 relatos. A precisão ficou igual à da linha de base, mas por outro motivo: o Claude erra por excesso, não por falta. Ele marcou indicadores a mais em 5 relatos, e `AMEACA` foi o mais frequente (3 vezes). Um exemplo é "bebe muito e fica gritando comigo", que recebeu `AMEACA`. O único alarme num relato rotulado sem violência é discutível: o relato descreve gritos, xingamentos e humilhação na frente dos vizinhos. Para triagem, errar por excesso é o lado certo, porque a profissional confirma ou descarta cada indicador na decisão. Resultado completo em `results/eval_fonar_claude.json`. Com a anonimização pelo Azure Language antes das regras locais, o resultado foi idêntico caso a caso (39,8 s): mascarar nomes com o Azure não tirou do LLM nenhuma pista de violência (`results/eval_fonar_claude_azure_pii.json`).

## 9. Segurança, ética e LGPD

- **Minimização de dados.** O relato é anonimizado **antes** de chegar à LLM e à auditoria. Um teste automatizado confere que CPF, telefone, e-mail e nome não aparecem no prompt nem no arquivo de auditoria.
- **Sem decisão automática.** A IA sugere. A profissional aceita, ajusta ou descarta, com justificativa, e a **taxa de correção humana** é acompanhada.
- **Guardrail de saída.** Remove doses, prescrições e afirmações diagnósticas e garante o aviso fixo ao final de todo parecer.
- **Rastreabilidade.** Cada análise grava hash da entrada, versão do modelo, probabilidades, indicadores, trechos citados, consulta ao RAG, trace com tempos e configuração (sem segredos).
- **Falha segura.** Sem chave de API ou com a LLM fora do ar, a aplicação continua com ML, SHAP e protocolos e informa claramente "LLM indisponível". Ela nunca troca de modelo sem avisar.
- **Validação de entrada.** Sinais vitais fora da faixa fisiológica são recusados com mensagem em português, antes de o modelo rodar.
- **Anonimização com Azure Language (opcional).** Com `GUARDIA_PII_BACKEND=azure`, o serviço de PII do Azure detecta nomes, telefones, e-mails, endereços, CPF e IP, e depois as regras locais rodam por cima. Assim nada do que as regras já mascaravam escapa. Datas ficam de fora de propósito: "ontem" e "semana passada" importam para a análise.
  - **A troca de privacidade.** Com essa opção, o relato **bruto** sai da máquina e vai ao recurso do Azure no Brasil Sul. É um serviço de processamento, não de armazenamento, mas a escolha deve ser feita em conjunto com o controlador dos dados.
  - **Se o Azure falhar** (timeout, chave inválida ou cota gratuita esgotada), a aplicação usa só as regras e registra o motivo. O relato bruto nunca segue para a LLM.
- **Relato por áudio (opcional).** A profissional pode ditar o relato por até 55 s (o Azure aceita até 60 s no plano gratuito; a margem cobre o atraso do gravador). O navegador converte o áudio para WAV 16 kHz e a API o envia ao Azure Speech (Brasil Sul). O texto volta para o campo Relato, onde pode ser corrigido antes da análise, e daí segue o caminho normal: anonimização primeiro. **O áudio não é gravado** em disco nem na auditoria; um teste automatizado confere isso.

## 10. Limitações e próximos passos

- **Dados.** 451 casos de uma única região, sem idade gestacional, paridade ou exames. O modelo demonstra o fluxo e não tem validade clínica. O próximo passo seria usar dados brasileiros (SINASC/SIH) com aprovação ética.
- **Relatos sintéticos.** A avaliação precisa ser refeita com relatos reais anonimizados e com rotulagem por especialistas.
- **Anonimização por regras.** Pode deixar escapar nomes incomuns. O Azure Language reduz esse risco (seção 9), ao custo de enviar o relato bruto a um serviço externo.
- **Escopo do RAG.** São 3 documentos. Perguntas fora deles recebem "informação insuficiente".
- **Faixas estreitas do dataset.** Valores clinicamente normais, como temperatura de 36,5 °C, FC de 95 bpm ou glicemia de 4,8 mmol/L, ficam fora do que o modelo viu. A aplicação avisa (seção 5), mas o remédio é mais dado.

## 11. Como reproduzir

```
docker compose up -d --build        # interface em http://localhost:8080
python scripts/train.py             # treino e métricas do ML
python scripts/eval_rag.py          # avaliação do RAG
python scripts/eval_fonar.py        # avaliação dos indicadores (use GUARDIA_LLM_BACKEND)
python scripts/build_relatorio.py   # regenera figuras e este PDF
pytest -q                           # testes automatizados (sem rede, sem LLM real)
```

Notebooks: `01_eda`, `02_modelos`, `03_shap`, `04_avaliacao_llm_rag`. A explicação de cada camada está em `docs/bastidores/`.
