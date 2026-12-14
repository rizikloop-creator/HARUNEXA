# Auditoria de versões oficiais — Lei nº 11.340/2006

Este pipeline baixa três páginas institucionais separadas para comparação, sem fazer ingestão no corpus:
- Publicação original identificada pela Câmara dos Deputados.
- Texto atualizado/consolidado da Câmara.
- Cópia institucional de conferência no portal do Senado.

A página de dados da Câmara separa explicitamente "Texto Atualizado" e "Texto - Publicação Original", com referência ao DOU de 08/08/2006, Seção 1, página 1. O Senado separa a publicação original do DOU e a compilação monovigente. Consulte os links oficiais configurados em `data/legislation_versions_lei_11340.json`.

## Execução

```bash
python -m unittest tests.test_audit_legislation_versions -v
python scripts/audit_legislation_versions.py --config data/legislation_versions_lei_11340.json --output-dir reports/lei-11340
```

O script grava HTML de origem e texto extraído como artefatos de execução, além de relatório JSON com SHA-256 bruto e normalizado, tamanho, contagem de marcadores de artigos, caracteres de substituição/controle, padrões simples de mojibake, contagens heurísticas de CPF/CNPJ/e-mail/telefone e grupos de duplicatas exatas.

## Limites importantes

- Hashes diferentes entre HTMLs não significam diferença jurídica; templates e navegação alteram os bytes.
- Hashes de texto normalizado idênticos podem indicar cópias exatas, mas textos diferentes exigem comparação semântica e estrutural.
- A extração HTML é auxiliar; não substitui PDF/edição oficial do DOU nem validação de todos os artigos.
- A varredura de privacidade é heurística e não detecta nomes ou todos os dados pessoais.
- O relatório não aprova RAG, embeddings ou treinamento: todas as permissões permanecem false.
- Não armazenar o texto no corpus até revisão humana de versão, integridade, privacidade e direitos.

## Situação

A amostra continua `pending_manual_version_integrity_privacy_and_rights_review`. A coleta precisa ser executada com sucesso em CI e os artefatos examinados antes de declarar hashes ou contagens como resultados.


## Comparação entre versões

O relatório também inclui comparação par a par do texto extraído normalizado: igualdade exata, similaridade Jaccard de conjuntos de linhas e contagens de linhas exclusivas em cada lado. A similaridade é um indicador de triagem, não uma validação jurídica; diferenças devem ser revisadas em nível de artigo e dispositivo.


## Metadados do Senado e LexML

A coleta LexML usa a página de registro URN e preserva o método de extração no registro. A identificação do Senado é extraída da página institucional da publicação original, que também é coletada como uma das três versões/fontes de comparação. O identificador de norma do Senado é derivado do caminho `/norma/{id}`, enquanto título e data são conferidos no cabeçalho oficial da publicação. Isso evita uma segunda requisição ao endpoint geral de ficha quando o próprio registro da publicação já oferece o vínculo estável da norma.

A extração de texto agora tenta isolar o ato entre o cabeçalho oficial da Lei nº 11.340/2006 e a assinatura de promulgação. O relatório preserva separadamente o hash bruto da página, o hash do texto visível da página e o hash do texto do ato isolado. Comparações de versões e detecção de duplicatas usam o texto isolado, não menus e elementos de navegação. Se o cabeçalho ou a assinatura não forem encontrados, isso fica explicitamente sinalizado para revisão; não há aprovação automática.


## Coleta de PDFs oficiais

A auditoria foi ampliada para baixar dois PDFs oficiais separados:
- Publicação original: edição do Diário Oficial da União de 08/08/2006, hospedada pela Imprensa Nacional. O PDF de origem é a edição oficial, não um PDF recortado da lei; o pipeline guarda o arquivo original e também gera um PDF derivado com as páginas que abrangem o ato, além de texto extraído limitado ao cabeçalho e à assinatura.
- Texto consolidado atual: PDF fornecido pela página oficial da Câmara dos Deputados, separado da publicação original. A própria página distingue o link do texto atualizado do link de publicação original.

