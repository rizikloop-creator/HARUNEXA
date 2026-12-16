# Comparação BACH AI → HARUNEXA

Data: 15/12/2026. Escopo: reaproveitamento seletivo, sem transplantar o cérebro antigo.

## Conclusão técnica
A BACH contém módulos JavaScript de regras, classificação, busca, segurança, personalidade e ferramentas. A HARUNEXA possui um caminho separado para um Transformer causal próprio, com tokenizer, treinamento, checkpoints, serviço de inferência e gates de qualidade. Os módulos BACH não são intercambiáveis com os pesos da HARUNEXA e não devem ser tratados como treinamento neural.

## Matriz de compatibilidade
| Área BACH | Equivalente HARUNEXA | Decisão |
|---|---|---|
| Personalidade/estilo (personality.js, fusao_estilo.js) | src/core/orchestrator.js | Reaproveitar princípios de tom; perfil allowlisted implementado em interaction_profile.js. |
| Planejamento (planning.js) | src/core/planner.js | Não copiar: HARUNEXA já persiste planos e valida a ordem das etapas. |
| Memória (memoria_contextual.js, historico.js) | src/core/memory.js e sessões em src/app.js | Não copiar: já há memória explícita, busca e exclusão. |
| Pesquisa/RAG (rag.js, conhecimento.js, buscador_100_sites.js) | src/core/knowledge.js | Não copiar o índice BACH; HARUNEXA exige proveniência, licença e aprovação documental. |
| Raciocínio (raciocinio_ia.js, intelligence.js) | orquestrador + Transformer | Não usar heurísticas como substituto do modelo. |
| Segurança (security.js, autoguard.js, executor_sandbox.js) | gates do serviço, validação e CI | Reaproveitar padrões somente após revisão; não importar execução dinâmica nem auto-reparo de código. |
| Ciências, finanças, educação, jogos e utilidades | Adaptadores ainda incompletos | Futuras ferramentas isoladas, tipadas e testadas; confirmação para efeitos externos. |
| Percepção/áudio/vídeo | Sem pipeline de produto validado | Não declarar pronto; exige modelos, dados e testes próprios. |

## Implementação desta integração
- Criado src/core/interaction_profile.js com três perfis allowlisted: balanced, direct e detailed.
- O orquestrador injeta as orientações selecionadas no prompt de sistema enviado ao motor próprio.
- O padrão é balanced; perfil desconhecido retorna ao padrão.
- O modo compacto permanece inalterado.
- Adicionados testes unitários para allowlist, integração com prompt e modo compacto.
- Nenhum peso, tokenizer, checkpoint, corpus, manifesto de direitos ou configuração de treinamento foi alterado.

## Não importar da BACH
- Classificador MLP 384→64→12 como se fosse o modelo generativo.
- Dados, pesos ou checkpoints sem proveniência e compatibilidade formal.
- Piadas acionadas por regras como substituto da personalidade aprendida pelo modelo.
- Auto-reparo que modifique código ou execute comandos sem revisão/consentimento.
- Índices RAG sem os controles de direitos e aprovação da HARUNEXA.

## Portas antes do merge
1. npm test deve passar integralmente.
2. Verificar que compact mantém o prompt mínimo.
3. Executar teste de integração do orquestrador com motor simulado.
4. Confirmar que geração continua bloqueada até quality_status=conversation_validated e experimental=false.
5. Comparar perfis em benchmark separado; não alegar ganho de inteligência sem avaliação cega.
6. Manter todos os gates de autorização de dados e treinamento.

## Limitação
Perfis de estilo alteram instruções de conversa, não os pesos do Transformer e não corrigem baixa capacidade linguística. A evolução do modelo continua dependendo de dados autorizados, treinamento, contexto, avaliação e integração real de checkpoint aprovado.
