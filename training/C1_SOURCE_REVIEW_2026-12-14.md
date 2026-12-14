# HARUNEXA — revisão visual de ocorrências C1
**Data:** 14/12/2026  
**Base:** auditoria reproduzível do workflow 49374849864  
**Estado:** revisão parcial; nenhuma correção aplicada.

## Escopo confirmado

A auditoria encontrou 104 ocorrências de controles C1 em 64 documentos: 62 no treino e 2 na validação. A transcrição pública de capítulo correspondente foi consultada para os 64 itens e apresenta os códigos C1 registrados.

Isso confirma a presença dos códigos na camada de texto pública do Wikisource, mas não demonstra que os mesmos sinais apareçam na imagem impressa.

## Comparação visual concluída

Foram verificadas duas páginas fac-similares da edição digitalizada de *Memórias Pósthumas de Braz Cubas* (Tipografia Nacional, 1881):

1. Capítulo XXXV, página digitalizada 122: a imagem imprime «Levanta-te, e entra na cidade.»; a transcrição contém U+0094 como delimitador de fechamento. Fonte: https://pt.wikisource.org/wiki/P%C3%A1gina:Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu/122
2. Capítulo XXV, página digitalizada 95 (página impressa 91): a imagem imprime « Que bom que é estar triste e não dizer coisa nenhuma! »; a transcrição contém U+0093 e U+0094. Fonte: https://pt.wikisource.org/wiki/P%C3%A1gina:Mem%C3%B3rias_P%C3%B3sthumas_de_Braz_Cubas.djvu/95

**Conclusão importante:** não usar substituição global Windows-1252 para U+0093/U+0094. Nos dois trechos confirmados, a edição impressa usa guillemets U+00AB/U+00BB, não aspas curvas U+201C/U+201D. A reconstrução deve ser feita por contexto e fac-símile, documento a documento.

## Estado por enquanto

- 64 documentos com C1 identificados.
- 2 documentos com pontuação da imagem impressa comparada visualmente.
- 62 documentos ainda aguardam conferência visual do fac-símile.
- Nenhuma alteração aplicada ao texto original.
- Nenhum patch de correção aprovado.
- Nenhum checkpoint, tokenizer ou peso alterado.
- Nenhum treinamento ou repetição da avaliação A/B realizada.

## Bloqueios para concluir a correção

O artefato de auditoria preserva IDs, URLs, métricas e flags, mas não o texto integral nem os offsets dos caracteres. O arquivo original machado_corpus.jsonl precisa ser recuperado novamente e ter seu SHA-256 validado (482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0) antes de produzir patches com posições exatas.

Depois, cada ocorrência deve receber: documento, offset, código original, caractere observado na página, URL da página, evidência e decisão humana. Apenas casos confirmados entram em um corpus derivado separado; os demais permanecem em HOLD.

## Direitos

O publicador do dataset declara CC0-1.0, enquanto páginas Wikisource verificadas exibem CC BY-SA 4.0. Essa divergência continua pendente de revisão independente. A conferência tipográfica não aprova direitos de treinamento ou distribuição.
