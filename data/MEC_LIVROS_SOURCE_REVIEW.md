# HARUNEXA — revisão de fonte: MEC Livros (Biblioteca Digital do Brasil)

**Data da consulta:** 13–14/12/2026  
**Decisão:** candidata prioritária para montar um subcorpus literário pt-BR; **nenhuma obra foi baixada ou aprovada para treinamento por esta revisão**.

## 1. Evidência institucional

O MEC Livros é a Biblioteca Digital do Brasil, mantida pelo Ministério da Educação. A página institucional apresenta o acervo como coleção de obras de domínio público. A página de categorias mostra uma seção separada chamada **Acesso livre → Domínio público**, com 1.938 livros na consulta. A página institucional "Sobre" ainda declara 1.700 obras; há, portanto, uma diferença entre os números publicados nessas duas páginas. Não fixar um total permanente; conferir o catálogo no dia da extração.

Fontes:
- Sobre o MEC Livros: https://meclivros.mec.gov.br/institucional/sobre
- Categorias / Domínio público: https://meclivros.mec.gov.br/categorias
- Política de Desenvolvimento de Acervo: https://meclivros.mec.gov.br/institucional/politica-do-acervo

## 2. Direitos: o que a política permite concluir — e o que não permite

A Política de Desenvolvimento de Acervo do MEC estabelece conformidade com a Lei 9.610/1998 e prevê:
- obras literárias cujos direitos patrimoniais expiraram;
- obras com licença aberta expressamente comprovada;
- traduções cujos direitos também expiraram ou foram autorizados;
- obras com direitos reservados por meio de licenciamento, parceria institucional ou acesso digital controlado.

A seção de domínio público é a candidata relevante. Não usar a coleção toda indiscriminadamente: cada registro deve estar classificado no catálogo como domínio público e a edição digital específica deve ser conferida. O site institucional declara CC BY-ND 3.0 para o conteúdo do próprio site; isso **não é a licença dos livros** e não será usado como licença global do texto das obras.

Cada obra precisa de:
1. autor e datas de nascimento/falecimento;
2. título e ano da primeira publicação;
3. idioma original e tradutor, se houver;
4. editora/edição efetivamente digitalizada;
5. origem do arquivo digital;
6. campo de domínio público confirmado no registro individual;
7. conferência de que prefácio, notas, ilustrações, capa e outros elementos editoriais não adicionam direitos de terceiros;
8. confirmação de que o arquivo ou texto pode ser extraído e usado para pré-treinamento, sem DRM ou restrição adicional.

## 3. Qualidade editorial

A política do MEC é uma vantagem importante: exige integridade do texto completo, identificação da edição impressa usada, digitalização legível, revisão mínima de erros de OCR e metadados bibliográficos padronizados. Também estabelece avaliação de autoridade, precisão, relevância e cobertura curatorial.

Esses critérios podem orientar a revisão da HARUNEXA. Ainda assim, não presumir que cada livro passe por todos os critérios só por estar listado; conferir o objeto específico e o arquivo disponível.

## 4. Registro individual já localizado

A busca no catálogo encontrou:
- **O caminho da porta**, de Machado de Assis;
- editora indicada: Universidade Federal de Santa Catarina (UFSC);
- data de publicação indicada: 1863;
- idioma: português;
- campo **Domínio Público: Sim**.

Página do registro: https://meclivros.mec.gov.br/search/view-work?id=300000136

Este é somente um candidato de demonstração. Antes de extrair o texto, falta conferir o arquivo acessível, sua fonte de digitalização, integridade, edição e eventuais elementos editoriais. O registro do catálogo não equivale por si só a uma autorização para qualquer modalidade de redistribuição.

## 5. Como montar o subcorpus HARUNEXA

