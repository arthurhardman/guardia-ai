# Extras (anomalia, PII Azure, áudio) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Acrescentar à Guardiã AI três recursos:
- o sinal "fora do padrão dos dados de treino" (Isolation Forest mais as faixas do treino);
- a anonimização opcional pelo Azure Language;
- o relato ditado por áudio pelo Azure Speech.

**Architecture:**
- A anomalia é um nó novo do grafo LangGraph, alimentado por um artefato salvo em `models/`.
- O PII do Azure e o Speech são clientes REST finos, feitos com `httpx` e injetáveis (`transport`) para os testes. O backend de PII é escolhido por configuração.
- O front ganha um alerta no resultado e um gravador que converte o áudio para WAV 16 kHz no navegador.

**Tech Stack:** scikit-learn IsolationForest, httpx, FastAPI, React 19 + Vitest.

**Spec:** `docs/design/2026-12-13-extras-design.md`

## Global Constraints

- Nenhum teste usa rede: o Azure é simulado com `httpx.MockTransport` e o LLM continua `mock`.
- Chaves (`GUARDIA_AZURE_LANGUAGE_KEY`, `GUARDIA_AZURE_SPEECH_KEY`) ficam em `SecretStr`. Elas saem de `public_dict()`, que expõe só `*_definida: bool`, e nunca aparecem em log, trace ou auditoria.
- O relato bruto nunca vai à LLM nem à auditoria, e a resposta da API nunca o inclui.
- O áudio nunca é gravado em disco nem na auditoria.
- Mensagens ao usuário em português.
- As rotas novas não devolvem 502, 503 nem 504, porque o front lê esses códigos como "API fora do ar".
- O padrão de `GUARDIA_PII_BACKEND` é `regex`. O comportamento atual só muda se alguém configurar outro valor.
- Os textos de tela são exatamente os da spec: título "Sinais vitais fora do padrão dos dados de treino", texto "O modelo de risco nunca viu um caso assim. Confira a digitação e confie menos na previsão."

## Review Focus

1. **Valor exatamente igual ao mínimo ou ao máximo do treino** não conta como fora da faixa. Teste: `test_limite_exato_nao_e_fora_da_faixa`.
2. **Artefato `models/anomaly.joblib` ausente:** a análise segue, sem o sinal e sem erro. Teste: `test_sem_detector_analise_segue`.
3. **Entidade do Azure depois de caracteres acentuados ou emoji:** o deslocamento (offset) tem de mascarar exatamente o trecho certo. Teste: `test_offsets_com_acentos_e_emoji`.
4. **Azure PII falha (timeout ou 401):** o sistema usa as regras locais, registra o erro e nenhum relato bruto segue adiante. Teste: `test_azure_falha_cai_nas_regras`.
5. **Áudio vazio, grande demais ou não reconhecido:** erro claro, e o campo Relato fica intacto. Testes: `test_audio_vazio_422`, `test_audio_grande_413`, `test_nomatch_422`, e o teste de front `erro de transcrição não apaga o relato`.

---

### Task 1: Sinais vitais fora do padrão (Isolation Forest + faixa de treino)

**Files:**
- Create: `guardia/ml/anomaly.py`, `tests/ml/test_anomaly.py`, `models/anomaly.joblib` (gerado pelo `scripts/train.py`)
- Modify:
  - `guardia/config.py` (`anomaly_path: Path = Path("models/anomaly.joblib")`)
  - `scripts/train.py`
  - `guardia/graph.py`
  - `guardia/llm/parecer.py`, `guardia/llm/prompts.py`
  - `guardia/api/schemas.py`
  - `tests/test_graph.py`, `tests/api/test_analises.py`
  - `web/src/api/types.ts`, `web/src/components/ResultadoAnalise.tsx`, `web/src/pages/Atendimento.test.tsx`
  - `docs/bastidores/03_ml_em_producao.md`, `docs/relatorio.md`

