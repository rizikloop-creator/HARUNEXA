# Pesquisa de fontes para português brasileiro — 16/12/2026

## Decisão executiva

A HARUNEXA precisa separar três necessidades: texto para pré-treinamento linguístico, fala/transcrição para diversidade de registro e diálogos de instrução para SFT. Um dataset de ASR não deve ser rotulado automaticamente como corpus conversacional. Nenhuma fonte é liberada para treinamento apenas por ser gratuita ou estar listada num catálogo.

## 1. Common Voice Scripted Speech 26.0 — Brazilian Portuguese

- Catálogo Mozilla Data Collective: dataset com locale \`pt-BR\`, licença CC0-1.0, formato MP3 + TSV e tamanho listado de 122,18 MB.
- O TSV contém o texto associado aos clips; pode ser aproveitado como texto de língua após revisão de transcrição, normalização, deduplicação e validação de partições.
- É fala lida/scripted e o catálogo declara a tarefa principal como ASR. Portanto, contribui para grafia, vocabulário e correspondência texto-fala, mas não substitui diálogos espontâneos nem demonstra capacidade de seguir instruções.
- O download deve ocorrer pelo Mozilla Data Collective. Não copiar/espelhar o pacote no repositório público.

## 2. Common Voice Spontaneous Speech 6.0 — pt-BR

- Em 15/12/2026, a Mozilla anunciou a versão Spontaneous Speech 6.0 e informou que Brazilian Portuguese (pt-BR) foi aberto para contribuições pela primeira vez.
- A documentação técnica do formato espontâneo descreve campos para pergunta (\`prompt\`), transcrição da resposta (\`transcription\`), votos, identificador pseudônimo do participante e metadados adicionais. O fluxo inclui envio/validação da pergunta, gravação, transcrição e validação da transcrição.
- É a fonte mais promissora encontrada nesta pesquisa para linguagem mais natural: perguntas abertas com respostas espontâneas. Ainda assim, o dataset é classificado como ASR, não como SFT de assistente. As respostas não devem ser tomadas automaticamente como respostas corretas ou completas.
- Estado de aquisição: o anúncio de lançamento confirma a abertura da língua, mas ainda não foi verificada uma ficha individual pt-BR v6.0 com tamanho, arquivo e metadados de download no catálogo público consultado. Não inventar ID nem tamanho; confirmar no Data Collective autenticado antes do uso.
- Ao receber o pacote, aceitar apenas transcrições validadas e partições publicadas. Manter separação por participante usando o identificador pseudônimo apenas para evitar vazamento entre treino/validação/teste; não tentar reidentificar participantes. Excluir idade, gênero e outros metadados demográficos do corpus textual de treinamento. Não re-hospedar nem redistribuir o dataset ou áudio.

## 3. Corpus Carolina — Ada 1.3

- O portal oficial lista a versão Ada 1.3, atualizada em 26/11/2024; versões anteriores documentam mais de 800 milhões de tokens e ampla variedade de textos contemporâneos brasileiros.
- Carolina é útil para ampliar tipologia e registro: inclui textos de domínios diversos, com metadados de proveniência, autoria e licença.
- O próprio portal informa que as licenças variam por documento; existem itens de domínio público, licenças de compartilhamento parcial e restrições comerciais. O cabeçalho do corpus tem CC BY-NC-SA 4.0.
- Decisão: não importar o pacote inteiro nem presumir que “download gratuito” significa CC0. Filtrar documento por documento; para a primeira linha de treinamento do modelo, aceitar apenas itens cujo registro individual confirme domínio público ou CC0 e cujos metadados/hash/proveniência passem na auditoria. Deixar itens NC, SA ou com licença ambígua fora até revisão específica.

## 4. Regra de ingestão

Cada fonte precisa de:
1. origem oficial e versão fixa;
2. licença da fonte e licença do documento/registro;
3. permissão explícita para uso pretendido (treino interno, validação, distribuição de pesos e uso comercial separados);
4. arquivo local com SHA-256 e manifesto;
5. filtros de idioma/variante, duplicação, corrupção UTF-8, conteúdo impróprio e privacidade;
6. split por documento ou participante, sem trechos correlacionados cruzarem treino/validação/teste;
7. relatório agregado, sem colocar áudio ou textos fonte em artefato público.

## 5. Plano técnico após a liberação de fontes

1. Construir um corpus de pré-treino pt-BR mais amplo e tipologicamente balanceado; manter literatura de domínio público apenas como uma fração, não como quase todo o estilo do modelo.
2. Usar Common Voice Scripted como complemento de texto lido e, quando efetivamente disponível, Spontaneous Speech como material de fala natural/transcrita. Não misturar prompt/transcrição em SFT sem avaliar as perguntas e a qualidade das respostas.
3. Reunir instruções de SFT diversas, com respostas verificadas por humanos, equilíbrio de categorias e linguagem natural. Não reutilizar o lote sintético que mostrou colapso de resposta.
4. Introduzir replay de objetivo de linguagem do corpus aprovado durante o ajuste supervisionado, para reduzir sobreajuste a respostas repetitivas. Isso requer implementação e experimento pareado; ainda não foi executado.
5. Rodar o gate de diversidade antes do treino e o benchmark reservado depois do treino, além de avaliação humana cega de ortografia, naturalidade, coerência, fidelidade, utilidade, segurança e repetição.
6. Preservar o checkpoint base e manter todo SFT experimental privado. Geração pública só após os critérios linguísticos e jurídicos passarem.

## Limitações desta pesquisa

- O download do Common Voice depende de acesso ao Mozilla Data Collective pelo titular da conta; não foi baixado nem auditado nesta etapa.
- A ficha individual do Common Voice Spontaneous Speech 6.0 pt-BR ainda precisa ser confirmada no catálogo.
- O portal Carolina oferece licenças heterogêneas; esta pesquisa não libera nenhum documento individual.
- Esta nota orienta a triagem; não substitui revisão documental/jurídica nem avaliação humana do modelo.
