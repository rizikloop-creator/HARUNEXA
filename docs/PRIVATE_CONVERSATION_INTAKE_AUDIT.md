# Auditoria de entrada conversacional privada

O corpus conversacional real deve permanecer em armazenamento privado e **não deve ser versionado neste repositório público**. O CI deste projeto verifica essa separação.

O script `scripts/audit_private_conversation_intake.py` lê um JSONL privado, valida metadados e hashes, executa a auditoria de diversidade já existente em `training.sft_source_audit` e constrói os componentes de vazamento com `training.prepare_sft_splits.build_leakage_components`.

Exemplo de execução em ambiente privado:

```bash
python scripts/audit_private_conversation_intake.py \
  --input /caminho/privado/harunexa_ptbr_candidates.jsonl \
  --output /caminho/privado/audit_report.json
```

O relatório contém apenas contagens, hashes e motivos de bloqueio; não publica perguntas nem respostas.

## Regras

- `origin`, `authorship`, `task` e `structure` precisam refletir famílias reais. Não crie IDs para simular independência.
- Exemplos sem revisão humana permanecem com `review_status=pending_human_review` e `training_permission=pending_human_review`.
- Conteúdo sintético autorizado para uso interno privado não recebe autorização comercial nem permissão para distribuir checkpoints.
- O script não cria splits e não inicia SFT. Uma auditoria bloqueada é um resultado válido e retorna código de processo zero; a decisão de prontidão está no relatório.
- Mesmo um relatório sem bloqueios de entrada não substitui a criação dos três splits, a avaliação conversacional independente ou a autorização de promoção.

Os testes públicos usam apenas fixtures sintéticas criadas dentro dos testes. O corpus real continua privado.