**Interfaces:**
- Produces:
  - `ForaDaFaixa(BaseModel)`: `rotulo: str`, `valor: float`, `minimo: float`, `maximo: float`, `unidade: str`.
  - `AnomaliaResult(BaseModel)`: `anomalo: bool`, `score: float`, `fora_da_faixa: list[ForaDaFaixa]`, mais a propriedade `alerta -> bool` (`anomalo or bool(fora_da_faixa)`), que também é serializada como campo computado.
  - `AnomalyDetector`, com:
    - `treinar(df: DataFrame) -> AnomalyDetector` (classmethod);
    - `salvar(path: Path)`;
    - `load(path: Path) -> AnomalyDetector` (classmethod);
    - `avaliar(v: Vitals) -> AnomaliaResult`.
  - `Deps.anomalia: AnomalyDetector | None = None`, como último campo, com valor padrão.
  - O estado do grafo ganha `anomalia: AnomaliaResult | None`, e `AnaliseOut.anomalia: AnomaliaResult | None`.
  - `ParecerContexto.anomalia: AnomaliaResult | None = None`.
  - Ordem dos nós: `NOS = ["anonimizar", "prever_risco", "checar_anomalia", "explicar", …]`.

- [ ] **Step 1: Write failing tests** em `tests/ml/test_anomaly.py`, usando `load_dataset` do CSV real quando ele existir (senão `pytest.skip`) e a fixture `synthetic_df` para os casos de faixa:
  - `test_caso_extremo_e_alerta`:
    - entrada: `Vitals(idade=34, pa_sistolica=240, pa_diastolica=150, glicemia_mmol=14, temperatura_c=36.9, freq_cardiaca=190)`;
    - esperado: `r.alerta is True` e `{f.rotulo for f in r.fora_da_faixa} >= {"PA sistólica", "PA diastólica", "Frequência cardíaca"}`.
  - `test_caso_mediano_sem_alerta`:
    - entrada: as medianas do dataset convertidas para `Vitals`, que são 26 anos, 120/80, 7,5 mmol/L, 36,7 °C e 76 bpm;
    - esperado: `r.alerta is False`.
  - `test_limite_exato_nao_e_fora_da_faixa`:
    - entrada: um valor igual ao `max` do treino em `synthetic_df`;
    - esperado: aquela feature não aparece em `fora_da_faixa`.
  - `test_temperatura_em_celsius`:
    - entrada: `temperatura_c=34.5`, abaixo da faixa;
    - esperado: o item tem `unidade == "°C"`, `valor == 34.5` e `minimo` em °C, arredondado com 1 casa.
  - `test_salvar_e_carregar(tmp_path)`:
    - `load(path).avaliar(v)` dá o mesmo resultado que o detector original.

- [ ] **Step 2:** `pytest tests/ml/test_anomaly.py -v`. **Expected:** FAIL (`ModuleNotFoundError: guardia.ml.anomaly`).

- [ ] **Step 3:** Implement `guardia/ml/anomaly.py`:
  - Parâmetros: `IsolationForest(n_estimators=300, contamination=0.02, random_state=42)` sobre `FEATURES`.
  - Faixas: `min` e `max` por feature, nas unidades do dataset. A comparação é estrita (`<` e `>`).
  - Na saída, `BodyTemp` volta para °C com `(f-32)*5/9` e 1 casa.
  - `rotulo` vem de `ROTULOS`.
  - Unidades: anos, mmHg, mmHg, mmol/L, °C, bpm.
  - `score = decision_function`, com 3 casas; quanto mais negativo, mais anômalo.
  - Persistência: `joblib.dump(self)`.

- [ ] **Step 4:** `pytest tests/ml/test_anomaly.py -v`. **Expected:** PASS.

- [ ] **Step 5: Write failing graph and API tests:**
  - Em `tests/test_graph.py`:
    - o teste de ordem dos nós compara com o novo `NOS`, que tem 9 nós;
    - o caso sem relato passa a ter `len(nos) == 8`;
    - `test_anomalia_no_estado_e_auditoria`: com `Deps(..., anomalia=AnomalyDetector.treinar(synthetic_df))` e PA 240/150 com FC 190, espera `st["anomalia"].alerta is True` e o registro de auditoria com `"anomalia"` e `alerta: True`;
    - `test_sem_detector_analise_segue`: `Deps(anomalia=None)` dá `st["anomalia"] is None`, sem item em `erros`, e o trace de `checar_anomalia` diz "não treinado".
  - Em `tests/api/test_analises.py`:
    - `test_resposta_traz_anomalia`: `r.json()["anomalia"]` existe, seja `None` ou um dicionário com `alerta`.
  - Em `tests/llm/test_parecer.py`:
    - `test_prompt_menciona_fora_da_faixa`: `formatar_contexto_parecer(ctx)` com `anomalia` preenchida contém `"fora do padrão dos dados de treino"` e `"PA sistólica"`.

