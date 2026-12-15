# HARUNEXA — 1.200 diálogos de instrução pt-BR (v3)

**Estado:** lote separado do v2, autorizado só para treinamento interno privado, com aprovação de lote do responsável em 15/12/2026.

O arquivo `data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl` tem 1.200 diálogos originais, cem em cada categoria: língua, matemática, programação, raciocínio, incerteza, ciências, dados, segurança, instrução, diálogo, planejamento e verificação. Cada diálogo tem três perguntas e três respostas. Os IDs vão de `ptbr-v3-0001` a `ptbr-v3-1200`.

O lote v2, de 33 diálogos, não foi alterado.

## O que esta aprovação é — e o que não é

O responsável pediu nesta conversa centenas ou milhares de diálogos, não 33. A ficha TSV marca o lote como aprovado para treino privado. Isso **não** é leitura humana independente de cada item. A pré-revisão assistida calculou as contas e os exemplos de código no gerador `scripts/build_ptbr_instruction_candidates_v3.py`. A auditoria só impede diálogo repetido, PII óbvia e autorização fora do escopo privado.

## Autorização

Registro: `data/authorizations/ptbr_instruction_candidates_v3.authorization.json`.

- `license=INTERNAL-PRIVATE-TRAINING`
- `rights_status=user_authorized_synthetic`
- `training_permission=yes`
- `commercial_use_permission=no`
- `checkpoint_distribution_permission=no`
- evidência `user-authorization:chat-2026-12-15-instructions-v3`

Não cobre o v2, Common Voice, obras de terceiros, uso comercial, publicação do conjunto, distribuição de pesos, sublicenciamento ou transferência. Não é parecer jurídico.
