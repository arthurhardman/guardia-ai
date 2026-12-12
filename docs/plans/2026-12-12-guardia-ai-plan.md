# Guardiã AI — Plano de implementação

> **Para agentes executores:** sub-skill obrigatória: superpowers:subagent-driven-development ou superpowers:executing-plans. Os passos usam checkbox (`- [ ]`) para acompanhamento.

**Objetivo:** aplicação de apoio à triagem de gestantes no pré-natal. Ela combina:
- ML de risco materno, com SHAP;
- análise de relato de violência por LLM, com indicadores FONAR;
- RAG em protocolos públicos, com citação;
- parecer gerado pela LLM;
- decisão humana registrada em auditoria.

**Arquitetura:**
- Pacote Python `guardia/` com peças pequenas e trocáveis: preditor, anonimizador, analisador de relato, recuperador, redator do parecer e auditoria.
- As peças são orquestradas por um `StateGraph` do LangGraph. Cada nó grava o próprio trace no estado.
- Toda configuração vem de `Settings` (pydantic-settings + `.env`).
- A interface é Streamlit. CLI e Docker chamam o mesmo grafo.

**Stack:**
- Python 3.12;
- pandas, scikit-learn, xgboost, shap, joblib;
- langgraph, langchain-core, langchain-anthropic, langchain-ollama, langchain-chroma, langchain-huggingface;
- sentence-transformers, chromadb, pypdf;
- pydantic-settings, streamlit, pytest, fpdf2 (só nos testes).

**Spec:** `docs/design/2026-12-12-guardia-ai-design.md`

## Restrições globais

- Python 3.12. O ambiente virtual fica em `.venv/`. Dependências em `pyproject.toml`, instaladas com `pip install -e ".[dev]"`.
- Só dados públicos, anonimizados ou sintéticos. **Nenhum download sem o OK do Arthur no chat:** o dataset UCI e os PDFs da base de conhecimento.
- LLM padrão: `claude-haiku-5-5` via `ANTHROPIC_API_KEY`. Backends: `claude`, `ollama` e `mock`.
- Os testes nunca chamam rede nem LLM real. Usam sempre o backend `mock`.
- `.env`, `data/raw/`, `data/kb/*.pdf`, `chroma/`, `audit/` e `.venv/` ficam no `.gitignore`. `.env.example` é versionado.
- Todo parecer termina com o aviso fixo `AVISO = "Análise de apoio gerada por IA. Não é diagnóstico nem decisão: a conduta é da profissional responsável."`
- O texto que vai para a LLM e para a auditoria é **sempre** o relato já anonimizado.
- Métrica principal do ML: recall da classe `high`.
- Interface em português. Temperatura em °C (o dataset usa °F).

## Foco de revisão

1. **Temperatura digitada em °C** (por exemplo 37,5). O dataset está em °F. Esperado: a interface recebe °C e o preditor converte. Teste na Tarefa 3.
2. **Relato vazio ou só com espaços.** Esperado: o nó `analisar_relato` é pulado e o parecer diz "sem relato informado", sem inventar indicadores. Teste na Tarefa 8.
3. **Sem `ANTHROPIC_API_KEY`, ou com a API fora do ar.** Esperado: a análise continua com ML, SHAP e RAG. O parecer sai como "LLM indisponível", o erro fica registrado, e a aplicação não troca para o mock sem avisar. Teste na Tarefa 8.
4. **Sinais vitais fora da faixa fisiológica** (PA sistólica 0, idade 5, frequência cardíaca 400). Esperado: erro de validação com mensagem em português, antes do modelo rodar. Teste na Tarefa 3.
5. **Relato com CPF, telefone, e-mail ou nome.** Esperado: nenhum desses dados aparece no prompt nem no JSONL de auditoria. Teste na Tarefa 8, que inspeciona o prompt do mock e o arquivo de auditoria.

---

## Fase A — Fundação

### Tarefa 1: Esqueleto do projeto e configuração

**Arquivos:**
- Criar: `pyproject.toml`, `.gitignore`, `.env.example`, `README.md` (stub), `guardia/__init__.py`, `guardia/config.py`
- Teste: `tests/test_config.py`

**Interfaces:**
- Produz: `class Settings(BaseSettings)` com os campos:
  - `llm_backend: Literal["claude","ollama","mock"]="claude"`
  - `llm_model: str="claude-haiku-5-5"`
  - `ollama_model: str="llama3.1:8b"`
  - `llm_temperature: float=0.2`
  - `anthropic_api_key: SecretStr|None=None`
  - `rag_top_k: int=4`
  - `chroma_dir: Path=Path("chroma")`
  - `kb_dir: Path=Path("data/kb")`
  - `embedding_model: str="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"`
  - `model_path: Path=Path("models/risk_model.joblib")`
  - `high_risk_threshold: float=0.35`
  - `audit_path: Path=Path("audit/audit.jsonl")`
  - `log_level: str="INFO"`

  Usa `env_prefix="GUARDIA_"` (exceto `ANTHROPIC_API_KEY`, por alias) e `env_file=".env"`.
