# HARUNEXA — auditoria local de amostras de PDF

## Finalidade

O utilitário \`scripts/audit_pdf_samples.py\` inspeciona um PDF que já existe no ambiente local e produz um relatório JSON para revisão humana. Ele não faz requisições de rede, não baixa arquivos, não altera o PDF e não inclui texto no corpus nem no treinamento.

A ferramenta exige \`pypdf\`, disponível em \`requirements-data.txt\`.

## Uso básico

Seleciona até nove páginas distribuídas do início ao fim e imprime o relatório no terminal:

    pip install -r requirements-data.txt
    python scripts/audit_pdf_samples.py --pdf caminho/para/arquivo.pdf

Para guardar o relatório fora da pasta do corpus:

    python scripts/audit_pdf_samples.py --pdf caminho/para/arquivo.pdf --output relatorios/auditoria-pdf.json

Para escolher páginas específicas, use números de página começando em 1:

    python scripts/audit_pdf_samples.py --pdf caminho/para/arquivo.pdf --pages 1,20,200,419

Para ampliar o trecho de cada página amostrada:

    python scripts/audit_pdf_samples.py --pdf caminho/para/arquivo.pdf --sample-count 12 --snippet-chars 700

## O que o relatório contém

- Nome, caminho e tamanho do PDF local.
- Total de páginas, caracteres extraídos, páginas vazias e páginas duplicadas.
- Índice base zero e número de página base um.
- Quantidade de caracteres e avisos por página.
- Trechos somente das páginas selecionadas, com indicação de truncamento.
- Indicadores de falha de extração, página vazia, texto muito curto ou caractere de substituição.
- Campos explícitos \`network_accessed=false\`, \`corpus_modified=false\` e \`requires_human_sample_review=true\`.

Os índices base zero são incluídos para facilitar integração futura com ferramentas; para a revisão manual, use \`page_number_one_based\`.

## Limites

Um PDF com páginas vazias pode ser digitalização sem camada textual, ou pode ter problemas de extração. A ferramenta não faz OCR e não certifica fidelidade, direitos autorais, licença, privacidade ou permissão para treinamento. O conteúdo dos trechos pode conter material protegido ou dados pessoais: mantenha os relatórios privados e revise-os antes de compartilhar.

A saída é apenas um auxílio de inspeção. Não altera o estado de aprovação em \`data/rights_registry.tsv\`, não cria autorização e não libera download. A aprovação de cada edição continua sendo uma decisão humana separada.