O novo script `scripts/audit_legislation_pdfs.py` verifica HTTPS e allowlist de hosts, assinatura PDF, tamanho máximo, leitura estrita com pypdf, número de páginas, SHA-256 do arquivo de origem e do texto isolado, limites do ato, caracteres inválidos e sinais heurísticos de privacidade. As fontes e derivados ficam apenas nos artefatos temporários do Actions, não no corpus.

## Comparação lexical refinada e detector de encoding

A comparação agora registra Jaccard por conjunto de linhas, por conjunto de palavras e por multiconjunto de palavras (preserva frequência dos termos). São medidas de triagem, não equivalência jurídica. O detector de mojibake foi ajustado para não sinalizar acentos portugueses válidos como o Ã de “situação”; testes cobrem acentuação correta e uma sequência corrompida conhecida.

## Estado de decisão

A coleta HTML anterior foi concluída com três páginas oficiais, sem falhas e com extração dos três atos. A coleta de PDFs foi adicionada e precisa passar pela execução atual do workflow antes de seus resultados serem considerados confirmados. Até lá, todas as permissões continuam false. Mesmo após a execução, a classificação permanece pendente de revisão humana do texto original contra o PDF do DOU, do consolidado, da privacidade e dos direitos.


### Ajuste da fonte original do DOU

O endpoint legado de PDF hospedado em `imprensa2.in.gov.br` falhou na resolução DNS no runner do GitHub. Não tratamos essa falha como coleta concluída. A fonte original foi substituída no pipeline pelo visualizador oficial da Imprensa Nacional (`pesquisa.in.gov.br`) para a página 1 do DOU de 08/08/2006, que é a página indicada na ficha da norma. A versão atual consolidada continua obtida como PDF oficial da Câmara. A coleta do DOU por esse visualizador precisa passar no CI; se a página não expuser o texto no HTML bruto, a publicação original continuará pendente até encontrarmos um endpoint oficial estável.


### Resultado da tentativa de capturar a página do DOU

A página de consulta do DOU em `pesquisa.in.gov.br` respondeu sem texto extraível no HTML bruto do runner. Por isso, ela não é usada como fonte de texto neste pipeline. O registro oficial do DOU continua como evidência de proveniência, enquanto a cópia do texto original é obtida da página institucional da Câmara, conferida pela publicação do Senado. O PDF original da edição do DOU não foi obtido: o host legado `imprensa2.in.gov.br` falhou por DNS. O único PDF efetivamente coletado nesta etapa é o PDF oficial do texto consolidado da Câmara. Não declarar que há um PDF original separado enquanto não houver download verificável.


### Verificação cruzada HTML × PDF consolidado

Na execução bem-sucedida de 14/12/2026, o PDF oficial consolidado da Câmara (16 páginas) foi baixado e teve o início e a assinatura do ato localizados. O SHA-256 do PDF de origem é `a16edc730007e87e3a1661f7d3db6d689744d638fa361debdb1fdfe574bc8002`; o SHA-256 do texto isolado é `c2a8bd2586801f7de72e352af95b168ea917f41b7f38a584a2b8a125189e1e54`. O texto extraído do PDF e o texto consolidado HTML não são byte a byte idênticos após normalização, mas tiveram Jaccard de multiconjunto de palavras igual a `1.0`, indicando mesmas ocorrências de tokens apesar de diferenças de quebra/estrutura. Essa métrica não substitui comparação artigo por artigo.

O manifesto persistente de hashes está em `data/LEGISLATION_11340_HASH_MANIFEST.tsv`. A publicação original está representada por HTML oficial da Câmara e cópia de conferência do Senado. O PDF original da edição DOU não foi obtido devido à indisponibilidade DNS do host legado; não o tratamos como baixado. A consulta dinâmica do DOU também não entregou texto extraível no runner. O DOU continua como referência de publicação, não como arquivo binário validado nesta execução.