- Produz: `get_settings() -> Settings`, com cache `lru_cache`.
- Produz: `Settings.public_dict() -> dict`, sem segredos (usado na aba Bastidores e na auditoria).

- [ ] **Passo 1:** `git init`. Criar `.venv` com Python 3.12. Escrever o `pyproject.toml` com as dependências da Stack, os extras `dev` (pytest, fpdf2, ipykernel) e `[tool.pytest.ini_options] testpaths=["tests"]`. Rodar `pip install -e ".[dev]"`. Esperado: instala sem erro.
- [ ] **Passo 2: testes que falham:**
  - `test_defaults`: `Settings(_env_file=None).llm_model == "claude-haiku-5-5"` e `high_risk_threshold == 0.35`;
  - `test_env_override`: com monkeypatch, `GUARDIA_RAG_TOP_K=7` resulta em `rag_top_k == 7`;
  - `test_public_dict_hides_key`: com `anthropic_api_key="sk-x"`, `"sk-x"` não aparece em `str(public_dict())`.
- [ ] **Passo 3:** rodar `pytest tests/test_config.py -v`. Esperado: FAIL (import).
- [ ] **Passo 4:** implementar `guardia/config.py`. Escrever `.env.example` com todas as variáveis comentadas em português e `.gitignore` conforme as Restrições globais.
- [ ] **Passo 5:** rodar `pytest -v`. Esperado: PASS.
- [ ] **Passo 6:** commit `"chore: esqueleto do projeto e configuração"`.

> **Ponto de controle do Arthur:** copiar `.env.example` para `.env`, colocar a chave e rodar `python -c "from guardia.config import get_settings as g; print(g().public_dict())"`. Mudar `GUARDIA_RAG_TOP_K` no `.env` e ver o valor mudar.

---

## Fase B — Machine Learning (saúde)

### Tarefa 2: Dados, treino e escolha do modelo

**Arquivos:**
- Criar: `scripts/download_data.py`, `guardia/ml/__init__.py`, `guardia/ml/data.py`, `guardia/ml/train.py`, `scripts/train.py`, `notebooks/01_eda.ipynb`, `notebooks/02_modelos.ipynb`
- Teste: `tests/ml/test_data.py`, `tests/ml/test_train.py`

**Interfaces:**
- Produz:
  - `FEATURES = ["Age","SystolicBP","DiastolicBP","BS","BodyTemp","HeartRate"]`
  - `CLASSES = ["low risk","mid risk","high risk"]`
- Produz: `load_dataset(path: Path) -> tuple[pd.DataFrame, DedupReport]`.
  - `DedupReport` é um dataclass com `n_raw` e `n_unique`.
  - Remove duplicatas da linha inteira.
- Produz: `split(df, test_size=0.2, seed=42) -> tuple[X_train, X_test, y_train, y_test]`, estratificado.
- Produz: `train_and_select(df, seed=42) -> TrainResult`.
  - Treina `LogisticRegression` (com `StandardScaler` em pipeline), `RandomForestClassifier` e `XGBClassifier`, todos com `class_weight` ou peso de amostra balanceado.
  - Usa `StratifiedKFold(5)` no treino.
  - Escolhe o maior **recall de `high risk`** em CV; empate decide pelo F1 macro.
  - `TrainResult` é um dataclass com `best_name`, `pipeline`, `cv_table: pd.DataFrame`, `test_report: dict` (classification_report em dict) e `confusion: list[list[int]]`.
- Produz: `save_artifact(result, dedup, out: Path) -> None`. Grava `models/risk_model.joblib` e `models/metadata.json`, com:
  - `model_name`, `trained_at`, `features`, `classes`, `n_raw`, `n_unique`;
  - `cv_table`, `test_report`, `recall_high_test`.

- [ ] **Passo 1:** `scripts/download_data.py` baixa o CSV do UCI 863 para `data/raw/maternal_health_risk.csv`. **Pedir OK do Arthur antes de rodar.** Esperado: arquivo com cerca de 1.014 linhas.
- [ ] **Passo 2: testes que falham:**
  - `test_dedup_removes_exact_duplicates`: um DataFrame de 4 linhas, 2 idênticas, resulta em `n_raw=4` e `n_unique=3`;
  - `test_split_has_no_overlap`: nenhuma linha de `X_test` aparece em `X_train` (merge vazio), usando uma fixture sintética de 60 linhas;
  - `test_train_selects_by_recall_high`: na fixture sintética, `result.cv_table` tem 3 linhas e `result.best_name` é o argmax da coluna `recall_high`;
  - `test_metadata_written`: depois de `save_artifact`, o JSON tem `recall_high_test` entre 0 e 1 e `n_unique < n_raw`.