- [ ] **Step 6:** Run them. **Expected:** FAIL.

- [ ] **Step 7:** Implement:
  - **Grafo:**
    - nó `checar_anomalia` entre `prever_risco` e `explicar`;
    - entrada do trace: as features;
    - saída do trace: `"combinação atípica (score -0.011); fora da faixa: PA sistólica, …"`, ou `"dentro do padrão (score 0.158)"`, ou `"modelo de anomalia não treinado"`.
  - **Auditoria:** `registrar` grava `anomalia` (o `model_dump`, ou `None`).
  - **Parecer:** `gerar_parecer` repassa `anomalia` ao contexto. `formatar_contexto_parecer` acrescenta a seção `## Sinais vitais fora do padrão dos dados de treino` com cada item `- {rotulo}: {valor} {unidade} (no treino: {min} a {max})`, ou `- combinação atípica`. Sem alerta, a seção não aparece. O `MockParecerWriter` acrescenta uma linha `**Atenção** [mock]: sinais vitais fora do padrão…` quando `alerta`.
  - **Carregamento:** `Deps.from_settings` carrega o detector se `anomaly_path` existir.
  - **Treino:** `scripts/train.py` treina e salva `AnomalyDetector` em `s.anomaly_path` e imprime `"Anomalia: X% do treino marcado"`.

- [ ] **Step 8:** `pytest -q`. **Expected:** tudo PASS.

- [ ] **Step 9: Front test** em `web/src/pages/Atendimento.test.tsx`:
  - `test('mostra alerta de sinais fora do padrão')`: o mock de `analisar` devolve `anomalia: {anomalo: false, score: 0.01, alerta: true, fora_da_faixa: [{rotulo:'PA diastólica', valor:104, minimo:49, maximo:100, unidade:'mmHg'}]}`.
  - Esperado: o texto "Sinais vitais fora do padrão dos dados de treino" e "PA diastólica: 104 mmHg (no treino: 49 a 100)".
  - Rode `npx vitest run`. **Expected:** FAIL.

- [ ] **Step 10:** Implement:
  - os tipos `ForaDaFaixa` e `Anomalia` em `types.ts`, com `AnaliseOut.anomalia: Anomalia | null`;
  - o alerta em `ResultadoAnalise`, logo depois dos alertas de erro, com `tom="alerta"` e o texto da spec;
  - a linha "combinação atípica entre os sinais vitais" quando `anomalo`;
  - números no formato `pt-BR`.
  - Rode `npx vitest run && npx tsc -b`. **Expected:** PASS.

- [ ] **Step 11:** `.venv/bin/python scripts/train.py`. **Expected:** cria `models/anomaly.joblib` e imprime cerca de 2% do treino marcado. O RandomForest é retreinado com a mesma semente: confira com `git diff models/metadata.json` que as métricas não mudaram.

- [ ] **Step 12: Docs:**
  - **Guia 03:** seção "Fora do padrão dos dados de treino", com a calibração e a limitação de extrapolação do Isolation Forest, e um exercício: rodar o PA 240/150 e ver o trace.
  - **Relatório:** um parágrafo na seção de ML e uma linha na tabela de resultados.
  - Gere o PDF de novo com `scripts/build_relatorio.py`.

- [ ] **Step 13: Commit:** `feat(ml): sinal de sinais vitais fora do padrão dos dados de treino (Isolation Forest + faixas)`.

### Task 2: Dados pessoais com Azure Language PII

**Files:**
- Create: `guardia/safety/pii_azure.py`, `tests/safety/test_pii_azure.py`
- Modify:
  - `pyproject.toml` (`httpx>=0.27` sai de `dev` e vai para as dependências principais)
  - `guardia/config.py`
  - `guardia/graph.py`
  - `scripts/eval_fonar.py`
  - `.env.example`
  - `tests/test_config.py`, `tests/test_graph.py`
  - `docs/bastidores/01_configuracao.md`, `docs/relatorio.md`

