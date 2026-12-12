# Guardiã AI — Design (Tech Challenge Fase 5 / Hackathon)

Data: 2026-12-12 · Autor do trabalho: Arthur (com Claude escrevendo o código)
Enunciado: `~/Downloads/POSTECH - HACKA IADT - Secretaria - Fase 5.pdf`

## 1. Intenção e o porquê

A Fase 5 pede um pequeno produto de IA para uma instituição que atende mulheres. Ele recebe os dados de um atendimento e apoia a profissional com quatro peças: **Dados, Machine Learning, LLM, RAG e aplicação**. São dois contextos: saúde e segurança da mulher. O grupo escolhe um cenário principal.

Há dois porquês:

1. **Fechar a pós** com um trabalho coerente que reaproveite o que as Fases 1 a 4 já construíram:
   - ML com métricas justificadas e SHAP;
   - LLM explicando predições;
   - RAG com citação, LangGraph, guardrails e auditoria;
   - saúde da mulher com Claude e Streamlit.
2. **O Arthur aprender como a aplicação funciona por dentro.** Ele quer entender:
   - as configurações;
   - o fluxo de uma requisição;
   - o que roda em cada etapa;
   - como subir e operar a aplicação.

   Escrever o código não é o foco dele: **o Claude escreve o código, e o Arthur configura, opera e explica.** O trabalho tem de ser algo que ele consiga apresentar e defender na banca e em entrevista. Isso é coerente com o alvo de carreira dele, AI Engineer de aplicação, com foco em RAG, avaliação e agentes.

## 2. Cenário escolhido

**Triagem de gestante no pré-natal.**

- Na consulta, a profissional informa os sinais vitais da paciente e registra um relato livre, digitado ou colado, descrevendo a situação.
- **Saúde:** um modelo de ML classifica o **risco materno** em baixo, médio ou alto.
- **Segurança:** a LLM lê o relato e:
  - resume o relato;
  - marca **indicadores de risco de violência doméstica**, com base nas perguntas do Formulário Nacional de Avaliação de Risco (FONAR, Lei 14.149/2021);
  - aponta o trecho do relato que sustenta cada indicador.
- **RAG:** consulta protocolos públicos e devolve orientações, com o documento e a página de onde cada uma saiu.
- **Decisão humana:** a profissional vê tudo e registra a decisão dela: aceitar, ajustar ou descartar.
- **Auditoria:** cada análise vira um registro.

Por que este cenário:
- liga os dois contextos de forma natural, já que violência na gestação é fator de risco materno;
- dá continuidade à Fase 4, que já tinha pré-eclâmpsia e relato de violência no demo.

## 3. Objetivos, não-objetivos e anti-objetivos

**Objetivos**
- Uma jornada completa, demonstrável em vídeo: entrada dos dados → ML + SHAP → análise do relato → RAG → parecer da LLM → decisão humana → auditoria.
- Pelo menos 2 modelos de ML comparados.
  - **Métrica principal:** recall da classe "alto risco". Um falso negativo deixa uma gestante de alto risco sem encaminhamento.
  - Discussão explícita do custo de cada tipo de erro.
- O RAG sempre cita a fonte, com documento e página.
- Quando a informação é insuficiente, a LLM diz isso em vez de recomendar.
- Atende todos os entregáveis: repositório Git, README, Dockerfile, notebooks ou scripts de treino, relatório técnico em PDF e vídeo de até 15 min.
- **Material de aprendizado do Arthur:**
  - uma aba "Bastidores" na aplicação;
  - guias por camada, cada um com tarefas de configuração para ele executar sozinho (detalhes na seção 8).

**Não-objetivos**
- Diagnóstico médico, prescrição ou decisão automática de segurança. Isso é proibido pelo enunciado.
- Fine-tuning de LLM. Já foi feito na Fase 3 e não é pedido aqui.
- Deploy em nuvem e IaC. Basta rodar com Docker na máquina.
- Arquitetura com vários agentes. Basta um grafo linear com um desvio.
- Usar dados reais de pacientes ou de vítimas.

**Anti-objetivos** (o trabalho falha mesmo que funcione)
- Uma interface que pareça tomar a decisão: nível de risco como veredito, sem o aviso e sem o passo de decisão humana.
- Métricas infladas por vazamento. O dataset UCI tem muitas linhas duplicadas, e elas precisam sair **antes** da divisão treino/teste.
- Chaves de API ou `.env` versionados no Git.
- O Arthur não conseguir explicar o caminho de uma requisição, nó a nó, nem onde cada configuração é lida.

## 4. Restrições