- [ ] **Passo 3:** rodar `pytest tests/ml -v`. Esperado: FAIL.
- [ ] **Passo 4:** implementar `data.py` e `train.py`. `scripts/train.py` lê `Settings.model_path`, treina com o CSV real e imprime a tabela de CV.
- [ ] **Passo 5:** rodar `pytest tests/ml -v`. Esperado: PASS. Rodar `python scripts/train.py`. Esperado: tabela com os 3 modelos e o artefato gravado.
- [ ] **Passo 6:** notebooks.
  - `01_eda`: distribuições, quantas duplicatas e por que removê-las antes do split.
  - `02_modelos`: tabela comparativa, matriz de confusão e texto sobre o custo do falso negativo de `high risk`. Executar e salvar com as saídas.
- [ ] **Passo 7:** commit `"feat(ml): treino e seleção do modelo de risco materno"`.

### Tarefa 3: Preditor com validação e SHAP

**Arquivos:**
- Criar: `guardia/ml/predictor.py`, `notebooks/03_shap.ipynb`
- Teste: `tests/ml/test_predictor.py`

**Interfaces:**
- Consome: artefato e `metadata.json` da Tarefa 2; `Settings.high_risk_threshold`.
- Produz: `class Vitals(BaseModel)` com faixas validadas:
  - `idade` 10–60;
  - `pa_sistolica` 60–250;
  - `pa_diastolica` 30–160;
  - `glicemia_mmol` 2–25;
  - `temperatura_c` 34–42;
  - `freq_cardiaca` 30–200.

  As mensagens de erro são em português. `to_features() -> dict` converte °C para °F (`c*9/5+32`) e mapeia para `FEATURES`.
- Produz: `RiskPrediction(BaseModel)` com:
  - `classe: str` (`low risk` / `mid risk` / `high risk`);
  - `probabilidades: dict[str,float]`;
  - `limiar_alto: float`;
  - `fatores: list[Fator]`, onde `Fator` tem `feature: str`, `valor: float` e `contribuicao: float`, ordenados por `abs(contribuicao)` decrescente, top 6;
  - `model_name: str`.
- Produz: `class RiskPredictor` com `load(path: Path, threshold: float) -> RiskPredictor` (classmethod) e `predict(v: Vitals) -> RiskPrediction`.
  - **Regra do limiar:** se `P(high) >= threshold`, a classe é `high risk`. Senão, vale o argmax entre `low` e `mid`.
  - SHAP da classe prevista: `TreeExplainer` para RF e XGB, `LinearExplainer` para LR.

- [ ] **Passo 1: testes que falham:**
  - `test_vitals_rejects_out_of_range`: `Vitals(idade=5, ...)` levanta `ValidationError`, com "idade" na mensagem;
  - `test_celsius_converted`: `Vitals(temperatura_c=37.0, ...).to_features()["BodyTemp"] == pytest.approx(98.6)`;
  - `test_threshold_forces_high`: com threshold 0,0, a classe é sempre `high risk`;
  - `test_factors_sorted_and_limited`: `len(fatores) <= 6` e ordem decrescente de `abs`;
  - `test_hypertensive_case_is_high`: com o artefato real (skip se ausente), PA 160/110, glicemia 12, idade 35 dá `high risk`.

  As fixtures treinam um modelo pequeno em tmp, usando `train_and_select` com os dados sintéticos da Tarefa 2.
