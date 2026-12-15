# Expansão da biblioteca de conhecimento — HARUNEXA

**Registro:** 15/12/2026  
**Objetivo permanente:** expandir a biblioteca em profundidade e variedade, sem perder rastreabilidade, qualidade, segurança ou direitos. O cérebro central continua sendo o modelo causal próprio da HARUNEXA. Catálogos, RAG, fontes estruturadas e módulos de percepção são apoio ao cérebro, não substitutos nem geradores externos.

## 1. Princípio de aquisição

A biblioteca deve crescer por coleções pequenas, diversas e verificáveis, não por downloads indiscriminados. Para cada lote, registrar origem, versão, data, hash, idioma, licença, URL da evidência, permissões e exclusões. Diferenciar sempre:

- **Metadados de descoberta:** ajudam a encontrar documentos e mapear fontes; não são o texto integral da obra.
- **Conhecimento estruturado:** entidades e relações com identificadores e referências, como grafos de dados.
- **Texto integral:** depende dos direitos da edição, tradução, versão e licença exatos.
- **Áudio/vídeo/imagens:** precisam de uma autorização e pipeline próprios; não devem ser misturados no corpus textual principal.

Nenhum item entra em treino, ajuste de tokenizer, embeddings ou RAG automaticamente por estar acessível na internet. O gate de autorização por documento continua obrigatório.

## 2. Fontes pesquisadas e decisão inicial

| Fonte | O que pode acrescentar | Licença/condição observada | Decisão HARUNEXA |
|---|---|---|---|
| OpenAlex | Índice de artigos, livros, teses, autores, instituições, tópicos e citações | Metadados OpenAlex CC0; o PDF/texto integral mantém os direitos originais. A licença é atributo da localização/cópia, pode estar ausente ou variar. | **Baixar metadados CC0 apenas** para descoberta. Não baixar abstracts/PDFs nem liberar conteúdo integral por este catálogo. |
| Wikidata | Grafo de entidades, relações, datas, lugares e identificadores; pode sustentar RAG estruturado com referências | Dados estruturados sob CC0. Texto de outras páginas Wikimedia não é coberto por essa licença CC0. | **Candidato prioritário para um pequeno grafo de conhecimento**, preservando referências, qualificadores e proveniência. |
| Wikimedia/Wikisource/Wikipédia | História, cultura, biografias, obras e enciclopédia em português | Texto contribuído sob CC BY-SA 4.0/GFDL, salvo obra identificada como domínio público ou outra licença aplicável. | **HOLD para ingestão textual** até definir atribuição, compartilhamento pela mesma licença e impacto nos pesos/derivados. Não confundir Wikidata CC0 com os artigos. |
| SciELO Brasil | Literatura científica brasileira em medicina, saúde, ciências humanas, exatas e sociais | SciELO diz que CC BY é padrão para artigos desde 2015; periódicos anteriores podem manter licenças originais. | **Candidata de alto valor**, mas não liberada pelo validador atual, que aceita CC0/domínio público. Rever política de licenças antes de importar. |
| arXiv | Pré-publicações em várias áreas científicas | A licença é escolhida pelo depositante e pode variar por versão; o acesso gratuito não significa licença uniforme. | **HOLD por artigo/versão**. Usar apenas depois de conferir a licença na versão específica e o direito do autor de concedê-la. |
| OpenStax | Livros didáticos estruturados em física, matemática, biologia, química e outras áreas | OpenStax informa CC BY-NC-SA 4.0 para seus livros; proíbe uso comercial sem autorização e exige compartilhamento pela mesma licença. | **Não incluir no corpus de uso amplo/comercial**. Poderá ser avaliado apenas sob escopo não comercial explícito e parecer específico. |
| Project Gutenberg | Obras clássicas e edições digitais | A política é baseada na lei dos EUA; obras podem estar protegidas fora dos EUA ou incluídas por permissão específica. O próprio projeto recomenda verificar a lei do país do usuário. | **Triagem por autor, obra e edição segundo lei brasileira**. A presença no catálogo não é prova de domínio público no Brasil. |
| MEC — Domínio Público/MEC Livros | Livros e materiais educacionais brasileiros | Política institucional inclui obras em domínio público e itens com licenciamento aberto; precisa conferir a obra, edição e tradução individualmente. | **Prioridade para triagem de livros em português**, sem aprovação automática de lote. |
| BNDigital/Fundação Biblioteca Nacional | Fontes históricas, livros, jornais, mapas e manuscritos brasileiros | A BNDigital informa que a maioria são reproduções de obras em domínio público, mas direitos de terceiros e coleções parceiras podem exigir autorização. | **Prioridade para localizar obras históricas**, com verificação da peça e instituição detentora. |
| Dados.gov.br e catálogos de órgãos | Dados administrativos, estatísticos, ambientais, econômicos e geográficos | A política de dados abertos favorece reutilização, mas cada dataset pode conter dados pessoais, sigilo ou condições próprias. | **Prioridade para dados públicos estruturados** após inspeção de privacidade e termos do conjunto específico. |
| Common Voice pt-BR 26.0 | Áudio de fala lida e transcrições brasileiras | CC0 declarado pelo MDC; termos restringem reidentificação e re-hospedagem/redistribuição do pacote. | **Somente pipeline de ASR/áudio separado**; não é corpus geral de diálogo ou pré-treino textual. |

