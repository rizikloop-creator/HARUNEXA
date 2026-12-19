# Auditoria e quarentena de dados BACH para HARUNEXA — 16/12/2026

## Resultado da auditoria da BACH

Repositório auditado: https://github.com/rizikshelby-spec/RIZIK-IA

Arquivos relevantes e hashes Git:
- `corpus_conversas/conversas.jsonl`: 232 conversas de um turno; blob SHA `63606bea764165039031f1b3ac873f6671ad8ad5`.
- `corpus_conversas/candidatos-revisao.jsonl`: 30 candidatos explicitamente marcados `pending_human`; blob SHA `3d184903613ddcfb6be6767f68c14ba77e40f6fd`.
- `corpus_conversas/fontes.json`: fonte `BACH-ORIGINAL-001`, licença declarada `AI-Generated-Original`, autorização para treino experimental registrada, uso comercial bloqueado e revisão jurídica pendente; blob SHA `e947552c95c62977444fd921eb25feba1d5d4f80`.
- `dataset_neural.json`: 282 pares texto/rótulo para classificador de intenção; não é corpus de respostas de assistente.
- `dataset_holdout.json`: holdout do classificador de intenção; não misturar com o corpus generativo.
- `relatorio_treinamento.json`: rede MLP de intenção 384→64→12, 282 exemplos de treino, 72 de validação e 72 de teste, acurácia reportada de 0,8333 em validação e teste. É uma tarefa de classificação, não uma avaliação de geração conversacional.
- `artifacts/bach-core/manifest.json`: modelo decoder BPE-1024, contexto 256, 4 camadas, largura 128, 4 cabeças, 957.184 parâmetros. Não copiar pesos para o candidato HARUNEXA BPE-2048/contexto 220: tokenizador e configurações não coincidem, e a compatibilidade tensorial/semântica não foi demonstrada.

## Decisão de transferência

A BACH será usada como fonte de conhecimento de engenharia e de candidatos de dados, mas **não será copiada integralmente nem tratada como um modelo neural intercambiável**.

### Pode ser reaproveitado depois de revisão
- Exemplos originais de conversação em `corpus_conversas/conversas.jsonl`, apenas como candidatos experimentais.
- Os 30 itens de `candidatos-revisao.jsonl`, mantendo o estado pendente até revisão humana individual.
- Taxonomia de tarefas, casos de teste e ideias de diálogo de módulos como `raciocinio_ia.js`, `gerenciador_dialogo.js`, `resolvedor_contexto.js` e `memoria_contextual.js`, após adaptação e testes próprios.
- Padrões úteis de continuidade: resolver respostas curtas usando o estado atual, manter assunto e opções, detectar mudança de assunto, recuperar o histórico relevante e evitar repetir perguntas.

### Não deve ser importado como dado de SFT
- `dataset_neural.json` e `dataset_holdout.json`: são exemplos de classificação de intenção, não pares de resposta.
- Textos fixos de módulos JavaScript e respostas heurísticas sem revisão factual, de segurança e de duplicação.
- Conversas privadas, memória do usuário, credenciais ou histórico pessoal.
- Checkpoints/ONNX da BACH como substitutos dos pesos HARUNEXA.

## Quarentena, não promoção

O importador `training/import_bach_quarantine.py` aceita o formato `user/assistant/source_id` e gera um JSONL de quarentena. Não gera splits, não marca exemplos como aprovados e não escreve os textos no repositório público.

Exemplo, executado em ambiente privado com os arquivos obtidos do repositório BACH:

```bash
python -m training.import_bach_quarantine \
  --data /private/BACH/corpus_conversas/conversas.jsonl \
  --manifest /private/BACH/corpus_conversas/fontes.json \
  --output /private/HARUNEXA/review/bach-v4-quarantine.jsonl \
  --report /private/HARUNEXA/review/bach-v4-quarantine-report.json
```

O relatório esperado é `QUARANTINE_CREATED_NOT_TRAINABLE`. Os campos permanecem:
- `review_status=pending_human`
- `quality_status=not_reviewed`
- `rights_status=pending_legal_review`
- `training_eligible=false`
- `commercial_eligible=false`
- `family_classification_status=pending_human`
- `split=null`

O arquivo de quarentena não pode ser passado ao treinador.

## Construção do V4 de verdade

O V4 será uma coleção de demonstrações de resposta originais, com variedade real:
1. Pergunta simples e resposta direta.
2. Explicação causal e distinção entre conceitos.
3. Raciocínio matemático com resultado verificável.
4. Problemas multi-etapas com restrições e plano.
5. Depuração com hipótese, teste e correção.
6. Respostas que reconhecem incerteza e pedem esclarecimento quando necessário.
7. Conversas multi-turno: referência pronominal, resposta curta, correção do usuário, mudança e retorno de assunto.
8. Memória contextual: lembrar somente fatos fornecidos, aplicar contexto pertinente e não inventar lembranças.
9. Uso de ferramentas: escolher ferramenta, validar entrada, interpretar resultado e comunicar falha.
10. Segurança: recusar ações perigosas e proteger dados privados.
11. Escrita, resumo, tradução e transformação de formato.
12. Ciência, tecnologia, educação e conhecimento cotidiano com revisão factual.

Cada diálogo precisa de IDs de família estáveis para origem, autoria, tarefa e estrutura. A divisão por família acontece antes de qualquer split. O V3 de 1.200 diálogos continua bloqueado. O benchmark independente permanece congelado e fora do treino.

## Portões antes do SFT

- Revisão humana individual de todas as respostas, com revisor e justificativa.
- Revisão de direitos no registro oficial; o manifesto BACH atual ainda marca `legal_reviewed=false` e uso comercial proibido.
- Verificação de duplicatas exatas e semânticas, vazamento entre famílias, PII e segredos.
- Teste de cobertura e janelas, preservando 100% das respostas; zero truncamento silencioso.
- Divisão independente treino/validação/teste, agrupada por famílias.
- SFT experimental em novo diretório e novo checkpoint, preservando a base.
- Comparação base vs. SFT no benchmark congelado, com avaliação humana cega.

## Limites de capacidade

O conjunto BACH encontrado tem 232 conversas de um turno e 30 candidatos pendentes. É um ponto de partida pequeno, não volume suficiente para ensinar um assistente geral. O material de engenharia BACH ajuda a desenhar tarefas e avaliações; não deve ser confundido com inteligência neural já treinada.