- [ ] **Passo 2:** rodar `pytest tests/ml/test_predictor.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** implementar `predictor.py`.
- [ ] **Passo 4:** rodar `pytest tests/ml -v`. Esperado: PASS.
- [ ] **Passo 5:** `03_shap.ipynb`, com summary plot global e um waterfall de um caso alto. Executar e salvar.
- [ ] **Passo 6:** commit `"feat(ml): preditor com validação de sinais vitais e SHAP"`.

> **Ponto de controle do Arthur:** mudar `GUARDIA_HIGH_RISK_THRESHOLD` de 0,35 para 0,6 e rodar o mesmo caso limítrofe pelo Python. Explicar com as próprias palavras o que mudou no recall.

---

## Fase C — Segurança, LLM e RAG

### Tarefa 4: Anonimização, catálogo FONAR e guardrail de saída

**Arquivos:**
- Criar: `data/nomes_comuns.txt`, `guardia/safety/__init__.py`, `guardia/safety/anonymize.py`, `guardia/safety/fonar.py`, `guardia/safety/guardrails.py`
- Teste: `tests/safety/test_anonymize.py`, `tests/safety/test_guardrails.py`

**Interfaces:**
- Produz: `anonymize(text: str) -> AnonResult`. `AnonResult` tem `texto: str` e `contagem: dict[str,int]`. As substituições são:
  - `[CPF]`, `[TELEFONE]`, `[EMAIL]`, `[CEP]`, `[DATA]`;
  - `[NOME]`, para palavra capitalizada depois de "me chamo", "meu nome é", "marido", "companheiro", "ex", "filho", "filha" ou "sr.", "sra.", ou que esteja na lista `data/nomes_comuns.txt` (cerca de 300 primeiros nomes do IBGE, gerados à mão pelo Claude);
  - `[ENDERECO]`, para "Rua/Av./Avenida ... nº".
- Produz: `FONAR_INDICADORES: list[IndicadorDef]`. `IndicadorDef` tem `codigo` (ex.: `"AMEACA_ARMA"`), `pergunta` (texto da pergunta do formulário) e `grave: bool`. São de 12 a 16 itens baseados no FONAR: ameaça com arma, tentativa de estrangulamento, agressão na gestação, ciúme excessivo/controle, separação recente, descumprimento de medida protetiva, acesso a arma, uso de álcool ou drogas pelo agressor, ameaça de morte, agressão anterior, isolamento de família e amigos, dependência financeira, filhos presenciaram.
- Produz: `sanitize_output(texto: str) -> GuardrailResult`. `GuardrailResult` tem `texto: str` e `removidos: list[str]`.
  - Remove frases com dose ou prescrição (`\d+\s?(mg|ml|comprimid)`, "tome", "prescrevo", "administre").
  - Remove afirmações diagnósticas ("ela tem pré-eclâmpsia", "o diagnóstico é").
  - Garante que `AVISO` está no fim, sem duplicar.

- [ ] **Passo 1: testes que falham:**
  - CPF `123.456.789-00` vira `[CPF]`;
  - telefone `(11) 98765-4321` vira `[TELEFONE]`;
  - "meu marido João me ameaçou" vira "meu marido [NOME] me ameaçou", com `contagem["NOME"] == 1`;
  - um texto sem dados pessoais fica igual;
  - "Tome 250 mg de metildopa." é removido;
  - o aviso aparece uma única vez mesmo se o texto já o contiver;
  - todos os códigos de `FONAR_INDICADORES` são únicos, e há pelo menos 3 `grave=True`.
- [ ] **Passo 2:** rodar `pytest tests/safety -v`. Esperado: FAIL.
- [ ] **Passo 3:** implementar.
- [ ] **Passo 4:** rodar `pytest tests/safety -v`. Esperado: PASS.
- [ ] **Passo 5:** commit `"feat(safety): anonimização, catálogo FONAR e guardrail"`.

### Tarefa 5: Camada de LLM (analisador de relato e redator do parecer)

**Arquivos:**
- Criar: `guardia/llm/__init__.py`, `guardia/llm/factory.py`, `guardia/llm/schemas.py`, `guardia/llm/prompts.py`, `guardia/llm/relato.py`, `guardia/llm/parecer.py`
- Teste: `tests/llm/test_relato.py`, `tests/llm/test_parecer.py`, `tests/llm/test_factory.py`

**Interfaces:**
- Produz (`schemas.py`):
  - `Trecho(BaseModel)` com `doc: str` (nome amigável vindo de `FONTES.md`), `arquivo: str`, `pagina: int` (1-based), `texto: str` e `score: float`. Usado pelo RAG (Tarefa 6) e pelo parecer;
  - `IndicadorEncontrado` com `codigo: str`, `evidencia: str` (trecho literal do relato) e `confianca: Literal["baixa","media","alta"]`;
  - `AnaliseRelato` com `resumo: str`, `indicadores: list[IndicadorEncontrado]` e `informacao_suficiente: bool`.
- Produz: `get_chat_model(s: Settings) -> BaseChatModel`, para `claude` (`ChatAnthropic`) e `ollama` (`ChatOllama`). Para `mock`, levanta `ValueError`: o mock é feito por implementações próprias, não por um ChatModel.
- Produz: `class RelatoAnalyzer(Protocol)` com `analisar(relato_anon: str) -> AnaliseRelato` e duas implementações:
  - `LLMRelatoAnalyzer(chat)`: usa `chat.with_structured_output(AnaliseRelato)`, com o prompt de `prompts.RELATO_SYSTEM` (lista o catálogo FONAR, exige evidência literal e proíbe inventar). Descarta indicador cujo `codigo` não esteja no catálogo ou cuja `evidencia` não seja substring do relato.
  - `MockRelatoAnalyzer`: usa palavras-chave por código, é determinístico e guarda `self.ultimo_prompt` para os testes.
- Produz: `class ParecerWriter(Protocol)` com `escrever(ctx: ParecerContexto) -> str`, implementado por `LLMParecerWriter(chat)` e `MockParecerWriter`.
  - `ParecerContexto` tem `predicao: RiskPrediction`, `analise: AnaliseRelato|None`, `trechos: list[Trecho]` e `prioridade: bool`.
  - O prompt exige citar `[doc, p. N]`, dizer "informação insuficiente" quando for o caso e não prescrever.
  - O Mock guarda `ultimo_prompt`.
- Produz: `build_components(s: Settings) -> tuple[RelatoAnalyzer, ParecerWriter]`.

- [ ] **Passo 1: testes que falham:**
  - `MockRelatoAnalyzer` com "ele apontou uma arma para mim" encontra `AMEACA_ARMA`;
  - `LLMRelatoAnalyzer`, recebendo um chat falso que devolve um indicador com evidência inexistente, o descarta (use `RunnableLambda` como chat falso com `with_structured_output` simulado);
  - `get_chat_model` com `claude` devolve `ChatAnthropic` com `model == "claude-haiku-5-5"`, sem chamar a rede;
  - `MockParecerWriter` inclui `[doc, p. N]` dos trechos recebidos.
- [ ] **Passo 2:** rodar `pytest tests/llm -v`. Esperado: FAIL.
- [ ] **Passo 3:** implementar. Os prompts ficam em `prompts.py`, em português, como constantes nomeadas, para aparecerem na aba Bastidores.
- [ ] **Passo 4:** rodar `pytest tests/llm -v`. Esperado: PASS.
- [ ] **Passo 5:** teste manual com chave real: `python -m guardia.llm.relato "texto de exemplo"` imprime o `AnaliseRelato`. Esperado: JSON válido.
- [ ] **Passo 6:** commit `"feat(llm): analisador de relato e redator de parecer"`.

### Tarefa 6: RAG (ingestão e recuperação)

**Arquivos:**
- Criar: `guardia/rag/__init__.py`, `guardia/rag/store.py`, `scripts/ingest.py`, `data/kb/FONTES.md`
- Teste: `tests/rag/test_store.py`

**Interfaces:**
- Consome: `Trecho` de `guardia/llm/schemas.py` (Tarefa 5).
- Produz: `ingest(kb_dir: Path, s: Settings) -> IngestReport`.
  - Lê cada PDF com `pypdf`, página a página.
  - Divide com `RecursiveCharacterTextSplitter` (1.000 caracteres, sobreposição de 150), preservando `arquivo` e `pagina` nos metadados.
  - Recria a coleção `guardia_kb` no `s.chroma_dir`.
  - `IngestReport` tem `arquivos: int` e `trechos: int`.
- Produz: `class Retriever` com:
  - `__init__(s: Settings, embeddings=None)` (embeddings injetáveis para teste);
  - `buscar(consulta: str, k: int|None=None) -> list[Trecho]`;
  - `vazio() -> bool`.
- `FONTES.md` lista arquivo, título, órgão e URL de cada documento.

- [ ] **Passo 1:** propor ao Arthur a lista de 4 a 6 PDFs, com URL oficial e tamanho. **Baixar só depois do OK.** Salvar em `data/kb/` e preencher `FONTES.md`.
- [ ] **Passo 2: testes que falham:**
  - em tmp, gerar 2 PDFs com `fpdf2` (um com "medida protetiva" na página 2, outro com "pré-eclâmpsia" na página 1);
  - fazer `ingest` com embeddings falsos determinísticos (`DeterministicFakeEmbedding` do langchain-core não serve para similaridade, então use um embedding próprio de bag-of-words com hash, de dimensão 256);
  - `buscar("medida protetiva")[0]` tem `pagina == 2` e o arquivo certo;
  - `Retriever` sobre um diretório vazio dá `vazio() is True`, e `buscar` devolve `[]`.
- [ ] **Passo 3:** rodar `pytest tests/rag -v`. Esperado: FAIL.
- [ ] **Passo 4:** implementar. `scripts/ingest.py` chama `ingest` e imprime o relatório.
- [ ] **Passo 5:** rodar `pytest tests/rag -v`. Esperado: PASS. Rodar `python scripts/ingest.py`. Esperado: N arquivos e M trechos, com `chroma/` criado.
- [ ] **Passo 6:** commit `"feat(rag): ingestão de protocolos e recuperação com página"`.

> **Ponto de controle do Arthur:** apagar `chroma/`, rodar a ingestão de novo e fazer a mesma pergunta com `GUARDIA_RAG_TOP_K=2` e depois `=6`. Olhar os scores.

---

## Fase D — Fluxo, auditoria e interface

### Tarefa 7: Trilha de auditoria

**Arquivos:**
- Criar: `guardia/audit.py`
- Teste: `tests/test_audit.py`

**Interfaces:**
- Produz: `class AuditLog(path: Path)` com:
  - `registrar_analise(reg: dict) -> str`: gera `id` (uuid4) e `ts` (ISO UTC), acrescenta `tipo="analise"` e grava uma linha JSON (append, criando o diretório);
  - `registrar_decisao(analise_id: str, decisao: Decisao) -> None`, com `tipo="decisao"`;
  - `listar() -> list[dict]`;
  - `taxa_correcao() -> float`: fração das decisões em que a `classe_final` ou os `indicadores_finais` diferem da análise ligada. Devolve 0,0 se não houver decisões.
- Produz: `Decisao(BaseModel)` com `acao: Literal["aceitar","ajustar","descartar"]`, `classe_final: str`, `indicadores_finais: list[str]`, `justificativa: str` (min_length=10) e `profissional: str`.

- [ ] **Passo 1: testes que falham:**
  - um registro e uma decisão de aceitar dão taxa 0,0;
  - um ajuste trocando a classe dá taxa 0,5 depois de duas análises e duas decisões;
  - `Decisao(justificativa="ok")` levanta `ValidationError`;
  - o arquivo tem uma linha JSON válida por evento.
- [ ] **Passo 2:** rodar `pytest tests/test_audit.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** implementar.
- [ ] **Passo 4:** rodar `pytest tests/test_audit.py -v`. Esperado: PASS.
- [ ] **Passo 5:** commit `"feat: trilha de auditoria com decisão humana"`.

