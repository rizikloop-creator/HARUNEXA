# HARUNEXA — importação controlada do piloto BBM/USP

## Situação atual

Os três itens foram conferidos no catálogo institucional da Biblioteca Brasiliana Guita e José Mindlin (USP), e as capas dos PDFs foram comparadas visualmente com os títulos esperados. Isso é uma triagem inicial, não uma revisão editorial integral nem aprovação jurídica do arquivo.

| Obra | PDF no catálogo | Páginas do PDF | Tamanho listado |
|---|---|---:|---:|
| Dom Casmurro | 002038_COMPLETO.pdf | 419 | 9,13 MB |
| Memórias póstumas de Brás Cubas | 002078_COMPLETO.pdf | 405 | 7,53 MB |
| Quincas Borba | 002113_COMPLETO.pdf | 448 | 9,36 MB |

A extração textual visível do PDF de Dom Casmurro contém uma frase antiga de reserva de direitos na parte inicial. Ela não foi tratada como prova conclusiva de titularidade atual, mas exige que a pessoa revisora confira o contexto da folha. Os registros também exibem uma advertência geral de que os itens são protegidos por direitos autorais salvo indicação em contrário; o campo específico de direitos dos três itens está marcado como domínio público.

A busca textual por “prefácio” e “introdução” não encontrou ocorrências nos três PDFs. Isso não prova ausência de material editorial: a busca pode falhar em páginas escaneadas ou por problemas de reconhecimento de texto. A revisão integral da edição e dos elementos editoriais ainda é necessária.

## Gate de importação

O script scripts/import_bbm_pilot.py foi criado para aceitar apenas os três arquivos exatos e apenas quando houver uma linha completa, aprovada e coerente em data/rights_registry.tsv.

O gate confere novamente:
- nome exato do arquivo PDF;
- título, autor e ano da edição;
- URL exata do PDF no domínio digital.bbm.usp.br;
- URL do registro institucional como evidência;
- direitos da obra verificados como domínio público;
- tradução marcada como não aplicável;
- licença Public-Domain;
- permissão expressa para treinamento e decisão humana de aprovação.

A shortlist por si só não autoriza download. Uma linha em outro arquivo, uma licença genérica, o campo de catálogo isolado ou uma aprovação para outra edição não satisfazem o gate.

## Comandos

Primeiro, executar o modo de simulação, que não baixa nada:

    python scripts/import_bbm_pilot.py --candidates data/corpus_pilot_candidates.tsv --registry data/rights_registry.tsv

Somente depois da revisão individual e do preenchimento humano de todas as colunas obrigatórias da linha correspondente:

    pip install -r requirements-data.txt

    python scripts/import_bbm_pilot.py --candidates data/corpus_pilot_candidates.tsv --registry data/rights_registry.tsv --download

O modo de download tem limite de 20 MiB por PDF, exige HTTPS e bloqueia redirecionamento para outro domínio. Os originais são preservados com SHA-256; o texto extraído e o manifesto registram a origem, a revisão de direitos, número de páginas e páginas com texto extraível.

Se o PDF não tiver camada de texto legível, o script interrompe a extração. Não executa OCR automaticamente. Não faz treino, fine-tuning, RAG, embeddings ou publicação de conteúdo. A extração é apenas uma etapa de preparação sujeita à inspeção humana.

## Estado de aprovação

No commit inicial deste fluxo, os três documentos continuam pending_human_review, not_downloaded e not_authorized. Nenhuma linha foi inserida automaticamente no registro de direitos e nenhum arquivo foi baixado.

## Diagnóstico da qualidade da extração

A extração agora gera métricas por documento: cobertura de páginas com texto, páginas vazias, caracteres totais, média de caracteres por página, caracteres de substituição, caracteres de controle inesperados e páginas duplicadas. Alertas indicam baixa cobertura, extração possivelmente incompleta ou problemas de codificação.

Esses indicadores são triagem automática, não uma certificação de fidelidade. Mesmo quando nenhum alerta é emitido, o manifesto marca requires_human_sample_review=true. Uma pessoa ainda precisa comparar amostras do texto extraído com as páginas correspondentes do PDF, incluindo início, meio, fim e páginas com tabelas, notas ou elementos especiais.


## Revisão por amostragem local

Depois de obter um PDF por um processo autorizado, use também o utilitário independente scripts/audit_pdf_samples.py para inspecionar páginas amostradas. Ele não baixa o documento e não altera o registro de direitos nem o corpus.

Exemplo para relatório com nove páginas distribuídas:

    python scripts/audit_pdf_samples.py --pdf caminho/arquivo.pdf --sample-count 9 --output relatorios/dom-casmurro.json

O guia completo está em [PDF_SAMPLE_AUDIT.md](PDF_SAMPLE_AUDIT.md). A saída serve como triagem técnica e não substitui a revisão humana da edição, dos elementos editoriais, dos direitos ou da fidelidade do texto.


## Revisão humana obrigatória antes da aprovação

Antes de preencher data/rights_registry.tsv, consulte o [pacote de revisão humana](BBM_PILOT_REVIEW_PACK.md) e a ficha individual da edição: [Dom Casmurro](BBM_REVIEW_DOM_CASMURRO.md), [Memórias póstumas de Brás Cubas](BBM_REVIEW_MEMORIAS_POSTUMAS.md) ou [Quincas Borba](BBM_REVIEW_QUINCAS_BORBA.md). As fichas registram diferenças entre paginação catalogada e páginas PDF, conferência da identidade do exemplar e revisão separada de prefácios, notas, ilustrações e outros elementos editoriais. Todos os estados permanecem pendentes até uma decisão humana documentada. O catálogo marcar “Domínio Público” não preenche nem substitui essa decisão.
