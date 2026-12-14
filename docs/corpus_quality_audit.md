# Auditoria de qualidade do corpus preparado

Execute somente depois de obter autorização para processar os documentos e preparar os arquivos JSONL:

```bash
python scripts/audit_corpus_quality.py \
  --train data/processed/train.jsonl \
  --validation data/processed/validation.jsonl \
  --test data/processed/test.jsonl \
  --output reports/corpus-quality-audit.json
```

O relatório registra hashes dos três arquivos, contagens por divisão, distribuição de comprimentos, proporção de caracteres alfabéticos, padrões óbvios de e-mail/URL/telefone, caracteres de substituição/controle, linhas repetidas e possíveis vazamentos entre treino, validação e teste. O relatório não copia texto nem valores de contato.

## Interpretação

- `text_too_short`, baixa proporção alfabética, caracteres de substituição e linhas repetidas são sinais para inspeção, não prova automática de texto inválido.
- `possible_personal_or_link_pattern` é uma triagem heurística; não garante detecção de dados pessoais.
- Duplicatas entre divisões são detectadas após normalização e hash de conteúdo exato; paráfrases e quase duplicatas não são detectadas.
- O script não determina se o conteúdo é bom português brasileiro, natural, factual ou representativo. Isso exige revisão humana de amostras autorizadas.
- O script não verifica licença, não gera allowlist e não autoriza treinamento.

O resultado é sempre `manual_review_required`; não existe pontuação automática que converta os dados em aprovados.