- **Linguagem e frameworks:** Python 3.12. O enunciado exige LangChain ou LangGraph; vamos usar **LangGraph** para o fluxo principal.
- **Dados:** só públicos, anonimizados ou sintéticos.
- **Máquina:** Mac M4 com 16 GB. Tudo precisa rodar localmente e dentro do Docker.
- **LLM:** Claude, via `langchain-anthropic`. O Arthur já tem `ANTHROPIC_API_KEY`. Modelo padrão: `claude-haiku-5-5`, configurável. Deve haver um backend alternativo, Ollama ou mock determinístico, para rodar sem chave e nos testes.
- **Prazo:** cerca de 2 meses, até meados de fev/2027. O Arthur considera folgado. Primeiro sai o núcleo completo (seções 6 a 8). Depois entram os diferenciais da seção 9, na ordem da lista. As duas últimas semanas ficam reservadas para as tarefas dos guias, o relatório e o vídeo.
- **Grupo:** o trabalho é oficialmente em grupo, mas o Arthur vai construir **a versão completa sozinho**, para aprender. Esta é uma versão própria dele. Como ela se encaixa na entrega do grupo (vira a entrega, serve de referência ou é mesclada) será combinado depois com os colegas. Isso fica fora deste design.

## 5. Abordagens consideradas

Quem faz o quê:

| Abordagem | Resumo | Situação |
|---|---|---|
| A. Arthur escreve, Claude orienta | esqueletos com TODO, revisão | descartada: o Arthur não quer focar em escrever código |
| B. Claude escreve em partes pequenas, Arthur responde perguntas sobre o código | | descartada: o foco no código é o mesmo da A |
| C. Misto: Arthur escreve só o núcleo | | descartada pelo mesmo motivo |
| **D. Claude constrói; Arthur configura, opera e estuda o fluxo** | todo o código feito pelo Claude, mais uma camada de observabilidade e guias que tornam o fluxo visível | **escolhida pelo Arthur** |

Busca do RAG:
- **ChromaDB persistente + embeddings multilíngues locais** (sentence-transformers, `paraphrase-multilingual-MiniLM-L12-v2`).
- Escolha do Claude. É o padrão de mercado, não exige uma segunda chave de API e contrasta com o TF-IDF da Fase 3, o que é bom para o relatório.

## 6. Componentes e fluxo

```
Streamlit (UI)
  └─ guardia/graph.py  (LangGraph StateGraph, estado tipado)
       1. anonimizar        → mascara CPF, telefone, e-mail, nomes e endereço no relato (regex + lista)
       2. prever_risco      → carrega o modelo treinado (joblib) e devolve classe + probabilidades
       3. explicar          → valores SHAP da predição (top fatores)
       4. analisar_relato   → LLM com saída estruturada: resumo + indicadores FONAR + trecho de evidência
                              (pula se o relato estiver vazio)
       5. buscar_protocolos → monta a consulta a partir do risco e dos indicadores, consulta o Chroma (top-k com metadados)
       6. gerar_parecer     → LLM: parecer para a profissional, citando [doc, página]; aviso fixo
       7. guardrail_saida   → remove prescrição/dose e frases categóricas; garante aviso e citações
       8. registrar         → grava a análise na trilha de auditoria
  └─ decisão humana (UI)    → aceitar / ajustar / descartar + justificativa → nova linha de auditoria ligada à análise
```

- **Desvio de alerta:** se o risco for alto, **ou** houver um indicador FONAR "grave" (ameaça com arma, tentativa de estrangulamento etc.), o parecer recebe uma faixa de prioridade. A faixa é **sugestão**; não há ação automática.
- **Bastidores:** cada nó registra, no próprio estado, a entrada resumida, a saída e o tempo gasto (`trace`).

**Configuração**
- Tudo em `guardia/config.py`, com pydantic-settings lendo o `.env`.
- Itens configuráveis: backend e modelo da LLM, temperatura, `top_k` do RAG, caminho do Chroma, caminho do modelo de ML, limiar de "alto risco", caminho da auditoria e nível de log.
- `.env.example` versionado; `.env` no `.gitignore`.

## 7. Dados, modelos e avaliação

**ML (saúde)**
- **Dataset:** Maternal Health Risk (UCI 863).
  - Colunas: Age, SystolicBP, DiastolicBP, BS, BodyTemp, HeartRate e RiskLevel (low / mid / high).
  - São cerca de 1.014 linhas, com muitas duplicadas.
- **Preparação:**
  - EDA;
  - remover duplicadas antes do split, documentando quantas eram;
  - divisão estratificada treino/teste.
- **Modelos:** Regressão Logística (baseline interpretável) × Random Forest × XGBoost. O mínimo exigido é 2.
- **Avaliação:**
  - validação cruzada estratificada;
  - matriz de confusão;
  - recall, precision e F1 por classe, com destaque para o recall de "high".
- **Limiar:** escolhido para priorizar o recall de "high" e configurável.
- **Explicação:** SHAP, global no notebook e local por predição na aplicação.

**Indicadores FONAR (segurança)**
- **Conjunto:** cerca de 30 relatos **sintéticos** em português, cada um rotulado com seus indicadores, cobrindo casos sem violência, ambíguos e graves.
- **Avaliação:** a extração da LLM é comparada com esses rótulos por precision/recall por indicador.
- **Isto não é ML treinado.** É a avaliação da LLM, um ponto que conversa com o foco do Arthur em avaliação.

