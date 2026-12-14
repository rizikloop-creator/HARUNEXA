# HARUNEXA — amostra documental: Lei nº 11.340/2006

**Identificador:** `urn:lex:br:federal:lei:2006-08-07;11340`  
**Tipo:** Lei federal  
**Assinatura:** 07/08/2006  
**Publicação original:** DOU, Seção 1, 08/08/2006, página 1  
**Estado HARUNEXA:** `pending_version_content_rights_review`  
**Treino / embeddings / RAG:** todos desativados.

## Fontes institucionais identificadas

1. **LexML — registro de descoberta:** https://www.lexml.gov.br/urn/urn:lex:br:federal:lei:2006-08-07;11340  
   Expõe a URN, título, data, ementa, publicação original no DOU e links separados para o texto atualizado no Planalto e publicações originais na Câmara e Senado.
2. **Câmara dos Deputados — ficha da norma:** https://www2.camara.leg.br/legin/fed/lei/2006/lei-11340-7-agosto-2006-545133-norma-pl.html  
   A ficha distingue “Texto Atualizado (HTML)” de “Texto - Publicação Original” e aponta o DOU de 08/08/2006, Seção 1, página 1.
3. **Imprensa Nacional — edição original do DOU:** https://imprensa2.in.gov.br/documents/20127/820311/2006-Lei%2BMaria%2Bda%2BPenha.pdf/becdd7a5-c1ea-1249-7aef-94239bfed40d?t=1575416920743&version=1.0  
   O PDF confirma a edição nº 151, ano CXLIII, de 08/08/2006, Seção 1, e a publicação da Lei nº 11.340/2006.
4. **Planalto — texto atualizado/consolidado:** https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2006/lei/l11340.htm  
   A versão atual apresenta alterações posteriores, inclusive redação de ementa dada pela Lei nº 15.212/2025. Não é intercambiável com a redação publicada em 2006.
5. **Senado — registro da norma:** https://legis.senado.gov.br/norma/572125  
   Identifica a lei e relaciona a publicação original no DOU.

## Resultado preliminar da comparação de versões

- A ficha da Câmara separa explicitamente texto atualizado e publicação original.
- A edição do DOU confirma a publicação original em 08/08/2006.
- O texto atual do Planalto registra alterações posteriores; a ementa contém redação dada pela Lei nº 15.212/2025 e o texto apresenta dispositivos incluídos ou alterados por leis posteriores.
- Portanto, o corpus precisa armazenar **duas entidades documentais distintas**, ligadas pela mesma norma:
  - `original_2006`: redação efetivamente publicada no DOU;
  - `consolidated_current`: texto consolidado na data de captura, com referências às leis modificadoras.
- Não usar a versão consolidada como se fosse o texto de 2006 nem misturar alterações posteriores com o documento histórico.

## Auditoria preliminar

| Dimensão | Resultado | Ação |
|---|---|---|
| Identidade | Confirmada por URN, tipo, número e data | Manter como candidata |
| Publicação original | Referência ao DOU identificada | Extrair somente o ato, não a edição inteira |
| Versão consolidada | Planalto e Câmara identificam alterações posteriores | Registrar separadamente e datar a captura |
| Integridade textual | Hashes dos HTMLs e PDFs calculados; comparação lexical automática concluída; comparação jurídica linha a linha pendente | Conferir diferenças de pontuação, artigos, incisos, notas e OCR visualmente |
| Duplicatas | Nenhuma duplicata exata por hash de texto normalizado; original Câmara × Senado tem Jaccard de multiconjunto 1,0 | Manter arquivos brutos separados; equivalência lexical não é identidade binária |
| Privacidade | HTML original e consolidado isolados sem sinais heurísticos; OCR das quatro páginas do DOU encontrou sete padrões de telefone no conteúdo misto (anúncios/colofão) | Não tratar OCR integral como texto do ato; revisão humana do artefato |
| Direitos | O ato oficial é uma classe promissora à luz do art. 8º, IV, da Lei 9.610/1998; layout, compilação, anexos e conteúdo de terceiros exigem análise própria | Revisão humana por versão e artefato |
| Permissões | Nenhuma autorização concedida | Treino=false; embeddings=false; RAG=false |

