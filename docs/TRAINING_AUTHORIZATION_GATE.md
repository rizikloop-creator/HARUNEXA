# HARUNEXA — bloqueio de autorização do treinamento e dos tokenizadores

**Estado:** o pré-treinamento já exige autorização documental. Este complemento aplica a mesma regra aos utilitários que aprendem merges ou ajustam vocabulário de tokenizador. Corpus externo sem revisão documental individual continua bloqueado.

## Regra de execução

Todo comando `training.train` exige `--manifest`. Os comandos `training.diagnose_tokenizer` e `training.tokenizer_compare` também exigem `--manifest` antes de carregar textos ou ajustar merges. Um tokenizer aprendido a partir de corpus é um artefato derivado e não deve ser construído com documentos pendentes. Antes de carregar o tokenizer ou criar o modelo, `training.authorization`:

1. exige que os arquivos de treino e validação estejam dentro da pasta do manifesto;
2. confere SHA-256, tamanho e quantidade de documentos;
3. exige uma das duas origens explicitamente aceitas abaixo;
4. em corpus externo, cruza cada `document_id` com a revisão individual e confere origem, licença e evidência.

## Origens aceitas

### Corpus externo revisado

O manifesto deve conter `rights_decision: APPROVED_BY_DOCUMENT_REVIEW`, lista de arquivos aprovados e ficha de revisão para cada documento utilizado. Cada ficha precisa registrar direitos verificados da obra e da tradução, licença admitida, permissão explícita para treinamento, uso comercial e distribuição do checkpoint, evidências HTTPS, atribuição, decisão, data, revisor e justificativa. Os metadados de cada linha JSONL precisam corresponder exatamente à ficha.

O importador `scripts/import_hf_books.py` cria esse manifesto somente após validar o registro documental. Os hashes dos três arquivos JSONL são gravados para impedir que o conteúdo seja alterado depois da revisão.

### Smoke test sintético interno

A única exceção sem registro externo é `corpus_type: internal_synthetic_smoke`, com `third_party_sources: []` e `not_a_legal_approval: true`. Cada linha também precisa estar identificada como texto sintético interno. Isso permite testar o código de treinamento sem usar obras externas; não aprova nenhum outro corpus nem demonstra capacidade geral.

## Bloqueios explícitos

- O manifesto do corpus Machado permanece `PENDING_INDEPENDENT_HUMAN_REVIEW`; portanto, o gate recusa seu uso no treinamento.
- Os workflows de treinamento Machado BPE-1024 e BPE-2048 foram desativados. Não baixam, preparam nem treinam o corpus enquanto a revisão individual não estiver concluída.
- O workflow `tokenizer-diagnostics.yml` permanece desativado; ele não pode baixar Machado nem ajustar vocabulário enquanto não existir um manifesto aprovado. Os CLIs de comparação/diagnóstico exigem e validam o manifesto, incluindo hashes e aprovação por documento.
- `scripts/prepare_dataset.py` faz higiene técnica e deduplicação, mas não concede direitos. Seu manifesto, sozinho, não autoriza treinamento.
- Nenhum registro `HOLD`, pendente, incompleto, sem evidência ou com permissões ausentes pode entrar no treinamento.

## Limite da automação

O gate verifica integridade, proveniência registrada e presença das decisões humanas exigidas. Ele não determina por conta própria se uma conclusão jurídica humana está correta. A revisão independente continua obrigatória. Uma aprovação para treinar também não deve ser confundida com aprovação para publicar ou distribuir o checkpoint fora das permissões registradas.

## Testes

```bash
python -m unittest tests.test_training_authorization -v
python -m unittest discover -s tests -v
```


## Integração no treinador e isolamento dos splits — 15/12/2026

O comando `python -m training.train` agora exige `--manifest`. O gate é executado antes de carregar tokenizer/modelo ou iniciar otimização. A validação compara SHA-256, bytes, contagem de documentos, diretório de origem, proveniência individual e identificadores. Também rejeita `document_id` repetido ou texto normalizado idêntico entre treino, validação e, quando fornecido, teste. O workflow de smoke passa o manifesto e o teste reservado explicitamente. A autorização sintética continua marcada como exceção técnica interna e nunca como aprovação legal de corpus externo.


## Complemento — diagnóstico de tokenizadores

Os comandos abaixo também produzem artefatos derivados do texto e, por isso, não são exceção ao gate:

```bash
python -m training.diagnose_tokenizer --train data/processed/train.jsonl --valid data/processed/validation.jsonl --test data/processed/test.jsonl --manifest data/processed/import_manifest.json --output outputs/tokenizer-diagnostics.json
python -m training.tokenizer_compare --train data/processed/train.jsonl --valid data/processed/validation.jsonl --test data/processed/test.jsonl --manifest data/processed/import_manifest.json --output outputs/tokenizer-comparison.json
```

O manifesto precisa referenciar exatamente os arquivos usados e demonstrar a autorização correspondente. O antigo workflow Machado permanece bloqueado até existir revisão documental individual adequada.