### Tarefa 8: Grafo LangGraph e CLI

**Arquivos:**
- Criar: `guardia/graph.py`, `guardia/cli.py`, `examples/caso_alto_risco.json`, `examples/caso_baixo_sem_relato.json`
- Teste: `tests/test_graph.py`

**Interfaces:**
- Consome: `Vitals`, `RiskPredictor`, `anonymize`, `RelatoAnalyzer`, `Retriever`, `ParecerWriter`, `sanitize_output`, `AuditLog`, `FONAR_INDICADORES`, `Settings.public_dict`.
- Produz: `class GuardiaState(TypedDict, total=False)` com:
  - `vitals: Vitals`;
  - `relato: str`;
  - `relato_anon: str`;
  - `anon_contagem: dict`;
  - `predicao: RiskPrediction`;
  - `analise: AnaliseRelato|None`;
  - `trechos: list[Trecho]`;
  - `prioridade: bool`;
  - `parecer: str`;
  - `guardrail_removidos: list[str]`;
  - `erros: list[str]`;
  - `trace: Annotated[list[TraceItem], operator.add]`;
  - `analise_id: str`.

  `TraceItem` é um dict com `no`, `entrada_resumo`, `saida_resumo` e `ms`.
- Produz: `Deps` (dataclass) com `predictor`, `analyzer`, `retriever`, `writer`, `audit` e `settings`. Também `Deps.from_settings(s) -> Deps`.
- Produz: `build_graph(deps: Deps) -> CompiledStateGraph`, com:
  - os nós `anonimizar → prever_risco → explicar → analisar_relato → buscar_protocolos → gerar_parecer → guardrail_saida → registrar`;
  - uma aresta condicional depois de `explicar`: se `relato_anon.strip()` estiver vazio, vai direto para `buscar_protocolos`.
  - (`explicar` só copia os fatores para o trace; o SHAP é calculado no preditor.)
