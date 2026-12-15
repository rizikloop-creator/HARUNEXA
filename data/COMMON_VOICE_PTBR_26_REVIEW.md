# Common Voice 26.0 — recorte brasileiro pt-BR: revisão de origem e ingestão

**Fonte selecionada:** Common Voice Scripted Speech 26.0 - Brazilian Portuguese, Mozilla Data Collective (MDC).

- Dataset ID: `cmruxo9ew00d3md07veethj6k`
- Locale publicado: `pt-BR`
- Licença indicada no cartão MDC: `CC0-1.0`
- Data de release exibida: 21/07/2026
- Arquivo do cartão: `common-voice-scripted-speech-26-0-brazil-2e99282f.tar.gz` (122,18 MB)
- Quantidades de referência: 3.762 train, 862 dev e 427 test (5.051 clips; aproximadamente 5h57 de áudio).
- Tarefa declarada: ASR; o conjunto é composto por fala lida e validada, filtrada por pelo menos um voto positivo, zero votos negativos e sotaques autodeclarados correspondentes ao português brasileiro.

## Por que este recorte foi escolhido

O Common Voice 27 geral tem locale `pt` e mistura registros `pt-BR`, `pt-PT` e registros sem variante identificada. Para um experimento cuja meta é pt-BR, a versão 26 com recorte explícito `pt-BR` é menos ambígua.

A escolha é apenas para um complemento pequeno de texto/transcrição brasileira. Não é um corpus de diálogos, instruções ou raciocínio. Não substitui um corpus geral e não resolve por si só a capacidade conversacional da HARUNEXA.

## Licença, consentimento e limites

O cartão MDC declara CC0-1.0 para este dataset. A documentação Common Voice explica que as sentenças e gravações dos datasets de idioma são disponibilizadas sob CC0. O cartão específico proíbe tentar determinar a identidade dos falantes. Os termos Mozilla também pedem que datasets Common Voice não sejam republicados, espelhados ou redistribuídos em outras plataformas; o acesso por terceiros deve ocorrer pelo MDC.

Por isso:
- obtenha o arquivo diretamente pela conta/canal autorizado do Mozilla Data Collective;
- não comite, anexe a GitHub Actions, publique, espelhe ou envie o arquivo original, seus TSVs, os áudios ou os textos extraídos para serviços externos;
- não tente reidentificar falantes;
- não retenha `client_id`, idade, gênero, sotaque, caminho de áudio ou metadados de participante;
- mantenha somente sentence_id, texto, split, licença e proveniência técnica mínima nos arquivos de trabalho locais;
- faça revisão de qualidade, deduplicação e triagem de possíveis dados pessoais antes de qualquer uso;
- trate os outputs do preparador como candidatos, não como um manifesto de treino aprovado.

**O script não concede direitos.** Ele exige hash SHA-256 da cópia local, valida os três splits e os filtros de votos, remove duplicatas cross-split priorizando test/dev/train, aplica heurísticas simples para e-mail, URL, CPF e telefone, e emite uma ficha de revisão vazia. A triagem de privacidade é heurística e não garante anonimização.

## Como obter e preparar o arquivo

1. Entre no Mozilla Data Collective com sua conta e abra a página oficial: https://mozilladatacollective.com/datasets/cmruxo9ew00d3md07veethj6k
2. Baixe a versão indicada pela página MDC para o seu dispositivo ou computador. Não use um espelho de terceiros.
3. Calcule o SHA-256 do arquivo local. Em um terminal com Python:

   ```bash
   python -c "import hashlib,sys; p=sys.argv[1]; h=hashlib.sha256(); f=open(p,'rb'); [h.update(b) for b in iter(lambda:f.read(1048576),b'')]; print(h.hexdigest())" common-voice-scripted-speech-26-0-brazil-2e99282f.tar.gz
   ```