**Interfaces:**
- Produces:
  - Settings:
    - `pii_backend: Literal["regex","azure"] = "regex"`;
    - `azure_language_endpoint: str | None = None`;
    - `azure_language_key: SecretStr | None = None`.
  - `class AzurePII`:
    - `__init__(endpoint: str, key: str, transport: httpx.BaseTransport | None = None, timeout: float = 10)`;
    - `.mascarar(texto: str) -> AnonResult`: só a parte do Azure; levanta exceção em falha HTTP.
  - `anonimizar_relato(texto: str, azure: AzurePII | None) -> tuple[AnonResult, str | None]`: com o Azure, roda o Azure e depois `anonymize()` sobre o resultado, somando as contagens. Se o Azure falhar, usa só `anonymize(texto)` e devolve a mensagem de erro.
  - `build_pii(s: Settings) -> AzurePII | None`: devolve `None` se o backend for `regex` ou faltar endpoint ou chave.
  - `Deps.pii: AzurePII | None = None`.
- Mapa de categorias: `Person→NOME`, `PhoneNumber→TELEFONE`, `Email→EMAIL`, `Address→ENDERECO`, `BRCPFNumber→CPF`, `IPAddress→IP`.
- Pedido: `POST {endpoint}/language/:analyze-text?api-version=2023-04-01&stringIndexType=UnicodeCodePoint`, com o cabeçalho `Ocp-Apim-Subscription-Key` e o corpo `{"kind":"PiiEntityRecognition","parameters":{"modelVersion":"latest","piiCategories":[...6]},"analysisInput":{"documents":[{"id":"1","language":"pt","text":texto}]}}`.
- Resposta: `results.documents[0].entities[]`, com `{text, category, offset, length}`. Se `results.errors` não estiver vazio, levanta exceção.

- [ ] **Step 1: Write failing tests** em `tests/safety/test_pii_azure.py`, com um `httpx.MockTransport` que devolve entidades fixas:
  - `test_entidades_viram_rotulos`:
    - texto: `"Sou Joana Prado, ligue 11 98888-7777"`;
    - entidades: `Person` no offset 4 com length 11, `PhoneNumber` no offset 23 com length 13;
    - esperado: `"Sou [NOME], ligue [TELEFONE]"` e a contagem `{"NOME":1,"TELEFONE":1}`.
  - `test_offsets_com_acentos_e_emoji`:
    - texto: `"Conceição 💜 disse que Raimundo me bate"`;
    - entidade: `Person` "Raimundo", com o offset calculado por `texto.index("Raimundo")`;
    - esperado: "Raimundo" vira `[NOME]`, e o resto fica idêntico.
  - `test_pedido_usa_categorias_e_chave`:
    - o transport captura o pedido;
    - esperado: o cabeçalho com a chave, `stringIndexType=UnicodeCodePoint` na URL e `"BRCPFNumber" in piiCategories`;
    - também: `"DateTime"` não está em `piiCategories`.
  - `test_regras_rodam_depois_do_azure`:
    - o Azure não devolve entidades para `"meu CPF é 123.456.789-09"`;
    - esperado: o resultado tem `[CPF]`.
  - `test_azure_falha_cai_nas_regras`:
    - o transport devolve 401;
    - esperado: `anonimizar_relato` devolve o texto mascarado pelas regras e `erro` contendo `"Azure indisponível"`, sem o texto bruto na mensagem de erro.
  - `test_build_pii`:
    - `regex`, ou `azure` sem chave, dão `None`;
    - `azure` com chave e endpoint dá `AzurePII`.
- Em `tests/test_config.py`:
  - `test_public_dict_sem_chaves_azure`: `public_dict()` não contém o valor da chave e tem `azure_language_key_definida` e `azure_speech_key_definida`.
- Em `tests/test_graph.py`:
  - `test_anonimizar_usa_azure_e_registra_falha`: `Deps(pii=AzurePII(..., transport=401))` dá `erros` com `"anonimizar: Azure indisponível"` e mesmo assim o `relato_anon` mascarado pelas regras.

- [ ] **Step 2:** Run them. **Expected:** FAIL (`ModuleNotFoundError`).

- [ ] **Step 3:** Implement:
  - `pii_azure.py`: as entidades são aplicadas do fim para o começo, para não deslocar os offsets.
  - Settings: as três chaves novas. A chave fica de fora de `public_dict`, que ganha `azure_language_key_definida`. Junto vem `azure_speech_key_definida`, porque a Task 3 já cria o campo e o teste de config cobre os dois.
  - Nó `anonimizar`: chama `anonimizar_relato(..., deps.pii)`. A saída do trace diz `"backend azure+regras"` ou `"backend regras"`. Um erro vai para `erros` como `"anonimizar: …"`.
  - `Deps.from_settings` usa `build_pii`.
  - `eval_fonar.py` usa `anonimizar_relato` com `build_pii(s)`.