- Regras:
  - `prioridade = predicao.classe == "high risk" or any(indicador grave)`;
  - a consulta do RAG junta a classe, os nomes dos indicadores e "gestação" ou "violência doméstica";
  - se o writer levantar exceção, `parecer = "LLM indisponível: análise sem parecer textual. " + AVISO` e o erro vai para `erros`;
  - o próprio grafo (não a LLM) põe prefixos fixos antes do texto do writer: `"Sem relato informado."` quando `analise is None`, e `"Base de protocolos não carregada."` quando `retriever.vazio()`.
- Produz: `analisar(vitals: Vitals, relato: str, deps: Deps) -> GuardiaState`, um atalho para `build_graph(deps).invoke(...)`.
- Produz: `python -m guardia.cli <caso.json>`, que imprime o parecer e o trace em tabela.

- [ ] **Passo 1: testes que falham.** Usam `Deps` com o preditor da fixture, os mocks, o retriever da Tarefa 6 sobre PDFs gerados e um `AuditLog` em tmp.
  - `test_trace_has_all_nodes`: o caso com relato dá 8 itens no trace, na ordem, e o relato vazio dá 7;
  - `test_empty_relato_skips_analysis`: o relato `"   "` resulta em `analise is None`, sem `analisar_relato` no trace e com "sem relato informado" no parecer;
  - `test_priority_on_grave_indicator`: risco baixo mais "tentou me enforcar" dá `prioridade is True`;
  - `test_pii_never_reaches_llm_or_audit`: um relato com CPF e telefone não deixa nenhum dos dois em `writer.ultimo_prompt`, `analyzer.ultimo_prompt` ou no conteúdo do arquivo de auditoria;
  - `test_llm_failure_degrades`: um writer que levanta `RuntimeError` resulta em "LLM indisponível" no parecer, `erros` não vazio e a predição presente;
  - `test_parecer_ends_with_aviso`.
