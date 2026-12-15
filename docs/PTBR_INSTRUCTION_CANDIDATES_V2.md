# Fila de revisão — 33 candidatos originais de instruções pt-BR

**Estado:** pré-auditoria estrutural; aprovação humana pendente.

O arquivo `data/conversations/review_queue/ptbr_instruction_candidates_v2.jsonl` contém 33 diálogos originais escritos para a HARUNEXA, cada um com três turnos de usuário e três respostas do assistente. A distribuição cobre:

- português, gramática, revisão e clareza;
- matemática, porcentagem, proporção e média;
- JavaScript, Python e HTTP;
- raciocínio lógico, dependências e causalidade;
- ciência básica, grandezas e condições físicas;
- incerteza, verificação e desambiguação;
- segurança digital, privacidade e backups;
- interpretação de dados, viés e instruções formatadas.

## Verificações preparadas

O script `scripts/audit_ptbr_instruction_candidates.py` verifica JSONL, campos obrigatórios, alternância dos papéis, conteúdo não vazio, IDs e grupos únicos, URLs HTTPS, caracteres de substituição e padrões simples de e-mail/CPF/telefone. A CI executa o script e exige:

- 33 registros;
- nenhum registro aprovado;
- nenhuma permissão de treinamento;
- nenhum uso comercial;
- nenhuma permissão de distribuição de checkpoint.

O script é uma pré-auditoria técnica. Não prova correção científica, qualidade pedagógica, segurança completa, autoria jurídica nem licença. Não aprova dados automaticamente.

## Evidências e uso de fontes

Os registros com referências incluem URLs para documentação oficial de JavaScript, Python, HTTP, SI/NIST, estatística e segurança. Essas referências servem para revisão factual; os textos de diálogo são novos e não foram copiados dessas páginas. Cada resposta deve ser conferida por um revisor antes de ser aprovada.

## Portões ainda pendentes

1. Revisar uma a uma as 33 conversas: correção, clareza, naturalidade pt-BR, coerência multi-turno e segurança.
2. Corrigir ou rejeitar exemplos com conteúdo incompleto, formulação ambígua, cálculo incorreto ou excesso de generalização.
3. O usuário confirmar que deseja licenciar o lote somente para uso privado interno da HARUNEXA.
4. Só depois registrar autorizações compatíveis com `INTERNAL-PRIVATE-TRAINING`, sem uso comercial e sem distribuição de pesos.
5. Manter o benchmark separado; não transferir perguntas de `data/evaluation/ptbr_capabilities_v2.jsonl` para a fila de treino.

**Resultado atual:** 33 candidatos preparados; 0 aprovados; 0 autorizados para treinamento. Os 11 diálogos anteriores permanecem a única coleção privada aprovada (9 treino/2 validação). A pré-auditoria não altera o estado dos dados.

## Pré-auditoria V2 concluída — 15/12/2026

CI: [49522111703 — sucesso](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49522111703). Suite: 256 testes aprovados. O preaudit encontrou 33 registros, 33 IDs/grupos únicos, 12 categorias, 17 conversas com URLs de referência, zero erros estruturais, zero aprovações de direitos e zero autorizações de treinamento.

Status exato: `STRUCTURAL_PREAUDIT_PASSED_HUMAN_REVIEW_PENDING`. Isso não é revisão factual humana nem autorização jurídica. Cada diálogo ainda precisa de conferência humana de gramática, cálculo, segurança, naturalidade, fidelidade ao pedido e proveniência antes de mudar de status. Nenhuma conversa foi promovida para `approved`.

Deploy do Pages para o commit do lote: [49522111685 — sucesso](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49522111685).