- [ ] **Step 4:** `pytest -q`. **Expected:** tudo PASS.

- [ ] **Step 5: Docs:**
  - `.env.example`: um bloco `# --- Azure (opcional) ---` com `GUARDIA_PII_BACKEND=regex`, `GUARDIA_AZURE_LANGUAGE_ENDPOINT=` e `GUARDIA_AZURE_LANGUAGE_KEY=`.
  - Guia 01: as variáveis novas, mais o aviso de privacidade (o relato bruto vai ao Azure, no Brasil Sul).
  - Relatório (seção 9, Segurança, ética e LGPD): um parágrafo sobre a mesma troca.

- [ ] **Step 6: Commit:** `feat(safety): anonimização opcional com Azure Language PII, com volta às regras locais`.

### Task 3: Relato por áudio (Azure Speech)

**Files:**
- Create:
  - `guardia/audio.py`, `tests/test_audio.py`
  - `web/src/audio/wav.ts`, `web/src/audio/wav.test.ts`
  - `web/src/audio/gravador.ts`
  - `web/src/components/GravadorRelato.tsx`
- Modify:
  - `guardia/config.py`
  - `guardia/api/main.py`, `guardia/api/schemas.py`
  - `tests/api/test_consultas.py`
  - `web/src/api/client.ts`, `web/src/api/types.ts`
  - `web/src/pages/Atendimento.tsx`, `web/src/pages/Atendimento.test.tsx`
  - `.env.example`
  - `docs/bastidores/06_api_e_front.md`, `docs/relatorio.md`

**Interfaces:**
- Produces:
  - Settings: `azure_speech_key: SecretStr | None = None` e `azure_speech_region: str | None = None`.
  - `class AzureSpeech`:
    - `__init__(key: str, region: str, transport=None, timeout: float = 30)`;
    - `.transcrever(wav: bytes) -> str`.
  - `build_speech(s) -> AzureSpeech | None`.
  - `Deps.speech: AzureSpeech | None = None`.
  - Rota `POST /api/transcricoes`: o corpo é `audio/wav` cru e a resposta é `{"texto": str}`.
  - `Saude.transcricao: bool`.
  - No front: `api.transcrever(wav: Blob) -> Promise<{texto: string}>`, `codificarWav(amostras: Float32Array, taxa: number): Blob`, `gravarAudio(maxSegundos: number): Promise<GravacaoControle>` (com `parar()`, que devolve `Promise<Blob>` de WAV 16 kHz) e `<GravadorRelato onTexto={(t)=>…} />`.
- Pedido REST: `POST https://{region}.stt.speech.microsoft.com/speech/recognition/conversation/cognitiveservices/v1?language=pt-BR`, com os cabeçalhos `Ocp-Apim-Subscription-Key` e `Content-Type: audio/wav; codecs=audio/pcm; samplerate=16000`.
- Resposta:
  - `RecognitionStatus == "Success"`: devolve `DisplayText`.
  - `"NoMatch"` ou `"InitialSilenceTimeout"`: levanta `AudioNaoEntendido`.
  - Outro status, ou HTTP de erro: levanta `RuntimeError`.

- [ ] **Step 1: Write failing tests:**
  - Em `tests/test_audio.py`, com `MockTransport`:
    - `test_transcreve_sucesso`: `DisplayText` chega.
    - `test_pedido_regiao_idioma_cabecalhos`: a URL contém `brazilsouth.stt.speech.microsoft.com` e `language=pt-BR`.
    - `test_nomatch_vira_audio_nao_entendido`.
    - `test_http_erro_vira_runtimeerror`.
  - Em `tests/api/test_consultas.py`, com um client cujas deps têm `speech=AzureSpeech(..., transport)`:
    - `test_transcricao_ok`: devolve 200 e `{"texto": …}`.
    - `test_audio_vazio_422`.
    - `test_audio_grande_413`: corpo de 2,5 MB + 1 byte.
    - `test_nomatch_422`: a mensagem contém `"Não entendi o áudio"`.
    - `test_azure_falha_424`.
    - `test_sem_speech_404`: deps com `speech=None`; a mensagem contém `"Transcrição não configurada"`.
    - `test_saude_informa_transcricao`.
    - `test_audio_nao_vai_para_auditoria`: depois de uma transcrição, `audit.listar()` continua vazio.

