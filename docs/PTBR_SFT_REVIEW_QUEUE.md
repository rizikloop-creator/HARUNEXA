# HARUNEXA — fila de revisão de diálogos pt-BR

O arquivo `data/conversations/review_queue/ptbr_multiturn_candidates_v1.jsonl` contém 18 rascunhos originais de diálogos multi-turno criados para revisão em português brasileiro.

**Eles não são dados de treino aprovados.**

Cada registro está deliberadamente marcado com:
- `license=PENDING_REVIEW`
- `rights_status=pending`
- `review_status=pending`
- `training_permission=pending`
- `commercial_use_permission=no`
- `checkpoint_distribution_permission=no`

O SFT atual rejeita esses registros. Não mover para `approved_private`, não alterar o estado para `approved` e não preencher um revisor fictício. Um revisor humano precisa verificar correção factual, naturalidade, clareza, coerência entre turnos, segurança, se a resposta atende exatamente ao pedido e se não existe duplicação com dados de avaliação.

## Checklist por conversa

1. Conferir se cada turno de usuário tem uma resposta adequada e se a resposta não inventa detalhes.
2. Checar cálculo, código, explicações técnicas e recomendações de segurança.
3. Conferir português brasileiro natural, concordância, pontuação e consistência dos termos.
4. Confirmar que a conversa não contém dados pessoais, detalhes privados, conteúdo copiado de terceiros ou material sem origem conhecida.
5. Reescrever ou rejeitar qualquer resposta que apresente ambiguidade, excesso de confiança ou erro.
6. Registrar revisor, data, evidência de autoria/licença e permissões específicas para treino interno, uso comercial e distribuição do checkpoint.

A autorização anterior de 9 diálogos de treino e 2 de validação continua limitada ao uso privado interno. Ela não aprova automaticamente estes 18 rascunhos adicionais e não autoriza distribuição dos pesos.

## Separação de conjuntos

O benchmark fixo de 30 tarefas em `data/evaluation/ptbr_capabilities_v2.jsonl` permanece reservado. Não copiar perguntas nem respostas dele para esta fila. Dividir futuras conversas por `group_id` antes de criar treino, validação e teste, para que turnos da mesma conversa nunca apareçam em divisões diferentes.

## Estado atual

- 18 diálogos candidatos.
- 15 categorias temáticas.
- 0 aprovados nesta fila.
- 0 autorizados para treinamento.

## Nova fila V2 — 15/12/2026

Foi preparado um segundo conjunto com 33 diálogos originais em pt-BR: `data/conversations/review_queue/ptbr_instruction_candidates_v2.jsonl`. Cobre língua, matemática, programação, lógica, ciências, dados, segurança, incerteza, instruções e planejamento.

A pré-auditoria estrutural está em `scripts/audit_ptbr_instruction_candidates.py` e tem testes próprios. Ela confere papéis, campos, IDs/grupos, URLs HTTPS e padrões simples de PII; não aprova verdade, qualidade pedagógica, direitos nem segurança completa. Todos os registros continuam `PENDING_REVIEW`, sem treinamento, uso comercial ou distribuição de pesos autorizados.

Documento de revisão: `docs/PTBR_INSTRUCTION_CANDIDATES_V2.md`. Não incorporar ao SFT até revisão linha a linha e autorização explícita do usuário para o escopo de uso.
