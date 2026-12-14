# Registro jurídico estruturado por dispositivo — HARUNEXA

## Objetivo

Cada linha de `lei_11340_device_events.jsonl` representa **um evento sobre um dispositivo específico** da Lei nº 11.340/2006. Inclusão, alteração, revogação, veto, regulamentação e interpretação judicial são eventos separados. O registro não substitui parecer jurídico nem decide, sozinho, qual redação deve ser aplicada a um caso.

## Arquivos

- `LEGAL_DEVICE_REGISTRY.schema.json`: contrato de dados (JSON Schema Draft 2020-12).
- `lei_11340_device_events.jsonl`: eventos já mapeados, um objeto JSON por linha.
- `scripts/validate_legal_device_registry.py`: validador independente, sem dependências externas.
- `tests/test_validate_legal_device_registry.py`: testes de integridade do registro.

## Identidade e hashes

Cada registro possui um `record_id` estável e a chave canônica do dispositivo. Os três hashes são distintos:

1. `source_artifact_sha256`: bytes do PDF/HTML oficial arquivado, sem alteração.
2. `prior_device_text_sha256`: texto exato do dispositivo imediatamente anterior ao evento.
3. `resulting_device_text_sha256`: texto exato do dispositivo após o evento.

**A primeira etapa de arquivamento foi concluída.** Os hashes dos bytes brutos das seis páginas oficiais de publicação original já estão preenchidos em `source_artifact_sha256` para os 19 eventos abrangidos. Os hashes do texto anterior e posterior de cada dispositivo continuam deliberadamente nulos até a extração determinística, comparação com a versão imediatamente anterior e revisão do método. Não se deve produzir hash a partir de paráfrase, excerto incompleto ou OCR contaminado. O pacote ZIP foi preservado na Biblioteca em `/HARUNEXA/Arquivo_Legislativo/Lei_11340_2006/harunexa-lei-11340-source-audit-run-49198528266.zip` e também como artefato do GitHub Actions run `49198528266` (artifact `16710769706`). As páginas HTML são transcrições oficiais dos repositórios da Câmara/Senado, não fac-símiles das páginas do DOU.

Canonicalização planejada: UTF-8, Unicode NFC e finais de linha LF; remover apenas espaços externos. Não remover acentos, pontuação, numeração, parágrafos, incisos ou alíneas. A especificação da canonicalização será versionada junto com o extrator.

## Proveniência e vigência

A publicação no DOU, data, página e coluna foram conferidas nos índices do Senado/Câmara. O texto das leis modificadoras foi preservado a partir das páginas oficiais de publicação original da Câmara dos Deputados e da publicação original do Senado para a Lei 15.455/2026. Os links exatos e os hashes brutos constam de `data/LEI_11340_SOURCE_ARCHIVE_STATUS.md`. A data de promulgação nunca é tratada automaticamente como data de vigência. Nos registros iniciais, a vigência está datada na publicação porque o artigo final de cada lei modificadora consultada diz expressamente que entra em vigor na data de sua publicação.

Veto é associado ao **dispositivo atingido**, e não apenas à existência de mensagem de veto na lei modificadora. Exemplo: a Lei 15.455/2026 teve veto parcial, mas a Mensagem 579/2026 identifica como vetado trecho do art. 8º que acrescentaria inciso ao art. 30-A da LC 150/2015; o parágrafo único acrescentado ao art. 11 da Lei 11.340/2006 não é o trecho vetado.

## Primeira carga e limites

A primeira carga tem eventos relativos a 2025–2026, incluindo a inclusão e posterior revogação do art. 22, § 5º, e alterações de 2026 nos arts. 11, 12-C, 12-D, 16-A, 22, 24-A, 35 e 39. É uma **amostra estruturada inicial**, não a reconstrução completa de todas as alterações desde 2006. A cronologia histórica anterior será incorporada após obtenção das publicações oficiais de cada lei modificadora e mensagem de veto.

Todos os registros permanecem `pending_human_review`. As três permissões são `false`: treinamento, embeddings e RAG continuam bloqueados. Um texto oficial consultado não é, por si só, um dispositivo jurídico validado para uso pelo sistema.

## Execução local / CI

```bash
python scripts/validate_legal_device_registry.py
python -m unittest tests.test_validate_legal_device_registry -v
```

O validador impede hashes malformados, identificadores duplicados, vigência confirmada sem fundamento, revogações sem evento/fonte/data e qualquer promoção automática das permissões.