- [ ] **Step 2:** Run them. **Expected:** FAIL.

- [ ] **Step 3:** Implement `audio.py`, a rota e o campo de saúde. A rota lê `await request.body()`. **Não** passa pela trava (`lock`), porque não usa o grafo. Limite: `MAX_AUDIO = 2_500_000` bytes. `Deps.from_settings` usa `build_speech`.

- [ ] **Step 4:** `pytest -q`. **Expected:** tudo PASS.

- [ ] **Step 5: Front tests:**
  - `wav.test.ts`:
    - `codificarWav(new Float32Array([0, 1, -1]), 16000)` gera um Blob de 44 + 6 bytes;
    - o cabeçalho começa por `RIFF`/`WAVE`, com taxa 16000, 1 canal e 16 bits;
    - as amostras são 0, 32767 e -32768.
  - `Atendimento.test.tsx`, com `vi.mock('../audio/gravador')` devolvendo um controle cujo `parar()` resolve um Blob:
    - `test('botão de gravar só aparece com transcrição configurada')`.
    - `test('texto transcrito entra no relato')`: o relato já tinha "Começo." e fica "Começo. Ele me empurrou.".
    - `test('erro de transcrição não apaga o relato')`: aparece a mensagem de erro, e o relato continua igual.
  - Rode `npx vitest run`. **Expected:** FAIL.

- [ ] **Step 6:** Implement:
  - **`wav.ts`:** PCM de 16 bits little-endian, com valores limitados a [-1, 1] (clamp).
  - **`gravador.ts`:** usa `getUserMedia`, `MediaRecorder`, `decodeAudioData` e `OfflineAudioContext(1, ceil(dur*16000), 16000)` para gerar o WAV. Para sozinho em 60 s. Este arquivo é só de navegador e não tem teste unitário.
  - **`GravadorRelato`:** usa `useQuery(['saude'])` para decidir se mostra o botão. Os botões são "🎤 Gravar relato" e "Parar (Ns)", e o estado "Transcrevendo…" aparece enquanto espera. O erro aparece num `Alerta` de `tom="alerta"`. Sem permissão de microfone, mostra a mensagem "Sem acesso ao microfone".
  - **Atendimento:** coloca o `GravadorRelato` abaixo do campo Relato, e o texto transcrito é acrescentado com um espaço.
  - **`client.ts`:** `transcrever` envia o Blob com `Content-Type: audio/wav`. Para isso, `chamar` deixa de forçar o cabeçalho JSON quando o corpo não é string.
  - Rode `npx vitest run && npx tsc -b && npm run build`. **Expected:** PASS.

- [ ] **Step 7: Docs:**
  - `.env.example`: `GUARDIA_AZURE_SPEECH_KEY=` e `GUARDIA_AZURE_SPEECH_REGION=brazilsouth`.
  - Guia 06: a rota nova na tabela e um exercício com `curl --data-binary @teste.wav`.
  - Relatório: os pontos de privacidade (o áudio não é guardado; o limite de 60 s vem do F0).
  - PDF de novo.

- [ ] **Step 8: Commit:** `feat(audio): relato ditado com Azure Speech (REST, até 60 s, áudio não é guardado)`.

### Task 4: Verificação no Azure real (com o Arthur)

- [ ] **Step 1:** O Arthur roda os comandos `az` que copiam a chave e o endpoint ou a região para o `.env`, sem passar pelo chat, e define `GUARDIA_PII_BACKEND=azure`.
- [ ] **Step 2:** `docker compose up -d --build`.
  - **Expected:** `/api/saude` responde `transcricao: true`.
  - **Expected:** uma análise com "Meu nome é Joana Prado e meu marido Carlos Souza me bate" volta `[NOME]` para os dois nomes, e o trace mostra `backend azure+regras`.
- [ ] **Step 3:** No navegador, grave uma frase curta. **Expected:** o texto aparece no campo Relato.
- [ ] **Step 4:** `GUARDIA_PII_BACKEND=azure GUARDIA_LLM_BACKEND=claude python scripts/eval_fonar.py`. **Expected:** as métricas ficam iguais ou melhores; anote no relatório se mudarem.
