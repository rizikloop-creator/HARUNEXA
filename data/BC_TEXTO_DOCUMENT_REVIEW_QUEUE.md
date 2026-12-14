# HARUNEXA — fila documental por arquivo: BC-TEXTO/UEL

**Finalidade:** transformar o inventário já catalogado em uma fila rastreável de revisão individual. Este arquivo é uma ferramenta de triagem, não uma autorização de uso.

## Base documental preservada

- Catálogo institucional: https://projetos.uel.br/bibliotecacomum/bc-texto/
- Snapshots originais compactados em `data/bc_texto_author_inventory_snapshot.csv` and `data/bc_texto_20_file_download_attempts_snapshot.csv`; o ZIP contém `bc_texto_author_inventory_snapshot.csv` e `bc_texto_20_file_download_attempts_snapshot.csv`.
- Os hashes SHA-256 dos dois CSVs ficam no `summary.json` gerado pelo pipeline e o hash do inventário também fica em cada linha da fila.
- Geração reproduzível: `scripts/build_bc_texto_review_queue.py`.

## Resultado do inventário

A fila contém **585 nomes de arquivos distintos**, organizados em **188 grupos de autores**. O arquivo `author-group-index.tsv` preserva os títulos candidatos no nível do grupo, enquanto `document-review-queue.tsv` mantém uma linha por PDF e referencia o grupo por `author_group_id`. O inventário declara 585 obras/arquivos ao somar as quantidades dos grupos. Em nove grupos, a quantidade de títulos não coincide com a quantidade de arquivos. Por isso, o gerador preserva títulos candidatos no nível do grupo e deixa `work_title` vazio: não associa silenciosamente um título específico a um PDF sem evidência individual. Em 179 grupos, a contagem de títulos e arquivos coincide, mas a associação pela ordem ainda não foi verificada; em nove grupos, nem a cardinalidade coincide.

Um snapshot separado registra **20 tentativas de download**, todas com HTTP 404 no caminho testado `.../bc-texto/obras/{filename}`. Todos os 20 nomes aparecem no inventário. Esse resultado comprova somente a falha daquele caminho solicitado; não comprova que os arquivos estejam indisponíveis em outro endpoint. Os demais 565 arquivos não foram testados nesse snapshot.

O relatório anterior de auditoria amostral de 50 registros, descrito em `BC_TEXTO_SOURCE_REVIEW.md`, é um artefato distinto (35 PDFs baixados e examinados, 13 erros 404 e 2 excedendo o limite configurado). Não misturar os resultados dos snapshots de 20 e 50 registros nem tentar conciliá-los sem os manifests individuais correspondentes.

## Estado por arquivo

Todos os 585 registros começam com:
- `rights_review_status=not_reviewed_for_exact_file`;
- `per_file_license_status=not_verified`;
- `human_review_status=pending_human_review`;
- `training_allowed=false`, `embedding_allowed=false`, `rag_allowed=false`.

A presença no catálogo e a descrição institucional de “licenças abertas” não substituem a licença aplicável à edição e ao PDF exatos. Não baixar novamente usando o caminho que produziu 404 sem primeiro confirmar o link individual do catálogo. O próximo passo por arquivo é confirmar título/edição e URL, verificar o PDF e seus elementos de terceiros, registrar evidência de licença e só então encaminhar a revisão humana.

## Regerar e testar

```bash
python -m zipfile -e data/bc_texto_source_snapshots.zip data
python scripts/build_bc_texto_review_queue.py \
  --inventory data/bc_texto_author_inventory_snapshot.csv \
  --attempts data/bc_texto_20_file_download_attempts_snapshot.csv \
  --output reports/bc-texto-review-queue/document-review-queue.tsv \
  --group-index reports/bc-texto-review-queue/author-group-index.tsv \
  --summary reports/bc-texto-review-queue/summary.json

python -m unittest tests.test_build_bc_texto_review_queue -v
```

O workflow `HARUNEXA checks` gera e publica a fila como artefato `harunexa-bc-texto-document-review-queue`. A fila não faz downloads, não extrai texto e não aprova direitos. Nenhum registro é autorizado para treinamento, embeddings ou RAG.
