# HARUNEXA — 33 candidatos originais de instruções pt-BR

**Estado atual:** 33 diálogos com autorização de uso interno privado e aprovação humana registrada pelo responsável do projeto em 15/12/2026.

O arquivo `data/conversations/review_queue/ptbr_instruction_candidates_v2.jsonl` contém 33 diálogos originais preparados para HARUNEXA. Cada diálogo tem três turnos de usuário e três respostas do assistente. A distribuição abrange 12 categorias: língua, matemática, programação, raciocínio, incerteza, ciências, dados, segurança, instrução, diálogo, planejamento e verificação.

## Pré-revisão individual assistida

Os 33 registros foram lidos individualmente para verificar continuidade básica, clareza em português brasileiro e consistência dos exemplos. Foram corrigidos quatro vínculos de referência desalinhados:
- `ptbr-v2-012`: documentação de JavaScript para declaração de função.
- `ptbr-v2-023`: referência pertinente a calor e transferência térmica.
- `ptbr-v2-024`: referência pertinente a transições de fase e ebulição.
- `ptbr-v2-031`: tutorial oficial de SQL do PostgreSQL.
- `ptbr-v2-032`: removida uma referência a `const` que não tinha relação com a recomendação de projeto.

Os cálculos amostrados e os exemplos aritméticos do lote foram conferidos. Em 15/12/2026, o responsável confirmou a revisão humana dos 33 itens, registrada na ficha TSV. Isso não representa revisão independente, certificação científica/pedagógica nem auditoria jurídica externa.

## Autorização registrada — 15/12/2026

O responsável do projeto confirmou explicitamente nesta conversa que os 33 diálogos podem ser usados **somente para treinamento interno privado da HARUNEXA**.

Registro estruturado: `data/authorizations/ptbr_instruction_candidates_v2.authorization.json`.

A autorização foi gravada nos 33 registros com:
- `license=INTERNAL-PRIVATE-TRAINING`;
- `rights_status=user_authorized_synthetic`;
- `training_permission=yes`;
- `commercial_use_permission=no`;
- `checkpoint_distribution_permission=no`;
- evidência `user-authorization:chat-2026-12-15`.

Ela não permite uso comercial, publicação do conjunto, distribuição dos pesos derivados, sublicenciamento ou transferência. Também não cobre os 18 diálogos da fila anterior, Common Voice ou qualquer obra/corpus de terceiros.

## Portão de qualidade — aprovação registrada

Os 33 registros têm `review_status=approved`, `reviewer=project_owner_confirmed`, `reviewed_at=2026-12-15` e `ai_quality_precheck=assisted_pre_review_and_human_review_approved`. A ficha TSV registra aprovação e os cinco critérios como `pass` para cada ID. A aprovação é a confirmação do responsável nesta conversa; não deve ser descrita como revisão independente.

A aprovação de qualidade não amplia a autorização de direitos: o lote continua restrito ao treinamento interno privado, sem uso comercial, publicação do conjunto, distribuição de checkpoints/pesos, sublicenciamento ou transferência. O status de auditoria indica elegibilidade deste lote para as próximas verificações de SFT, não que o treinamento já ocorreu ou que o modelo foi aprovado.

## Benchmark e separação

O benchmark fixo em `data/evaluation/ptbr_capabilities_v2.jsonl` permanece reservado e separado. Não copiar perguntas ou respostas do benchmark para SFT. A divisão futura de treino e validação deve ser feita por `group_id`, sem vazamento de turnos entre partições.

## CI e critérios automáticos

O script `scripts/audit_ptbr_instruction_candidates.py` agora diferencia autorização de uso privado e aprovação de qualidade. A CI exige:
- 33 registros e IDs/grupos únicos;
- 33 permissões internas privadas registradas;
- 33 aprovações humanas registradas pelo responsável do projeto;
- 33 registros elegíveis para as próximas verificações de SFT;
- nenhum uso comercial ou distribuição de checkpoint.

Essa pré-auditoria técnica verifica estrutura, duplicação e padrões simples de PII. Ela não prova ausência completa de dados pessoais, correção factual, qualidade, segurança ou titularidade de direitos.

**Ficha operacional:** `data/conversations/review_queue/ptbr_instruction_candidates_v2_human_review.tsv` contém uma linha por diálogo e campos separados para precisão factual, português, coerência multi-turno, segurança/privacidade, evidências, decisão, revisor e data.

**Próxima ação:** validar a divisão por `group_id`, conferir hashes e executar o pré-voo do SFT sem iniciar treinamento até todos os testes passarem.