## 3. Primeira aquisição iniciada: índice de pesquisa OpenAlex

O workflow `.github/workflows/openalex-catalog.yml` executa `scripts/download_openalex_metadata.py` e cria um artefato de 50 registros de obras em português com pelo menos uma afiliação brasileira e sinalização de acesso aberto.

O arquivo guarda somente metadados bibliográficos, autores/afiliações públicas, tópicos, URLs de origem e licenças de cada localização. Ele deliberadamente exclui abstracts, PDFs e texto integral. O manifesto guarda a consulta, quantidade, data e SHA-256.

**Uso permitido deste primeiro artefato:** descoberta e priorização de fontes.  
**Não autorizado por este artefato:** RAG com o conteúdo do artigo, embeddings, tokenizer fitting, pretraining, SFT, download de PDFs ou redistribuição de textos.

A licença OpenAlex CC0 cobre os próprios dados do catálogo. Ela não altera os direitos autorais dos artigos apontados pelo catálogo.

## 4. Rota de crescimento da biblioteca

### Camada A — metadados e grafo de entidades

1. Manter o índice OpenAlex CC0 para descoberta de ciência em português.
2. Construir um pequeno subconjunto Wikidata CC0, com identificadores, rótulos, datas, relações e referências das afirmações.
3. Catalogar dados do governo brasileiro com fonte oficial, versão, licença, formato e risco de privacidade.
4. Não incorporar descrições textuais de páginas Wikimedia como se fossem dados CC0 do Wikidata.

### Camada B — livros, documentos e ciência

1. MEC/MEC Livros e BNDigital: selecionar primeiro 3–10 obras com autoria, edição, tradução e status de direitos demonstráveis.
2. SciELO/arXiv: começar com uma shortlist de artigos cuja licença da versão exata seja compatível com o uso pretendido; não converter “open access” em autorização automática.
3. BC-TEXTO/UEL e Corpus Carolina continuam em revisão por documento; a amostra e a licença institucional não autorizam o lote inteiro.
4. Literatura clássica: verificar o prazo brasileiro, tradução, edição crítica, notas e aparato editorial. Separar o texto original das partes editoriais protegidas.

### Camada C — competências e percepção

1. Instruções pt-BR: criar material original, revisar manualmente e registrar autorização; separar treino e validação por conversa/origem.
2. Voz: manter Common Voice pt-BR em pipeline de ASR, sem identificar falantes e sem fundi-lo ao pré-treino textual.
3. Visão/OCR: escolher datasets próprios e documentação técnica aberta, com licença e dados pessoais avaliados por item.
4. Ciências e matemática: construir conjuntos de exercícios originais com gabaritos verificados, fontes de referência e avaliações reservadas.

## 5. Critério de entrada em cada camada

Um documento só poderá receber `APPROVED` quando a revisão humana tiver preenchido todos os campos de `data/rights_registry.template.tsv`, incluindo obra/edição, autor, tradutor, licença, URL de evidência, permissão para treinamento, uso comercial, distribuição de checkpoint, atribuição, data e revisor. A allowlist é gerada pelo validador; não deve ser preenchida manualmente para contornar o gate.

Para material de RAG, manter campos adicionais: versão/data de vigência, órgão/editor, URL primária, hash, trecho/página, referência cruzada e data de captura. Leis, regulamentos e jurisprudência devem ser mantidos em coleção separada do conhecimento geral.

## 6. Decisões proibidas

- Não baixar um corpus grande só porque é público, gratuito ou rotulado “open”.
- Não usar a licença CC0 de um agregador para presumir direitos de obras subjacentes.
- Não misturar áudio/transcrições, texto jurídico, artigos científicos e diálogos em um único conjunto sem metadados e política próprios.
- Não ajustar o tokenizer em corpus pendente.
- Não treinar nem promover checkpoint a partir de dados em HOLD.
- Não escolher um modelo por perplexidade por token entre tokenizadores diferentes.
- Não declarar gramática, coerência, raciocínio ou conversação aprovados por uma métrica automática isolada.

## 7. Referências oficiais

