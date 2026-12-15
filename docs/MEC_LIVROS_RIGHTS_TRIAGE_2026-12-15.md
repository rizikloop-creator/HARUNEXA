# Primeiro lote de livros pt-BR — triagem individual de direitos

**Data:** 15/12/2026  
**Estado:** candidato identificado; nenhum arquivo integral baixado ou aprovado para treinamento.

## Política de avaliação

O MEC Livros declara que sua coleção atual reúne cerca de 1.700 obras de domínio público, mas exige avaliação jurídica, qualidade editorial, integridade do texto, identificação da edição e conferência mínima de OCR. A política também exige metadados de autor, datas de vida, título, publicação original, idioma, tradutor e fonte da digitalização. A mera presença do livro no catálogo não substitui a revisão da edição digital específica.

A Lei 9.610/1998, art. 41, estabelece proteção patrimonial até 70 anos contados de 1º de janeiro do ano subsequente ao falecimento do autor. As biografias oficiais da ABL registram o falecimento de Machado de Assis e Artur Azevedo em 1908; o prazo patrimonial geral dessas obras originais, portanto, encerrou-se em 1º de janeiro de 1979, ressalvadas coautoria, traduções, adaptação, edição crítica, introdução, notas, ilustrações e outros elementos autônomos.

## Fichas individualizadas

| ID MEC | Obra | Autor | Ficha MEC informa | Direitos da obra original | Estado da edição/transcrição |
|---|---|---|---|---|---|
| 300000136 | O caminho da porta | Machado de Assis | português; publicação original informada como 1863; editora exibida UFSC; “Domínio Público: Sim” | Prazo geral expirado com base na morte do autor em 1908 | **HOLD** — confirmar o arquivo exato, a edição digital, a integridade e se há prefácio/notas/adaptação protegidos |
| 300001163 | A Marcelina | Artur Azevedo | português; editora exibida Biblioteca Virtual de Literatura; “Domínio Público: Sim” | Prazo geral expirado com base na morte do autor em 1908 | **HOLD** — confirmar publicação original, edição/transcrição e conteúdo editorial do PDF |
| 300001383 | A Nota de Cem Mil-Réis | Artur Azevedo | português; editora exibida Biblioteca Virtual de Literatura; “Domínio Público: Sim” | Prazo geral expirado com base na morte do autor em 1908 | **HOLD** — confirmar publicação original, edição/transcrição e conteúdo editorial do PDF |

### Evidências por item

1. **O caminho da porta**
   - Ficha MEC: https://meclivros.mec.gov.br/search/view-work?id=300000136
   - Biografia ABL (nascimento 1839; falecimento 29/09/1908): https://www.academia.org.br/academicos/machado-de-assis/biografia
   - Obra completa digital do projeto MEC: https://machado.mec.gov.br/
   - Limite: a ficha consultada identifica a obra e o ano original, mas não prova por si só os direitos de eventuais elementos editoriais adicionados ao arquivo digital.

2. **A Marcelina**
   - Ficha MEC: https://meclivros.mec.gov.br/search/view-work?id=300001163
   - Biografia ABL (nascimento 1855; falecimento 22/10/1908): https://www.academia.org.br/academicos/artur-azevedo/biografia
   - Limite: o registro não informa nesta ficha o ano original de publicação nem descreve completamente o arquivo digital.

3. **A Nota de Cem Mil-Réis**
   - Ficha MEC: https://meclivros.mec.gov.br/search/view-work?id=300001383
   - Biografia ABL (nascimento 1855; falecimento 22/10/1908): https://www.academia.org.br/academicos/artur-azevedo/biografia
   - Limite: o registro não informa nesta ficha o ano original de publicação nem descreve completamente o arquivo digital.

## Decisão

A evidência disponível sustenta uma triagem positiva do prazo patrimonial das **obras originais** e identifica três registros que o MEC rotula como domínio público. Ela ainda não sustenta aprovação integral dos **arquivos digitais específicos** para treinar, distribuir comercialmente ou incorporar os pesos de um modelo. Permanecem em HOLD até capturar e analisar a edição/transcrição exata, seus elementos editoriais e a origem do arquivo.

Nenhuma linha foi escrita como aprovada; nenhuma allowlist foi criada. Não baixar lote grande antes de concluir a revisão técnica e de direitos dos itens-piloto.

## Critérios técnicos quando houver arquivo autorizado

- Hash SHA-256 do arquivo fonte antes do processamento.
- Identificação da edição, versão, idioma, tradutor e origem da digitalização.
- Inspeção de integridade textual e amostras OCR, com contagem de caracteres corrompidos.
- Remoção de conteúdo editorial protegido e de dados pessoais quando necessário.
- Separação por obra (não por página/trecho aleatório) entre train, validation e test.
- Proveniência por registro e manifesto imutável.
- Revisão humana por item antes de gerar allowlist e executar treino.

## Fontes oficiais da política

- Política de Desenvolvimento de Acervo do MEC Livros: https://meclivros.mec.gov.br/institucional/politica-do-acervo
- Sobre o MEC Livros (acervo de 1.700 obras): https://meclivros.mec.gov.br/institucional/sobre
- Lei 9.610/1998, arts. 41–45: https://www.planalto.gov.br/ccivil_03/leis/l9610.htm