**RAG**
- **Base de conhecimento:** documentos públicos baixados para `data/kb/`. Candidatos:
  - Lei 11.340/2006 (Maria da Penha);
  - Lei 14.149/2021 e o FONAR (CNJ/CNMP);
  - Manual de Gestação de Alto Risco do Ministério da Saúde;
  - norma técnica ou cartilha do Ministério da Saúde sobre atenção a mulheres em situação de violência.

  O conjunto final é escolha do builder, com no máximo 6 documentos. Antes de baixar, é preciso o OK do Arthur.
- **Ingestão:** script separado (`scripts/ingest.py`) que divide o texto em trechos com metadados de documento e página.
- **Avaliação:** cerca de 15 perguntas com o documento esperado, medindo hit@k.

## 8. Aprendizado do Arthur (requisito, não enfeite)

- **Aba "Bastidores":**
  - o grafo desenhado (mermaid gerado pelo LangGraph);
  - para a última análise: o estado em cada nó, o tempo gasto, o prompt enviado à LLM, os trechos recuperados com score e a configuração em uso (sem segredos).
- **Aba "Auditoria":** lista e detalhe dos registros. Mostra que é possível reconstruir qualquer análise.
- **`docs/bastidores/`, um guia curto por camada.** Cada guia termina com 2 ou 3 tarefas práticas que o Arthur executa:
  1. *Configuração e segredos:* `.env`, `config.py`, de onde sai cada valor. Tarefa: trocar o modelo da LLM e o limiar e ver o efeito.
  2. *O caminho de uma requisição:* do clique no Streamlit ao registro de auditoria. Tarefa: rodar o mesmo caso pela linha de comando (`python -m guardia.cli caso.json`) e comparar com o trace.
  3. *ML em produção:* como o artefato é salvo, carregado e versionado. Tarefa: retreinar com outro modelo e apontar a configuração para ele.
  4. *RAG por dentro:* ingestão, embeddings, Chroma e top-k. Tarefa: acrescentar um PDF, reindexar e fazer uma pergunta que só ele responde.
  5. *Docker:* imagem, volumes (Chroma, modelos, auditoria) e variáveis. Tarefa: subir com `docker compose up` e achar a auditoria no volume.
- **Roteiro do vídeo:** escrito para que o Arthur narre o fluxo com as próprias palavras, com uma "colinha" de números.

## 9. Diferenciais (entram depois do núcleo, nesta ordem)

1. Entrada do relato por áudio, via Azure Speech (reaproveita a Fase 4).
2. Isolation Forest para sinalizar sinais vitais fora do padrão, ligado à disciplina de Detecção de Anomalias da Fase 5.
3. Detecção de dados pessoais com Azure Language PII no lugar do regex, ligada às disciplinas de LGPD e Azure.

## 10. Entregáveis e estrutura do repositório

```
guardia-ai/
  guardia/            config, graph, nodes/, ml/, rag/, llm/, guardrails, audit, cli
  app/                streamlit (Atendimento, Pergunte aos protocolos, Auditoria, Bastidores)
  notebooks/          01_eda, 02_modelos, 03_shap, 04_avaliacao_llm_rag
  scripts/            train.py, ingest.py, eval_rag.py, eval_fonar.py
  data/               raw/ (UCI), kb/ (PDFs), synthetic/ (relatos rotulados)
  models/             artefato + metadata.json (métricas, data, versão das features)
  docs/               design/, bastidores/, relatorio.md → PDF, roteiro_video.md
  tests/              pytest (guardrails, anonimização, grafo com LLM mock, carga do modelo)
  Dockerfile, docker-compose.yml, .env.example, README.md
```

- **Auditoria:** arquivo JSONL com um registro por análise. Cada registro guarda:
  - id e timestamp;
  - hash da entrada anonimizada;
  - versão do modelo;
  - predição e top SHAP;
  - indicadores;
  - fontes recuperadas;
  - parecer;
  - configuração usada.

  A decisão humana vira uma linha nova que referencia o id da análise.

## 11. Decisões tomadas pelo Claude (para o Arthur conferir)

- **O que se reaproveita das fases anteriores:** as ideias e os padrões, não o código. O código desta fase é novo.
  - Os padrões são: guardrails, auditoria em JSONL, LLM explicando SHAP e RAG com citação.
  - O código da Fase 3 só existe em `fase3.zip` e `fase-3-fork.zip`. O clone da Fase 4 não está mais na máquina.
  - Trechos dos zips podem ser consultados como referência.
- **Decisão humana:** a profissional pode fazer três coisas:
  - **trocar a classe de risco**;
  - **marcar ou desmarcar indicadores FONAR**;
  - **escrever uma justificativa**, que é obrigatória.

  O parecer da LLM fica como foi gerado, sem edição, para a auditoria mostrar o que a IA disse e o que a pessoa decidiu. A aba Auditoria mostra a **taxa de correção humana**, ou seja, quantas vezes a decisão divergiu da sugestão. Esse número também entra no relatório.

## 12. Fica a critério do builder

- A biblioteca exata de cada peça, desde que dentro do que já foi decidido.
- O formato dos prompts.
- O tamanho dos trechos no RAG.
- O layout das telas.
- A lista final da base de conhecimento.
- A estratégia de testes.
- O conteúdo dos relatos sintéticos (gerados pela LLM e revisados).