## Decisão

**PENDENTE — NÃO APROVADO.**

A identificação do ato e de suas fontes é forte o suficiente para continuar a auditoria. Ainda não temos os dois arquivos textuais isolados, hashes calculados por nós, comparação automatizada de integridade nem parecer humano de direitos. O PDF da edição completa do DOU não deve ser ingerido como corpus: a extração visível contém elementos da edição que não fazem parte do texto normativo, incluindo material editorial e anúncios.

## Próximas verificações

1. Obter a publicação original isolada pelo repositório oficial da Câmara ou Senado, além da referência ao DOU.
2. Obter a versão consolidada separadamente do Planalto.
3. Comparar os textos com tolerância apenas a diferenças de apresentação; preservar pontuação, artigos, parágrafos, incisos, alíneas, datas e notas de alteração.
4. Calcular SHA-256 dos arquivos originais e dos textos normalizados, registrando o algoritmo e a versão do extrator.
5. Auditar PII e conteúdo não normativo no artefato exato que seria armazenado.
6. Encaminhar a revisão de direitos para aprovação humana documentada.

**Nenhum texto integral foi incorporado ao repositório nesta etapa.**


## Fontes separadas para coleta de versão

A página da Câmara identifica links distintos para [publicação original](https://www2.camara.leg.br/legin/fed/lei/2006/lei-11340-7-agosto-2006-545133-publicacaooriginal-57150-pl.html) e [texto atualizado](https://www2.camara.leg.br/legin/fed/lei/2006/lei-11340-7-agosto-2006-545133-normaatualizada-pl.html). O Senado também fornece uma cópia institucional identificada como publicação original: https://legis.senado.leg.br/norma/572125/publicacao/15732035. Essas três páginas são coletadas separadamente pelo script de auditoria, e os arquivos/textos extraídos são entregues como artefatos temporários do GitHub Actions, não como dados aprovados.

O pipeline calcula SHA-256 do HTML bruto e do texto normalizado, compara pares de versões, detecta duplicatas exatas, conta marcadores de artigos, substituições Unicode, controles, padrões simples de mojibake e possíveis CPF/CNPJ/e-mail/telefone. A detecção de privacidade é heurística e exige revisão humana.


## Execução automatizada de versões — 14/12/2026

A primeira execução completa do workflow baixou três páginas oficiais separadas: publicação original da Câmara, versão consolidada da Câmara e cópia de conferência do Senado. As três extrações localizaram o cabeçalho e a assinatura do ato; não houve falhas de rede, grupos de duplicatas exatas ou sinais heurísticos de CPF/CNPJ/e-mail/telefone. Os três registros mantiveram `training_allowed=false`, `embedding_allowed=false` e `rag_allowed=false`.

Os hashes SHA-256 dos HTMLs e dos textos isolados estão preservados no artefato do GitHub Actions `harunexa-lei-11340-source-audit`; a coleta mais recente pode ser refeita pelo workflow. A comparação de texto original Câmara x Senado mostrou Jaccard de multiconjunto de palavras próximo de 0,989 na análise local do artefato, mas as cópias não são idênticas e precisam de conferência estrutural. A versão consolidada tem conteúdo e estrutura distintos por incorporar alterações posteriores.

Foi identificado e corrigido um falso positivo do detector de mojibake que contava o Ã legítimo de palavras portuguesas como “situação”. O teste agora diferencia acentuação válida de sequências corrompidas.

A etapa seguinte adicionou a coleta dos PDFs oficiais. O workflow foi executado com sucesso em 14/12/2026: o PDF consolidado da Câmara foi extraído por texto nativo; o recorte do DOU foi obtido na Biblioteca Digital do Ministério da Justiça e submetido a OCR. Como o OCR de três colunas mistura publicidade e colofão com o texto legal, o pipeline agora preserva o OCR integral apenas como evidência e não o classifica como texto do ato isolado.

**Decisão permanece PENDENTE — NÃO APROVADO.** Nenhum dos arquivos HTML/PDF foi incorporado ao RAG, aos embeddings ou ao treinamento. A ausência de sinais nos padrões automatizados não substitui revisão humana de privacidade, integridade, versão e direitos.


## PDF consolidado e verificação cruzada

A execução final do workflow obteve o PDF oficial consolidado da Câmara (16 páginas), com SHA-256 do arquivo e do texto do ato registrados em `data/LEGISLATION_11340_HASH_MANIFEST.tsv`. A extração encontrou o cabeçalho e a assinatura, sem caracteres de substituição/controle ou sinais heurísticos de CPF/CNPJ/e-mail/telefone. A comparação do texto consolidado HTML com o PDF obteve Jaccard de multiconjunto de palavras 1.0, embora os textos normalizados não sejam idênticos devido à apresentação e quebras de linha.

Naquela execução, o PDF original ainda não havia sido obtido; essa limitação foi superada pela cópia institucional de quatro páginas localizada na Biblioteca Digital do Ministério da Justiça. O PDF foi baixado e teve seu hash calculado. Seu OCR, porém, contém material editorial e adjacente, então não declaramos que exista uma extração OCR limpa do ato.

**Estado: PENDENTE — NÃO APROVADO.** Os três registros HTML e o PDF consolidado mantêm treino, embeddings e RAG desativados.


## Nova fonte do PDF original do DOU localizada — 14/12/2026

Foi localizado um arquivo PDF de quatro páginas no repositório oficial Biblioteca Digital do Ministério da Justiça e Segurança Pública:
- Registro bibliográfico: https://bibliotecadigital.mj.gov.br/handle/1/1399
- PDF: https://bibliotecadigital.mj.gov.br/bitstream/1/1399/1/LEI_2006_11340.pdf
- O registro identifica a data de publicação como 08/08/2006 e a fonte como Diário Oficial da União, Seção 1, página 1.
- A extração indexada do PDF confirma o cabeçalho do DOU, edição nº 151, ano CXLIII, e a Lei nº 11.340/2006. O ato termina na página impressa 4; a página seguinte começa outro ato. O PDF é, portanto, um recorte de quatro páginas da edição, não a edição completa.

O registro do repositório informa que os itens são protegidos por copyright salvo indicação em contrário. A existência de um arquivo em domínio governamental e a sua proveniência no DOU não constituem autorização automática para redistribuir ou treinar. Este arquivo é candidato a conferência de proveniência e integridade, e permanece sujeito a revisão de direitos.

O pipeline foi atualizado para baixar esse PDF, calcular SHA-256 do arquivo bruto e do texto extraído, isolar o ato entre o cabeçalho e a data de promulgação, verificar páginas/encoding/PII heurística e comparar a extração com a cópia HTML oficial do Senado. O resultado real dessa nova execução ainda precisa ser confirmado no GitHub Actions.

## Correção dos números de comparação

O artefato anterior mostra:
- Publicação original Câmara × cópia Senado: Jaccard de multiconjunto de palavras **1,000000** (4.103 ocorrências compartilhadas); os textos normalizados e hashes não são idênticos por diferenças de layout e extração. Nenhum grupo de duplicatas exatas.
- Original Câmara × consolidado atual Câmara: Jaccard de multiconjunto **0,572088**; Jaccard de conjunto de palavras **0,727827**. A comparação indica conteúdo significativamente diferente, mas não é uma métrica jurídica de equivalência.
- Consolidado HTML × PDF: Jaccard de multiconjunto **1,000000**, sem igualdade exata de texto normalizado.
- A extração HTML da Câmara não reconheceu isoladamente os marcadores inline dos artigos 43 e 45; a cópia do Senado reconheceu 46 artigos de 1 a 46. Esse defeito de contagem precisa ser corrigido antes de produzir o mapa estrutural final.

**Estado permanece PENDENTE — NÃO APROVADO.** Treino, embeddings e RAG continuam desativados.


### Retificação da busca do PDF original

A anotação anterior de que o PDF original não havia sido obtido foi superada pela localização de um recorte institucional de quatro páginas na Biblioteca Digital do Ministério da Justiça e Segurança Pública: https://bibliotecadigital.mj.gov.br/bitstream/1/1399/1/LEI_2006_11340.pdf. O registro vincula o arquivo ao DOU, Seção 1, 08/08/2006, página 1; o PDF contém a lei e parte do conteúdo adjacente da edição. O pipeline passou a baixá-lo e isolá-lo por cabeçalho e assinatura. A confirmação técnica de bytes, hash e comparação cruzada depende do workflow atualizado.

**Importante:** o próprio repositório indica copyright reservado salvo indicação contrária. A cópia é usada como evidência institucional de publicação e conferência, não como autorização de uso. Não usar em treino, embeddings ou RAG.


## Resultado confirmado do DOU PDF e OCR — 14/12/2026 02:09 UTC

O workflow atualizado concluiu com sucesso e baixou o PDF de quatro páginas da Biblioteca Digital do Ministério da Justiça:
- SHA-256 do PDF bruto: `6148e8ae917ff7c6ba80bd91036d527f0489a1f594d92ef87ea6bdadba421272`
- Tamanho: 662.140 bytes; quatro páginas.
- A verificação OCR em português (Tesseract 5.5.0) encontrou o cabeçalho da Lei 11.340 e a assinatura de promulgação entre as páginas 1 e 4 do recorte.
- SHA-256 do OCR integral das quatro páginas: `afc8db09c7c43dfc12e8424e40e827ed3c74f33317ea28680e0dd1ea9448317d`.

**Correção metodológica:** a ordem de leitura OCR em um DOU de três colunas mistura trechos do ato com anúncios, colofão e atos vizinhos. Por isso, o pipeline foi corrigido para guardar o OCR integral como evidência, sem classificá-lo como texto limpo da lei e sem gerar um arquivo de texto legal isolado a partir desse OCR. O escaneamento integral acusou sete padrões de telefone; eles aparecem em anúncios/contatos editoriais da Imprensa Nacional, fora do ato, e não devem ser atribuídos à lei. O OCR não encontrou CPF-like nem CNPJ-like nessa execução. A extração do texto legal para a comparação continua baseada nas páginas HTML oficiais Câmara/Senado, ambas sem esses sinais heurísticos.

A comparação entre o texto original HTML da Câmara e a cópia original HTML do Senado não encontrou duplicatas exatas, mas obteve Jaccard de multiconjunto de palavras **1,000000**, com 4.103 ocorrências compartilhadas. Isso indica igualdade lexical de frequência, não igualdade byte a byte. O original Câmara × consolidado atual teve Jaccard de multiconjunto **0,572088** e conjunto de palavras **0,727827**.

## Mapa estrutural dos artigos

O relatório estrutural agora está efetivamente incluído no JSON de auditoria:
- Redação original (Senado): 46 identificadores de artigos, de 1 a 46.
- Consolidação atual (Câmara): 57 identificadores únicos.
- 11 identificadores alfanuméricos adicionais: `10-A`, `12-A`, `12-B`, `12-C`, `12-D`, `14-A`, `16-A`, `17-A`, `24-A`, `38-A`, `40-A`.
- Nenhum dos identificadores originais de 1 a 46 faltou na comparação textual automática.

Isso não prova que todos os dispositivos originais continuem vigentes: há alterações, vetos e revogações, incluindo eventos que o Senado registra em 2026. O mapa de eventos está em `data/LEGISLATION_11340_CHANGELOG_PRELIMINARY.md`.

**Decisão continua PENDENTE — NÃO APROVADO.** O PDF do DOU é prova de proveniência e apoio à revisão visual, mas seu OCR não é um texto legal isolado. A ressalva de direitos do repositório da Biblioteca Digital permanece. Treino, embeddings e RAG continuam bloqueados.
