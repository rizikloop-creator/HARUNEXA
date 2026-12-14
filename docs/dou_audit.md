# Auditoria do recorte DOU antes do treinamento

## Snapshot

A auditoria usa o dataset `dataseek/ptbr-dou` fixado no commit `23d9aef6ab7744ae76ef3af222ec82ec5cc66772`. O arquivo `data/data_0.parquet` deve corresponder ao tamanho 30.169.798 bytes e ao SHA-256:

`44faec35a011fd9eab3aee68e4668dcdd7641bc4dfe76eb7305fac17ffe8d607`

O notebook Colab `notebooks/harunexa_dou_source_audit.ipynb` baixa somente esse Parquet, verifica o hash, exporta os registros para um JSONL temporário fora do repositório e executa a auditoria. Não usar `main` sem nova revisão e novo hash.

## Execução local

Depois de exportar o Parquet fixado para JSONL no ambiente local:

```bash
python scripts/audit_dou_records.py \
  --input data/private/dou-candidate.jsonl \
  --output reports/dou-candidate-audit.json
```

O relatório guarda SHA-256 da entrada, contagens por status, tipo e categoria, domínios dos PDFs, identificadores de matéria/artigo e sinalizadores. **O corpo das matérias nunca é escrito no relatório.** A ferramenta procura e-mails, telefones, CPF formatado e termos de contexto sensível; verifica caracteres quebrados, mojibake, caracteres de controle, textos muito curtos, contagens divergentes de caracteres/palavras e duplicatas de texto normalizado. Também resume distribuições de tamanho sem revelar o conteúdo.

## Execução reproduzível do snapshot fixado

A forma preferencial é:

```bash
python -m pip install pyarrow huggingface_hub
python scripts/fetch_and_audit_dou.py --output reports/dou-source-audit.json
```

O executor baixa somente o Parquet da revisão fixada em `23d9aef6ab7744ae76ef3af222ec82ec5cc66772`, verifica tamanho, SHA-256 e quantidade de linhas, processa em lotes e mantém o Parquet e JSONL temporário em uma pasta temporária que é removida ao final.

Também existe o notebook [HARUNEXA — auditoria inicial do DOU no Colab](../notebooks/harunexa_dou_source_audit.ipynb) e o workflow manual [dou-source-audit.yml](../.github/workflows/dou-source-audit.yml). No GitHub, abra **Actions → HARUNEXA DOU source audit → Run workflow**. O workflow guarda apenas o relatório sem texto como artefato por 14 dias; não publica o Parquet ou JSONL bruto.

## Campos e URLs da fonte

O esquema fixado tem `identifica` e `titulo`; `titulo` pode estar vazio. O auditor exige `identifica` e usa `titulo` quando preenchido, com fallback para `identifica`. Não trate ausência de `titulo` isoladamente como falha do registro.

Os PDFs/visualizadores nesta versão usam links legados `http://pesquisa.in.gov.br/...`. O validador aceita HTTP somente para o host exato `pesquisa.in.gov.br` e HTTPS para hosts sob `in.gov.br`; isso é validação de formato/domínio declarado, não confirmação de que o documento foi obtido ou conferido. A conferência do PDF oficial permanece uma etapa humana.

## Interpretação

- `candidate_for_human_review`: passou apenas pelas checagens automáticas básicas. Ainda exige PDF oficial, confirmação de que é ato oficial e revisão humana de direitos, privacidade e qualidade.
- `hold_review_required`: há um problema ou sinalizador que precisa de análise. Não aprovar nem remover sem entender a ocorrência.

Todas as linhas mantêm `training_allowed=false` e `embedding_allowed=false`. A ferramenta não cria allowlist nem preenche `rights_registry.tsv`.

## Limitações

Regex não identifica todos os dados pessoais ou sensíveis, e pode produzir falsos positivos. Nomes próprios podem ser necessários ao texto de um ato, mas devem ser examinados no contexto. A regra de copyright para atos oficiais não resolve automaticamente direitos de materiais de terceiros incorporados, a natureza da matéria, a privacidade nem outros direitos. A fonte deve ser usada como complemento formal/jurídico, nunca como representação de todo o português brasileiro.

Consulte `data/DOU_SOURCE_REVIEW.md` e mantenha o benchmark pt-BR de 30 tarefas fora do treino.
