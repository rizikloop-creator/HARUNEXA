# HARUNEXA — progresso verificável da revisão C1 e direitos

**Data:** 14/12/2026  
**Base fixada:** SHA-256 482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0  
**Evidência:** workflow 49398432451, artefato harunexa-c1-review-evidence

## Situação do lote C1

A auditoria inicial contém 104 ocorrências em 64 documentos (62 no treino, 2 na validação; nenhuma no teste).

| Grupo | Documentos | Ocorrências | Estado |
|---|---:|---:|---|
| Correspondências visuais anteriormente assistidas | 21 | 40 | segunda revisão humana confirmada pelo usuário; registrar no ledger |
| Caso ambíguo Esaú e Jacó/XLI | 1 | 1 | HOLD; não inferir sinal ausente |
| Sem conferência visual completa antes deste lote | 42 | 63 | revisão pendente |
| Novo lote visual deste relatório: Memórias Póstumas/XIV | 1 | 4 | conferência visual assistida concluída; segunda revisão humana pendente |
| **Pendente após reconciliação** | **41** | **59** | fac-símile ainda não conferido em 41 documentos |
| **Total** | — | **104** | contagem integral preservada |

A linha de 42 documentos/63 ocorrências registra a situação imediatamente antes das conferências adicionais. Memórias Póstumas/XIV (4 ocorrências) foi retirado desse conjunto após a conferência visual. Esaú e Jacó/LIII já pertence ao grupo de 21 documentos/40 ocorrências anteriormente assistidas e não pode ser contado novamente. A reconciliação resulta em 59 ocorrências ainda sem conferência visual, distribuídas por 41 documentos. O usuário confirmou a segunda revisão humana dos 40 casos anteriormente assistidos; essa confirmação deve ser registrada no ledger de revisão, sem alterar o corpus.

## Lote visual conferido: Memórias Póstumas de Brás Cubas, capítulo XIV

Fonte primária de fac-símile: Memórias Pósthumas de Braz Cubas.djvu, páginas DjVu 61 e 62, correspondentes às páginas impressas 57 e 58.