4. Execute a ferramenta local do repositório, indicando o hash que acabou de calcular:

   ```bash
   python scripts/stage_common_voice_ptbr.py \
     --archive /caminho/para/common-voice-scripted-speech-26-0-brazil-2e99282f.tar.gz \
     --expected-sha256 HASH_REAL_DE_64_CARACTERES \
     --output-dir /caminho/local/harunexa-cv26-ptbr-review
   ```

5. Revise os candidatos e preencha `document_review_template.tsv` somente após análise humana. Mantenha os arquivos extraídos localmente e não os envie para GitHub.

Os nomes dos arquivos de saída são `candidate_train.jsonl`, `candidate_validation.jsonl` e `candidate_test.jsonl`. Eles carregam `authorization_status=PENDING_DOCUMENT_REVIEW`. Não os renomeie para `train.jsonl` nem os passe ao treinador enquanto o gate não aceitar um manifesto formal.

## Estado e aprovação humana — 15/12/2026

A aprovação humana em nível de conjunto foi confirmada pelo responsável do projeto e registrada em `data/common_voice_ptbr_26_approval.json`.

- **Aprovação humana do conjunto/seleção:** APROVADA, conforme confirmação explícita do responsável pelo projeto nesta conversa.
- **Origem e versão:** cartão oficial MDC conferido; Common Voice Scripted Speech 26.0 — Brazilian Portuguese, Dataset ID `cmruxo9ew00d3md07veethj6k`, release de 21/07/2026.
- **Licença:** o cartão oficial declara CC0-1.0; os termos Common Voice/MDC continuam aplicáveis, inclusive proibição de tentar identificar falantes e de re-hospedar, espelhar ou redistribuir o conjunto fora do fluxo MDC.
- **Contagens publicadas:** 3.762 train, 862 dev e 427 test (5.051 clipes; aproximadamente 5h57).
- **Limite do registro:** esta é aprovação humana em nível de conjunto e seleção. Não representa revisão individual de cada transcrição/clipe nem certificação jurídica independente.

### Bloqueios técnicos ainda ativos

- O arquivo de 122,18 MB não foi baixado nesta execução; portanto, não há SHA-256 local para registrar e a integridade do arquivo real ainda não foi verificada.
- A varredura de privacidade do conteúdo real ainda não foi executada. O filtro atual é heurístico e não certifica anonimização; ele descarta metadados de participante, mas não garante que cada transcrição esteja livre de dados pessoais.
- O script `scripts/stage_common_voice_ptbr.py` prepara **texto/transcrições apenas**. Não extrai, valida, armazena nem prepara os MP3s para treinamento de áudio.
- Os splits publicados train/dev/test foram conferidos no cartão MDC; a separação e a ausência de vazamento ainda precisam ser verificadas na cópia local por hashes/IDs/texto, sem recombinar partições.
- Os testes unitários do preparador ainda precisam ser executados em CI ou em ambiente local. A aprovação humana não equivale a teste técnico aprovado.

### Decisão de liberação

- **Aprovação humana do conjunto:** registrada.
- **Uso como candidato de dados ASR:** aprovado em nível de seleção, respeitando integralmente os termos MDC.
- **Liberação efetiva para treinamento de áudio:** BLOQUEADA até download oficial local, hash SHA-256, validação de integridade dos MP3s, revisão de privacidade/qualidade e implementação/teste do pipeline de áudio.
- **Liberação dos textos derivados:** BLOQUEADA até a auditoria real e o gate documental aplicável.
- **Publicação, espelhamento ou distribuição dos arquivos:** proibidos pelos termos aplicáveis.

Fontes oficiais conferidas:
- Cartão do conjunto no MDC: https://mozilladatacollective.com/datasets/cmruxo9ew00d3md07veethj6k
- Direitos e licença Common Voice: https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/
- Termos legais Common Voice: https://commonvoice.mozilla.org/terms/en.html

A aprovação humana foi registrada sem fabricar hash, resultado de teste, revisão por clipe ou autorização para redistribuição.