1. Consultar somente a seção de domínio público.
2. Começar com obras originais em português, não traduções.
3. Selecionar um piloto pequeno e diversificado de autores e gêneros.
4. Registrar os metadados e URLs de origem por obra; fixar a revisão/data do catálogo.
5. Obter o texto/arquivo apenas pelo método permitido pela plataforma ou instituição.
6. Conferir integridade, duplicatas, OCR, língua, qualidade, dados pessoais acidentais e materiais editoriais.
7. Separar treino/validação/teste por obra inteira, nunca por parágrafos aleatórios da mesma obra.
8. Somente após a revisão humana, registrar cada obra no `data/rights_registry.tsv` e exportar a allowlist pelo validador atual.

**Proibido nesta fase:** scraping em massa do catálogo, contornar DRM, reutilizar obras de empréstimo com direitos reservados ou tratar a licença do site como licença do texto dos livros.

## 6. Papel em relação às outras fontes

- **MEC Livros:** melhor candidata encontrada para literatura brasileira de domínio público com curadoria editorial; principal fonte a investigar para a cobertura literária do primeiro corpus.
- **DOU/INLABS:** subcorpus formal e jurídico-administrativo. A auditoria inicial leu 20.124 registros; 18.718 ficaram como candidatos à revisão humana e 1.406 retidos. Nenhum registro foi aprovado.
- **Corpus Carolina:** candidato a português brasileiro contemporâneo, mas permanece em HOLD devido à mistura de licenças, divergência entre versões 1.3 e 2.0.1 e diferença nos termos da licença dos metadados.

Nenhuma dessas fontes, isoladamente, representa todas as variedades do português brasileiro ou torna a HARUNEXA um assistente geral.

## 7. Resultado desta revisão

**Status MEC Livros: candidato prioritário; 0 obras HARUNEXA aprovadas até agora.** Não houve download, extração, indexação, RAG ou treinamento com textos do MEC Livros nesta etapa.

A próxima ação técnica é levantar uma lista pequena de títulos da seção Domínio Público, recolher a ficha individual e verificar o arquivo e a edição de cada um. Não gerar checkpoint até que o primeiro lote de obras esteja registrado e aprovado no fluxo de direitos.

## 8. Anomalia de catálogo a esclarecer antes da seleção (14/12/2026)

Uma conferência adicional de resultados indexados do próprio portal encontrou registros com o campo **“Domínio Público: Sim”** associados a metadados editoriais que, isoladamente, não demonstram domínio público:

- “Acordar e despertar: pequenos toques para acordar ao lado da felicidade”, atribuído a Priscila Lima Rovedo, com editora “Edição do Autor”: https://meclivros.mec.gov.br/search/view-work?id=300000594
- “Antes que os jardins”, atribuído a Lucas Daniel Tomáz de Aquino e Lucas Feat, também com editora “Edição do Autor”: https://meclivros.mec.gov.br/search/view-work?id=300000258

Esses registros **não provam que houve erro jurídico**: pode existir uma cessão, autorização, licença ou outro fundamento que não aparece no resumo do catálogo. Porém, demonstram que o rótulo “Domínio Público: Sim” não deve ser tratado como evidência suficiente, sozinho, para obras contemporâneas ou de autoria editorial não esclarecida.

A política do próprio MEC distingue obras em domínio público de obras com direitos reservados incorporadas por licenciamento, parceria ou acesso controlado. Para qualquer registro, exigir evidência específica que explique a situação jurídica da obra, da edição e do arquivo exato. Caso o fundamento não esteja visível na ficha nem na política/termo aplicável, manter em HOLD e solicitar esclarecimento ao responsável pelo acervo.

Fontes consultadas:
- Política de Desenvolvimento de Acervo: https://meclivros.mec.gov.br/institucional/politica-do-acervo
- Registro “Acordar e despertar”: https://meclivros.mec.gov.br/search/view-work?id=300000594
- Registro “Antes que os jardins”: https://meclivros.mec.gov.br/search/view-work?id=300000258

**Decisão reforçada:** manter somente o registro histórico “O caminho da porta” como candidato de inspeção, ainda sem download/extração. Não estender a seleção a outros registros com base apenas no campo booleano do catálogo; primeiro validar a evidência de direitos individual.