- OpenAlex — dados CC0 e reutilização: https://help.openalex.org/access/pricing/
- OpenAlex — licença por localização e vocabulário de licenças: https://help.openalex.org/data/licenses/
- OpenAlex — PDFs retêm direitos originais: https://help.openalex.org/access/fulltext/
- OpenAlex — API e filtros: https://help.openalex.org/api/
- Wikidata — licenciamento CC0 dos dados estruturados: https://www.wikidata.org/wiki/Wikidata:Licensing
- Wikidata — acesso e boas práticas: https://www.wikidata.org/wiki/Wikidata:Data_access/pt-br
- SciELO — declaração de acesso aberto: https://www.scielo.org/pt-br/sobre-o-scielo/declaracao-de-acesso-aberto/
- arXiv — licenças escolhidas por depositante/versão: https://info.arxiv.org/help/license/index.html
- OpenStax — CC BY-NC-SA: https://help.openstax.org/s/article/Licensing-information-of-OpenStax-textbooks
- Project Gutenberg — direitos fora dos EUA: https://www.gutenberg.org/policy/terms_of_use.html
- Project Gutenberg — política de copyright: https://www.gutenberg.org/help/copyright
- BNDigital — orientação de uso: https://bndigital.bn.gov.br/orientacoes-de-uso-de-arquivos-digitais/
- Governo Digital — dados abertos: https://www.gov.br/governodigital/pt-br/dados-abertos/dados-abertos

**Estado:** pesquisa de fontes e workflow de metadados adicionados. Nenhum texto integral novo foi aprovado para treino ou RAG por esta pesquisa. O índice OpenAlex é um catálogo CC0 de descoberta; os artigos continuam sujeitos às licenças dos seus próprios locais.


## 8. Primeiros artefatos efetivamente baixados

### OpenAlex — catálogo científico em português

- Workflow concluído: [49478978810](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49478978810)
- Artifact: `harunexa-openalex-pt-research-metadata` (ID `16851360068`)
- 50 registros de artigos em idioma `pt`, com pelo menos uma afiliação brasileira; API indicou 1.613.708 correspondências para o filtro usado.
- JSONL SHA-256: `1c924fd7699ca6e2c9c4859410f2e2382927847f0fe78889ede2136f64a89764`
- O catálogo não contém abstracts, PDFs ou texto integral.

O recorte mostrou 241 localizações/cópias (um trabalho pode ter várias): 117 sem licença identificada, 56 `other-oa`, 43 `cc-by-nc`, 21 `cc-by`, 8 `cc-by-nc-sa`, 4 `cc-by-nc-nd`, 3 `cc-by-sa` e 1 `cc-by-nd`. Nenhuma dessas localizações apareceu como CC0 ou domínio público. Por isso, nenhum texto integral foi baixado deste lote; o resultado é apenas catálogo para descoberta e triagem. O filtro `language:pt` não prova que todos os artigos sejam pt-BR.

A documentação OpenAlex distingue claramente sua própria licença CC0 dos metadados e a licença da cópia do artigo: a licença é uma propriedade de cada localização e os PDFs retêm os direitos autorais originais. Referências: https://help.openalex.org/access/pricing/ ; https://help.openalex.org/data/licenses/ ; https://help.openalex.org/access/fulltext/

### Wikidata — núcleo estruturado CC0 em português

- Workflow concluído: [49479762930](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49479762930)
- Artifact: `harunexa-wikidata-pt-core-knowledge` (ID `16850481733`)
- 28 entidades com rótulos/descrições/aliases e afirmações estruturadas; 5.392 afirmações, 667 propriedades distintas.
- 28 rótulos pt e 27 en.
- Dois termos ficaram em revisão por falta de rótulo exato: “literatura brasileira” e “mudança climática”. Os candidatos de busca foram registrados, mas não escolhidos automaticamente.
- JSONL: 3.222.171 bytes; SHA-256 `c0abafd27b1ac09eb4d5007cdbdf3e4a4ae50b97a0a034f183359606a07668ae`.

A coleção contém conceitos básicos e áreas como matemática, física, química, biologia, astronomia, medicina, ciência da computação, geografia, história, filosofia, economia, climatologia, ecologia, estatística, álgebra, geometria, mecânica quântica, inteligência artificial, saúde pública e energia renovável, além de Brasil e língua portuguesa. Mantém QIDs, claims, qualifiers e referências.

A licença CC0 aplica-se aos dados estruturados do Wikidata, não ao texto de páginas de outros namespaces Wikimedia. Toda afirmação ainda precisa ser avaliada quanto a confiabilidade, atualidade e fonte antes de responder ao usuário. Referências oficiais: https://www.wikidata.org/wiki/Wikidata:Licensing ; https://www.wikidata.org/wiki/Wikidata:Data_access/pt-br

**Estado dos dois artefatos:** baixados e verificados; são camadas de descoberta/grafo, não um corpus de artigos ou livros liberado para treinamento.
