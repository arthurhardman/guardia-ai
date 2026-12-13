# Extras da Guardiã AI: anomalia, PII no Azure e relato por áudio

Aprovado pelo Arthur em 13/12/2026 ("show, pode seguir"). Substitui as Tarefas 13–15 do plano original, que foram escritas para o Streamlit.

## Por quê

Os três extras são diferenciais do hackathon:
- **Isolation Forest**: uma segunda técnica de ML, não supervisionada, que diz quando o modelo de risco está fora do que conhece.
- **Azure Language**: anonimização mais forte, com detecção de entidades.
- **Azure Speech**: a profissional pode ditar o relato.

Custo zero: reaproveitamos os recursos F0 da Fase 4 (`tc-fase4-language-16294`, `assistente-voz-speech-8528`, Brasil Sul, assinatura "Azure subscription 1"). O F0 recusa pedidos acima da cota (erro 429) em vez de cobrar.

## 1. Sinais vitais fora do padrão dos dados de treino

Achado da calibração (13/12), que muda o desenho original:
- O dataset tem faixas estreitas: FC de 7 a 90, glicemia de 6,0 a 19,0 mmol/L, PA diastólica de 49 a 100 e temperatura de 98 a 103 °F.
- O Isolation Forest **não isola valores além do máximo do treino**. Os cortes aleatórios só acontecem dentro da faixa vista, então PA 240/150 com FC 190 recebe quase o mesmo score que PA 158/104 com FC 92.
- Uma glicemia normal de 4,8 mmol/L não é marcada, mesmo estando abaixo de tudo o que o modelo viu.

Por isso são **dois sinais**:
- `anomalo`: o Isolation Forest (`n_estimators=300`, `contamination=0.02`, `random_state=42`) acha a **combinação** atípica.
- `fora_da_faixa`: cada valor abaixo do mínimo ou acima do máximo do treino, com a faixa vista.

Como o resultado aparece:
- **Na tela**, se houver qualquer um dos sinais, aparece um alerta amarelo com o título "Sinais vitais fora do padrão dos dados de treino" e o texto "O modelo de risco nunca viu um caso assim. Confira a digitação e confie menos na previsão." Abaixo vem a lista, por exemplo "PA diastólica: 104 mmHg (no treino: 49 a 100)". A temperatura aparece em °C.
- **Onde mais entra**: no parecer (o redator recebe a informação), na auditoria e no trace (nó `checar_anomalia`, entre `prever_risco` e `explicar`).
- **O que não é**: não é alerta clínico. Não muda a classe de risco nem a prioridade.
- **Exemplo de demonstração**: o `caso_alto_risco` (PA 158/104, FC 92) dispara o alerta. Isso é verdade, e serve para a explicação no vídeo.
- **Sem o artefato**, a análise segue sem o sinal.

## 2. Dados pessoais com o Azure Language (PII)

**Ligar e desligar**
- `GUARDIA_PII_BACKEND=regex|azure`, com padrão `regex`.

**O que o `azure` faz**
1. Chama a REST `language/:analyze-text`, `kind: PiiEntityRecognition`, idioma `pt`, `stringIndexType=UnicodeCodePoint`.
2. Restringe as categorias a `Person`, `PhoneNumber`, `Email`, `Address`, `BRCPFNumber` e `IPAddress`, para não mascarar datas como "ontem", que a análise usa.
3. Troca cada entidade pelo nosso rótulo, por exemplo `[NOME]`.
4. Depois as regras locais rodam por cima, para nada que hoje é mascarado escapar.

**Contagem**
- `anon_contagem` soma o que as duas etapas mascararam.

**Se o Azure falhar**
- Pode ser timeout, chave inválida ou cota esgotada.
- O sistema usa só as regras e registra em `erros`: "anonimizar: Azure indisponível (…); usei as regras locais".
- O relato bruto nunca vai à LLM.

**Custo para a privacidade**
- Com `azure`, o relato bruto vai ao Azure, no Brasil Sul.
- Isso fica escrito no relatório e no guia.

## 3. Relato por áudio (Azure Speech)

**Na tela**
- Botão "🎤 Gravar relato" no Atendimento, que só aparece se `/api/saude` disser `transcricao: true`.
- A gravação tem até 60 s, com contagem, e o botão "Parar".
- O navegador grava, converte para WAV PCM 16 kHz mono e envia para `POST /api/transcricoes`, com o corpo `audio/wav` cru.
- O texto vai para o fim do campo Relato e continua editável.

**Na API**
- Chama a REST de áudio curto do Speech: `https://{região}.stt.speech.microsoft.com/speech/recognition/conversation/cognitiveservices/v1?language=pt-BR`.
- Usamos a REST, e não o SDK, porque o SDK precisa de bibliotecas nativas na imagem e o F0 só aceita áudio curto.

**Privacidade**
- O áudio não é salvo nem vai para a auditoria.

**Respostas de erro, todas em português**

| Situação | Código |
|---|---|
| Não entendeu o áudio | 422 |
| Áudio vazio ou maior que 2,5 MB | 413 ou 422 |
| Speech não configurado | 404 |
| Falha no Azure | 424 |

Não usamos 502, 503 ou 504, porque o front lê esses códigos como "API fora do ar".

## Fora do escopo

- Gravação maior que 60 s, porque o F0 não tem transcrição rápida nem em lote.
- Identificação de quem está falando.
- Guardar o áudio.