- [ ] **Passo 2:** rodar `pytest tests/test_graph.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** implementar `graph.py` (cada nó mede o tempo com `time.perf_counter`) e `cli.py`.
- [ ] **Passo 4:** rodar `pytest -v`. Esperado: tudo PASS.
- [ ] **Passo 5:** rodar `GUARDIA_LLM_BACKEND=mock python -m guardia.cli examples/caso_alto_risco.json`. Esperado: parecer com prioridade e uma tabela de 8 nós.
- [ ] **Passo 6:** commit `"feat: fluxo LangGraph ponta a ponta e CLI"`.

> **Ponto de controle do Arthur:** rodar o mesmo caso com `mock` e com `claude` e comparar o trace e o tempo de cada nó. Abrir `audit/audit.jsonl` e achar a análise pelo `id`.

### Tarefa 9: Interface Streamlit

**Arquivos:**
- Criar: `app/Atendimento.py`, `app/pages/1_Pergunte_aos_protocolos.py`, `app/pages/2_Auditoria.py`, `app/pages/3_Bastidores.py`, `app/state.py`
- Teste: `tests/test_app.py`

**Interfaces:**
- Consome: `analisar`, `Deps.from_settings`, `AuditLog`, `Decisao`, `Retriever`, `ParecerWriter`, `prompts.*`, `build_graph(...).get_graph().draw_mermaid()`.
- `app/state.py`:
  - `get_deps() -> Deps`, com `st.cache_resource`;
  - guarda a última `GuardiaState` em `st.session_state["ultima"]`.

**Telas** (copy em português):
- **Atendimento:** faixa fixa no topo com o `AVISO`.
  - Formulário com os 6 sinais vitais (temperatura em °C) e uma área de texto "Relato".
  - O botão "Analisar" mostra:
    - um cartão de risco com as probabilidades;
    - um gráfico de barras dos fatores SHAP;
    - indicadores com a evidência destacada;
    - o parecer com as fontes;
    - uma faixa "Prioridade sugerida" quando `prioridade`.
  - Abaixo, o formulário de decisão: ação, classe final, indicadores finais (multiselect, pré-preenchido), justificativa e nome. Ao salvar, chama `registrar_decisao`.
- **Pergunte aos protocolos:** pergunta livre. Usa o `Retriever` mais o writer, com um contexto só de trechos, e mostra a resposta e os trechos com documento, página e score.
- **Auditoria:** tabela de análises com a decisão ligada, a taxa de correção como `st.metric` e o JSON completo ao clicar.
- **Bastidores:**
  - diagrama mermaid do grafo;
  - trace da última análise, nó a nó, com tempo;
  - prompts enviados;
  - trechos com score;
  - `Settings.public_dict()`;
  - `metadata.json` do modelo.

- [ ] **Passo 1: teste que falha:** `streamlit.testing.v1.AppTest.from_file("app/Atendimento.py")` com `GUARDIA_LLM_BACKEND=mock`. Preencher o caso alto e clicar em Analisar: `"high risk"` aparece no texto e não há exception.
- [ ] **Passo 2:** rodar `pytest tests/test_app.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** implementar as 4 telas.
- [ ] **Passo 4:** rodar `pytest -v`. Esperado: PASS. Rodar `streamlit run app/Atendimento.py` e percorrer a jornada no navegador (verificar no Browser pane).
- [ ] **Passo 5:** commit `"feat(app): interface Streamlit com bastidores e auditoria"`.

---

## Fase E — Avaliação, Docker e documentação

### Tarefa 10: Avaliação da LLM e do RAG

**Arquivos:**
- Criar: `data/synthetic/relatos.jsonl`, `data/synthetic/perguntas_rag.jsonl`, `scripts/eval_fonar.py`, `scripts/eval_rag.py`, `notebooks/04_avaliacao_llm_rag.ipynb`
- Teste: `tests/test_eval_data.py`

**Interfaces:**
- `relatos.jsonl`: 30 linhas `{"id","relato","indicadores_esperados":[codigos]}`, com pelo menos 8 sem violência, 8 ambíguos e 8 graves. São gerados pelo Claude e revisados, sem nomes reais.
- `perguntas_rag.jsonl`: 15 linhas `{"pergunta","arquivo_esperado"}`.
- `eval_fonar.py` grava `results/eval_fonar.json` com precision, recall e F1 por indicador e micro.
- `eval_rag.py` grava `results/eval_rag.json` com hit@1, hit@3 e hit@k.

- [ ] **Passo 1: testes que falham:**
  - todos os códigos em `indicadores_esperados` existem em `FONAR_INDICADORES`;
  - todo `arquivo_esperado` existe em `data/kb/`;
  - há pelo menos 30 e pelo menos 15 linhas, respectivamente.
- [ ] **Passo 2:** gerar os dois arquivos. Rodar `pytest tests/test_eval_data.py -v`. Esperado: PASS.
- [ ] **Passo 3:** rodar `python scripts/eval_fonar.py` (com Claude) e `python scripts/eval_rag.py`. Esperado: JSONs gravados.
- [ ] **Passo 4:** notebook 04 com as tabelas, 3 erros comentados da LLM e a discussão de falsos negativos de indicadores graves. Executar e salvar.
- [ ] **Passo 5:** commit `"feat(eval): avaliação de extração FONAR e do RAG"`.

