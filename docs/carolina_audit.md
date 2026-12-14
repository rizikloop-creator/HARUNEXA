# Auditoria de metadados do Corpus Carolina

A ferramenta scripts/audit_carolina_metadata.py faz triagem documental sem importar o texto.

## Entrada

Um arquivo JSONL local com uma linha por registro e campo meta contendo o XML TEI. O campo text pode estar presente na origem, mas o programa o ignora e nunca o grava no relatório.

Exemplo de uma linha de entrada:

    {"meta":"<TEI xmlns=\"http://www.tei-c.org/ns/1.0\">...</TEI>","text":"conteúdo ignorado pela auditoria"}

## Execução

    python scripts/audit_carolina_metadata.py \
      --input data/carolina-metadata-pub.jsonl \
      --output reports/carolina-pub-rights-audit.json

A ferramenta registra hashes da entrada, índice da linha, título, autoria, URL de origem, disponibilidade, descrição/URL de licença e motivo do estado de revisão. Ela não inclui o texto no relatório, não baixa arquivos, não altera o registro de direitos e nunca define training_allowed ou embedding_allowed como true.

## Interpretação

- candidate_for_human_rights_review: somente um candidato para conferência humana. Não significa autorização.
- hold_license_not_on_current_allowlist: licença ausente, desconhecida ou fora da allowlist atual.
- hold_access_not_confirmed_free: acesso não declarado como livre.
- hold_incomplete_provenance: falta título, autoria ou fonte HTTPS.
- hold_invalid_or_missing_metadata: XML ou campos de licença inadequados.

O validador de direitos continua aceitando somente CC0-1.0 e Public-Domain, com confirmação humana independente da obra/edição, tradução, fonte, licença, permissão para treinamento, revisor e data. Não ampliar a allowlist por detecção automática.

## Limite do fluxo atual

Este script não é um carregador do Hugging Face. A origem deve ser exportada para JSONL por um método compatível com a versão fixada do Corpus Carolina. O cartão atualmente indica v2.0.1 e informa que o dataset usa um script de carregamento antigo que não é compatível com o visualizador atual do Hugging Face. Antes de obter os metadados, fixar a revisão e validar o método de carga; começar apenas com a taxonomia pequena, nunca com a coleção inteira. Ver data/CAROLINA_SOURCE_REVIEW.md.

**Nenhum documento está aprovado para treino por executar esta auditoria.**
