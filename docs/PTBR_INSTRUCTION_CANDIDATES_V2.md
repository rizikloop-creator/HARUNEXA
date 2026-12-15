# HARUNEXA — 33 candidatos originais de instruções pt-BR

**Estado atual:** autorização de uso interno privado registrada; revisão humana final de qualidade pendente.

O arquivo `data/conversations/review_queue/ptbr_instruction_candidates_v2.jsonl` contém 33 diálogos originais preparados para HARUNEXA. Cada diálogo tem três turnos de usuário e três respostas do assistente. A distribuição abrange 12 categorias: língua, matemática, programação, raciocínio, incerteza, ciências, dados, segurança, instrução, diálogo, planejamento e verificação.

## Pré-revisão individual assistida

Os 33 registros foram lidos individualmente para verificar continuidade básica, clareza em português brasileiro e consistência dos exemplos. Foram corrigidos quatro vínculos de referência desalinhados:
- `ptbr-v2-012`: documentação de JavaScript para declaração de função.
- `ptbr-v2-023`: referência pertinente a calor e transferência térmica.
- `ptbr-v2-024`: referência pertinente a transições de fase e ebulição.
- `ptbr-v2-031`: tutorial oficial de SQL do PostgreSQL.
- `ptbr-v2-032`: removida uma referência a `const` que não tinha relação com a recomendação de projeto.

Os cálculos amostrados e os exemplos aritméticos do lote foram conferidos; isso é uma pré-revisão assistida, não certificação científica ou pedagógica. Os 33 itens ainda exigem conferência humana final de fidelidade, correção, naturalidade, segurança e qualidade.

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

## Portão de qualidade ainda ativo

**Autorização de uso não é aprovação da qualidade.** Todos os 33 registros mantêm:
- `review_status=pending`;
- `reviewer=` vazio;
- `reviewed_at=` vazio;
- `ai_quality_precheck=assisted_pre_review_complete_human_signoff_pending`.

Portanto, **33 têm autorização limitada de uso; 0 estão aprovados na revisão final de qualidade; 0 estão prontos para treinamento agora**. O carregador SFT exige `review_status=approved`, identificação do revisor e data válida, além da autorização. A fila só poderá ser promovida depois da revisão humana por conversa e da atualização auditável desses campos. Não preencher revisor ou aprovação fictícios.

## Benchmark e separação

O benchmark fixo em `data/evaluation/ptbr_capabilities_v2.jsonl` permanece reservado e separado. Não copiar perguntas ou respostas do benchmark para SFT. A divisão futura de treino e validação deve ser feita por `group_id`, sem vazamento de turnos entre partições.

## CI e critérios automáticos

O script `scripts/audit_ptbr_instruction_candidates.py` agora diferencia autorização de uso privado e aprovação de qualidade. A CI exige:
- 33 registros e IDs/grupos únicos;
- 33 permissões internas privadas registradas;
- 0 aprovações humanas de qualidade enquanto não houver revisão;
- 0 registros prontos para treino;
- nenhum uso comercial ou distribuição de checkpoint.

Essa pré-auditoria técnica verifica estrutura, duplicação e padrões simples de PII. Ela não prova ausência completa de dados pessoais, correção factual, qualidade, segurança ou titularidade de direitos.

**Ficha operacional:** `data/conversations/review_queue/ptbr_instruction_candidates_v2_human_review.tsv` contém uma linha por diálogo e campos separados para precisão factual, português, coerência multi-turno, segurança/privacidade, evidências, decisão, revisor e data.

**Próxima ação:** revisão humana final, item a item, mantendo o escopo privado e os bloqueios de comercialização/distribuição. Só depois dividir conversas, congelar hashes e executar SFT experimental.