- [Página DjVu 61 / página impressa 57](https://pt.wikisource.org/wiki/P%C3%A1gina:Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu/61)
- [Imagem do fac-símile, página 57](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b2/Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu/page61-1280px-Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu.jpg)
- [Página DjVu 62 / página impressa 58](https://pt.wikisource.org/wiki/P%C3%A1gina:Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu/62)
- [Imagem do fac-símile, página 58](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b2/Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu/page62-1280px-Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu.jpg)

A impressão mostra as duas ocorrências de «linda Marcella», uma na página 57 e outra na página 58. A grafia histórica da edição impressa é Marcella; o corpus tem Marcela. Esta revisão confirma apenas os quatro sinais de pontuação e não propõe modernizar nem reescrever a grafia do corpus.

| Split | Documento | Offset Unicode | Offset UTF-8 | Original | Sinal impresso observado | Proposta |
|---|---|---:|---:|---|---|---|
| train | efda743fd3461650b5662d518b7bdc587da80e7fce723338723ff37339229b67 | 1174 | 1204 | U+0093 | « | U+00AB |
| train | mesmo documento | 1188 | 1219 | U+0094 | » | U+00BB |
| train | mesmo documento | 2574 | 2637 | U+0093 | « | U+00AB |
| train | mesmo documento | 2588 | 2652 | U+0094 | » | U+00BB |

**Estado:** primeira conferência visual por assistente concluída para 4/4 posições; segunda revisão humana independente pendente. Nenhuma substituição foi aplicada.

## Novo caso conferido: Esaú e Jacó/LIII

A referência de contexto do artefato aponta para a página DjVu 177, página impressa 167. A transcrição da página contém a fala “Venha, suba, cinco minutos apenas, conselheiro” e a imagem do fac-símile mostra o sinal de fechamento » imediatamente após “conselheiro.”.

- [Transcrição da página DjVu 177](https://pt.wikisource.org/wiki/P%C3%A1gina:Esa%C3%BA_e_Jacob.djvu/177)
- [Imagem do fac-símile — página impressa 167](https://thumb.wikimedia.org/wikipedia/commons/thumb/e/e4/Esa%C3%BA_e_Jacob.djvu/page177-1280px-Esa%C3%BA_e_Jacob.djvu.jpg)
- Documento: `10f827b826584b47f792de2269567a01c31b4ebcf0bab1b7c8fbb5ef5512f743`
- Split: train; offset Unicode 2355; offset UTF-8 2414; U+0094.
- Proposta visual: U+0094 → U+00BB (»).

**Estado:** conferência visual assistida concluída para 1/1 ocorrência; segunda revisão humana independente pendente. Nenhuma alteração foi aplicada ao corpus.

## HOLD e segunda revisão

- Esaú e Jacó/XLI continua em HOLD. O contexto visual disponível não permite decidir com segurança se existe sinal de fechamento na posição correspondente.
- O usuário confirmou ter realizado a segunda revisão humana independente dos 40 casos previamente examinados. A confirmação deve ser registrada com a identidade/referência do revisor exigida pelo ledger. Os quatro casos de Memórias Póstumas/XIV ainda aguardam segunda revisão humana.
- Os 59 casos restantes (41 documentos) ainda precisam ser mapeados para a página exata e confrontados com a imagem impressa. O CSV de evidências fornece offsets e contextos curtos; em 37 desses documentos não há URL direta de página DjVu no campo source_urls. Em quatro dos 41 documentos restantes há candidatos de páginas DjVu, que também precisam ser abertos e alinhados à ocorrência exata.

## Direitos — resultado da verificação disponível

A página do dataset dataseek/ptbr-books-publicos declara CC0-1.0 para o agregado, mas descreve a coleção como proveniente de fontes públicas agregadas. A página de fac-símile de Wikisource efetivamente examinada traz rodapé CC BY-SA 4.0 para a camada textual da página. A licença CC BY-SA 4.0 permite usos comerciais, mas exige atribuição e, quando aplicável, compartilhamento pela mesma licença; a adequação dessa obrigação para redistribuição dos pesos de um modelo precisa de análise jurídica específica. Não é correto converter o rótulo CC0 do agregador em aprovação automática de cada transcrição.

A Lei 9.610/1998, art. 41, estabelece prazo patrimonial de 70 anos contados de 1º de janeiro do ano seguinte ao falecimento do autor. Machado de Assis faleceu em 1908, então a obra original está em domínio público no Brasil desde 1º de janeiro de 1979. Isso não libera automaticamente contribuições modernas de transcrição, edição, notas, prefácios ou condições contratuais do acervo.

**Decisão operacional:** os 64 documentos continuam em PENDING_INDEPENDENT_HUMAN_REVIEW para o uso pretendido. O validador atual da HARUNEXA aceita somente CC0-1.0 ou Public-Domain e requer permissões explícitas para treinamento, uso comercial e distribuição do checkpoint, além de evidência, atribuição e revisor. A licença CC BY-SA observada não passa automaticamente pelo gate atual. Não declarar os direitos resolvidos sem análise documento a documento e decisão de revisor humano qualificado.

Fontes de referência:
- [Cartão do dataset agregado](https://huggingface.co/datasets/dataseek/ptbr-books-publicos)
- [Termos de uso da Wikimedia](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/pt)
- [Resumo oficial CC BY-SA 4.0 em português](https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br)
- [Lei 9.610/1998 — Planalto](https://planalto.gov.br/ccivil_03/leis/l9610.htm)

## Corpus derivado e validação

Ainda não foi criado corpus corrigido porque:
1. apenas quatro posições adicionais possuem evidência visual registrada neste lote;
2. a segunda revisão humana foi confirmada pelo usuário para as 40 posições anteriores; as quatro posições de Memórias Póstumas/XIV ainda aguardam essa confirmação;
3. o caso XLI continua em HOLD;
4. as demais 59 posições não foram conferidas;
5. a revisão de direitos dos 64 documentos não foi aprovada.

O corpus original permanece intocado, com o hash fixado acima. Depois das aprovações, o derivado deverá ser gravado em diretório separado, com manifesto por ocorrência contendo documento, split, offset Unicode, offset UTF-8, valor original, valor substituto, página/fac-símile, evidência, revisores e hash antes/depois. A validação exigirá UTF-8 válido, zero ocorrências C1 aprovadas restantes, verificação de offsets, hashes e integridade dos splits, duplicatas e vazamento. Não usar substituição global.


## Mapeamento inicial das 59 ocorrências pendentes — lote Esaú e Jacó

A extração do CSV original foi repetida por `work_title`, preservando os offsets e os contextos. Foram identificados quatro documentos com intervalos de páginas DjVu candidatos já registrados em `source_urls`:

| Capítulo | Ocorrências | Intervalo DjVu indicado pelo CSV | Estado do alinhamento |
|---|---:|---:|---|
| LXXI | 1 | 232–233 | intervalo candidato; página exata ainda não confirmada |
| LXXIII | 1 | 238–240 | intervalo candidato; página exata ainda não confirmada |
| XCIX | 2 | 310–312 | intervalo candidato; página exata ainda não confirmada |
| C | 1 | 313–315 | intervalo candidato; página exata ainda não confirmada |

A edição de referência identificada para o arquivo é H. Garnier, Rio de Janeiro, 1904. A consulta às páginas individuais e às miniaturas de fac-símile falhou nesta sessão (páginas não acessíveis pelo visualizador). Portanto, os intervalos acima são apenas pistas de localização extraídas do CSV: não foram convertidos em página impressa, não houve inspeção visual e nenhuma ocorrência foi aprovada.

Próxima ação técnica: obter acesso direto ao arquivo DjVu/PDF original ou a uma cópia espelhada verificável, localizar cada contexto pelo texto OCR/transcrição da página e abrir a imagem correspondente. Até isso ocorrer, as cinco ocorrências permanecem pendentes. Não inferir paginação impressa por simples subtração do índice DjVu.

**Resultado deste lote:** 5/59 ocorrências mapeadas até um intervalo candidato; 0/5 com imagem visualmente conferida; 0 correções aplicadas.


## Conferência visual com PDF original acessível — Esaú e Jacó (BBM-USP)

Foi localizado e aberto o exemplar original digitalizado pela Biblioteca Brasiliana Guita e José Mindlin (BBM-USP): edição H. Garnier, Rio de Janeiro, 1904, 362 páginas impressas. O registro institucional identifica o item como domínio público e oferece PDF de 380 páginas digitais (inclui folhas preliminares).

- Registro BBM: https://digital.bbm.usp.br/handle/bbm/4763
- PDF original: https://digital.bbm.usp.br/bitstream/bbm/4763/4/45000017798_Output.o.pdf

As páginas foram abertas como imagens do próprio PDF; a transcrição/OCR foi usada somente para localizar o trecho, nunca como prova visual.

| Documento/capítulo | Documento ID | Offset Unicode | Offset UTF-8 | Código original | Página impressa | Página PDF (1-based) | Observação visual | Estado |
|---|---|---:|---:|---|---:|---:|---|---|
| Esaú e Jacó/LXXI | cdcc3c7be7218a1d29b08f37c73a1a2202c32f097ac600e770c1d348f1153bc5 | 1161 | 1212 | U+0094 | 223 | 237 | O fac-símile mostra o fechamento » após “logar de governador.” | visualmente confirmado; proposta U+00BB; segunda revisão humana pendente |
| Esaú e Jacó/LXXIII | b857ede75dc535ff9be886298b0f3d2691fec574fa527cfc4ba4ebe0a3546c4c | 4358 | 4474 | U+0094 | 230 | 246 | O fac-símile mostra o fechamento » após “leva o cocheiro a passear.” | visualmente confirmado; proposta U+00BB; segunda revisão humana pendente |
| Esaú e Jacó/C | 41aec5d88628f2bd93a51fbdddf7b222c52620a185527d6bb40872c1993eeaf4 | 3023 | 3110 | U+0094 | 305 | 321 | A imagem da página termina “Não importa; é um caso embrulhado.” sem sinal » claramente visível depois do ponto. | não aprovado; manter pendente/HOLD para inspeção ampliada e confronto com a página DjVu 314 |

Imagens consultadas diretamente no PDF: página impressa 223 (página PDF 237), página impressa 230 (página PDF 246) e página impressa 305 (página PDF 321). A terceira posição não foi aprovada porque o fac-símile aberto não sustenta a substituição proposta. A diferença de paginação entre DjVu, PDF e número impresso foi mantida explicitamente; não foi inferida por subtração fixa.

**Resultado deste lote:** 3 ocorrências alinhadas a páginas exatas; 2 visualmente confirmadas como »; 1 mantida pendente/HOLD; nenhuma edição no corpus. Restam 57 ocorrências sem conferência visual completa, além da ocorrência C que exige segunda inspeção específica.
