# Auditoria de diversidade e vazamento — SFT V3

Data: 2026-12-16  
Dataset: 1.200 conversas privadas autorizadas em lote  
SHA-256: `04a858e542f8a77ffa7ba2aba0916e961364b1f705cebf901103c55913e1d68d`

## Resultado agregado

| Métrica | Resultado |
|---|---:|
| Conversas | 1.200 |
| Respostas de assistente | 3.600 |
| Respostas exatas distintas | 907 |
| Valores de resposta exata repetidos | 282 |
| Ocorrências em valores exatos repetidos | 2.975 |
| Respostas normalizadas distintas | 498 |
| Valores normalizados repetidos | 148 |
| Ocorrências em valores normalizados repetidos | 3.250 |
| Pares de respostas semelhantes (Jaccard de bigramas >= 0,75) | 1.134 |
| Famílias de resposta após agrupamento lexical | 336 |
| Conversas em componentes conectados (grupo + família) | 31 |

38,1% das respostas começam com uma forma de “Não” (1.370 de 3.600). A auditoria usa normalização Unicode NFKC, remoção de diacríticos, normalização de números/links e Jaccard de bigramas. Essa similaridade é um proxy lexical/de template, não uma medição por embeddings nem uma revisão semântica humana.

## Implicação para a separação

A separação anterior por `group_id` não impedia que respostas iguais ou quase iguais aparecessem em treino e validação. A separação corrigida agrupa conexões de `group_id` e famílias de resposta antes de selecionar os conjuntos.

O agrupamento conectado resultante tem componentes grandes: um componente contém 200 conversas e vários contêm 100. Em 10 das 12 categorias há somente um componente conectado; portanto, não é possível manter essas categorias simultaneamente nos dois conjuntos sem quebrar uma família de respostas. A nova rotina deve falhar fechada em vez de produzir uma validação contaminada.

## Decisão

- O split antigo 960/240 não é considerado independente e não deve ser reutilizado como validação.
- O conjunto V3 atual não está apto para um novo SFT com validação por categoria.
- Não foram alterados os 1.200 diálogos nem a autorização.
- Nenhum treinamento foi iniciado nesta auditoria.
- O candidato SFT não foi exportado nem habilitado no serviço.
- É necessário diversificar/reautorizar os exemplos ou criar um conjunto de validação independente, sem dividir famílias conectadas.