### Tarefa 11: Docker

**Arquivos:**
- Criar: `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `scripts/entrypoint.sh`

**Interfaces:**
- Imagem `python:3.12-slim`, instalando o pacote.
- O modelo de embeddings é baixado no build (`RUN python -c "SentenceTransformer(...)"`), para não ser baixado em tempo de execução.
- Entrypoint: se `chroma/` estiver vazio e houver PDFs, roda `ingest`. Depois sobe `streamlit run app/Atendimento.py --server.address 0.0.0.0 --server.port 8501`.
- Compose:
  - serviço `guardia`;
  - `env_file: .env`;
  - volumes `./data/kb:/app/data/kb:ro`, `./models:/app/models:ro`, `chroma:/app/chroma` e `./audit:/app/audit`;
  - porta 8501;
  - healthcheck em `/_stcore/health`.

- [ ] **Passo 1:** escrever os arquivos.
- [ ] **Passo 2:** rodar `docker compose up --build -d`, depois `docker compose ps`. Esperado: `healthy`.
- [ ] **Passo 3:** abrir `http://localhost:8501`, analisar o caso alto e conferir a nova linha em `./audit/audit.jsonl` no host.
- [ ] **Passo 4:** commit `"chore: Dockerfile e docker-compose"`.

> **Ponto de controle do Arthur:** derrubar o container, apagar o volume `chroma` e subir de novo. Ver a ingestão acontecer no log (`docker compose logs -f`).

### Tarefa 12: Guias "Bastidores", README, relatório e roteiro

**Arquivos:**
- Criar: `docs/bastidores/01_configuracao.md`, `02_caminho_da_requisicao.md`, `03_ml_em_producao.md`, `04_rag_por_dentro.md`, `05_docker.md`, `docs/relatorio.md`, `docs/roteiro_video.md`
- Modificar: `README.md`

**Conteúdo:**
- Cada guia segue a spec, seção 8:
  - explica a camada apontando arquivo e linha;
  - tem um diagrama mermaid quando ajuda;
  - termina com 2 ou 3 "Tarefas do Arthur", com o resultado esperado de cada uma.
- **README:** problema, arquitetura (mermaid do grafo), como rodar (venv e Docker), variáveis de ambiente, resultados principais (números de `metadata.json` e `results/`), limitações e o aviso de uso.
- **Relatório:** problema, dados, preparação, modelos e métricas, SHAP, LLM, RAG, avaliação, segurança e LGPD, e limitações. Conversão para PDF com `pandoc docs/relatorio.md -o docs/relatorio.pdf` (ou pelo navegador, se não houver pandoc).
- **Roteiro:** até 15 minutos, com a jornada completa e uma colinha de números.

- [ ] **Passo 1:** escrever os guias e rodar, de verdade, cada "Tarefa do Arthur" para confirmar que o resultado esperado bate.
- [ ] **Passo 2:** README, relatório e PDF. Esperado: `docs/relatorio.pdf` existe.
- [ ] **Passo 3:** roteiro.
- [ ] **Passo 4:** commit `"docs: guias de bastidores, README, relatório e roteiro"`.

---

## Fase F — Diferenciais (depois do núcleo, nesta ordem)

### Tarefa 13: Relato por áudio (Azure Speech)
- Criar `guardia/audio.py` com `transcrever(wav_bytes: bytes, s: Settings) -> str`, via `azure-cognitiveservices-speech`, idioma `pt-BR`.
- Configuração: `GUARDIA_AZURE_SPEECH_KEY` e `GUARDIA_AZURE_SPEECH_REGION` como campos opcionais em `Settings`.
- No Atendimento, `st.audio_input` preenche o campo Relato. Se a chave estiver ausente, o widget fica oculto, com uma explicação.
- Teste: com o SDK mockado, `transcrever` devolve o texto, e sem chave levanta `ValueError` com mensagem clara.

### Tarefa 14: Sinais vitais fora do padrão (Isolation Forest)
- Criar `guardia/ml/anomaly.py` com `treinar_anomalia(df) -> IsolationForest` (salvo em `models/anomaly.joblib`) e `score_anomalia(v: Vitals) -> AnomaliaResult(anomalo: bool, score: float)`.
- Um nó novo, `checar_anomalia`, entra depois de `prever_risco`. O resultado vai para o parecer e para a auditoria.
- Teste: PA 240/150 com FC 190 dá `anomalo is True`, e um caso mediano do dataset dá `False`.

### Tarefa 15: Dados pessoais com Azure Language PII
- `anonymize` ganha `backend: Literal["regex","azure"]` via `GUARDIA_PII_BACKEND`. O backend `azure` usa `recognize_pii_entities` (pt-BR) e cai no regex com erro registrado se falhar.
- Teste: com o client mockado, as entidades `Person` e `PhoneNumber` são substituídas.

Cada diferencial termina com: `pytest -v` PASS, uma seção nova no guia correspondente e um commit.
