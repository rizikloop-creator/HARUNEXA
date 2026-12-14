# HARUNEXA — revisão das ocorrências C1 nas fontes

**Data:** 14/12/2026  
**Auditoria-base:** workflow 49374849864  
**Evidência de offsets:** workflow 49398432451, artefato `harunexa-c1-review-evidence`  
**Estado:** revisão visual parcial assistida; nenhuma correção aplicada.

## 1. Escopo e integridade

A auditoria linguística original encontrou **104 ocorrências de controles C1 em 64 documentos**: 62 documentos do treino e 2 da validação; nenhum caso no teste. O corpus de entrada foi reconstruído a partir da versão fixada e seu SHA-256 foi validado:

`482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0`

Foi criado um exportador restrito que publica somente os contextos curtos e offsets das ocorrências, não o corpus integral. O workflow de exportação passou nos testes e terminou com sucesso. Nenhum texto original, tokenizer, checkpoint ou peso foi modificado; nenhum treinamento nem avaliação A/B foi repetido.

A transcrição textual pública foi conferida para os 64 registros e contém os C1 indicados. Isso não é o mesmo que confirmar que a pontuação da edição impressa também é igual: essa segunda verificação exige o fac-símile.

## 2. Resultado da comparação visual até agora

| Estado | Documentos | Ocorrências |
|---|---:|---:|
| Correspondência visual assistida; aguarda segunda revisão humana | 21 | 40 |
| Contexto visual ambíguo; mantido em HOLD | 1 | 1 |
| Fac-símile ainda não conferido | 42 | 63 |
| **Total** | **64** | **104** |

Distribuição das 40 correspondências visuais assistidas:

| Obra | Documentos | Ocorrências |
|---|---:|---:|
| *Esaú e Jacó* | 12 | 20 |
| *Memórias Póstumas de Brás Cubas* | 5 | 12 |
| *Quincas Borba* | 4 | 8 |

Capítulos conferidos visualmente: *Memórias Póstumas de Brás Cubas* XXI, XXII, XXV, XXXI e XXXV; *Esaú e Jacó* VIII, XII, XX, XXI, XXVII, XXX, XXXII, XLVII, XLVIII, LIII, LIX e XLV; *Quincas Borba* X, XXXII, CXI e LXXIII.

O capítulo XLI de *Esaú e Jacó* continua em **HOLD**: a imagem consultada mostra reticências, mas não deixa claro se há um sinal de fechamento no ponto correspondente. Não substituir, apagar nem inferir esse caractere.

## 3. Regra técnica de correção

As páginas impressas conferidas mostram guillemets (« ») nos trechos correspondentes a U+0093 e U+0094. Portanto, uma substituição genérica Windows-1252 para aspas curvas U+201C/U+201D seria errada para esses contextos. A reconstrução proposta nos registros visuais é local e condicionada ao offset exato:
- U+0093 → U+00AB «, somente nos offsets confirmados.
- U+0094 → U+00BB », somente nos offsets confirmados.

Isso ainda é uma **proposta assistida**, não uma correção aprovada. Não aplicá-la automaticamente a outros livros, capítulos ou tipos de ocorrência. U+0092, U+0096 e U+0097 exigem conferência própria; não presumir que sejam aspas ou travessões sem olhar a fonte.

## 4. Situação de direitos

Todos os 64 documentos continuam com `PENDING_INDEPENDENT_HUMAN_REVIEW`. O dataset upstream declara CC0-1.0, enquanto as páginas do Wikisource consultadas exibem CC BY-SA 4.0 para a transcrição. A obra subjacente estar em domínio público não resolve automaticamente os direitos sobre a transcrição, edição ou contribuição digital. A revisão tipográfica não autoriza treinamento, distribuição de pesos ou uso comercial.

## 5. Próxima sequência, sem refazer o trabalho concluído

1. Conferir visualmente os 63 casos ainda sem fac-símile e resolver separadamente o caso em HOLD.
2. Obter uma segunda revisão humana para as 40 correspondências assistidas.
3. Fechar um registro por ocorrência com documento, offset Unicode, offset UTF-8, página/URL, caractere observado e aprovador.
4. Somente depois gerar um corpus derivado em diretório separado, aplicando exclusivamente as correções aprovadas e preservando o original, hashes e manifesto de transformação.
5. Validar o derivado (contagem de C1, UTF-8, hashes, splits, duplicatas e vazamentos) antes de qualquer comparação com os checkpoints existentes.
6. Resolver os direitos separadamente. Não treinar novamente enquanto as fontes necessárias continuarem em HOLD ou sem aprovação.

**Decisão atual:** manter o corpus original e os dois checkpoints intactos. A revisão visual avançou, mas ainda não terminou; nenhuma substituição global deve ser feita.
