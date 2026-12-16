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


## Política canônica de similaridade

- Limiar único: **0,75** (Jaccard de conjuntos de bigramas de palavras após normalização).
- Normalização: Unicode NFKC, casefold, remoção de diacríticos, URLs/e-mails e números substituídos por marcadores; pontuação e espaços são normalizados.
- Filtro de comparação: pares cuja razão entre o tamanho dos conjuntos de bigramas seja inferior a 0,55 não são comparados.
- O valor 0,75 foi mantido porque é o limiar usado para produzir as métricas deste relatório e pelo pré-teste V3. O padrão divergente 0,82 foi removido dos defaults compartilhados.
- É um detector lexical/de modelos de frase. Não prova equivalência semântica, não substitui revisão humana e pode unir textos por templates comuns.

## Bloqueio explícito do pré-teste real

**Status do conjunto V3: BLOCKED_SPLIT_NO_INDEPENDENT_VALIDATION.** O resultado registrado para o dataset real é de 31 componentes conectados; em 10 das 12 categorias existe apenas um componente. Preservar esses componentes inteiros impede manter todas as categorias simultaneamente em treino e validação. A tentativa de split deve terminar em erro fechado e não pode produzir um par de arquivos de treino/validação.

A revisão do código confirmou a ordem do fluxo: o split ocorre antes da criação da pasta de saída e antes de qualquer escrita de ptbr_v3_train.jsonl ou ptbr_v3_valid.jsonl. Foi adicionada uma trava que recusa diretórios de saída já existentes, sem apagá-los ou sobrescrevê-los. Testes cobrem (1) falha de split sem criação da pasta/arquivos e (2) preservação de arquivos anteriores quando uma pasta existente é apresentada.

**Limite da confirmação:** o dataset privado integral não foi reexecutado nesta revisão. Assim, o número de 31 componentes e a distribuição 10/12 são preservados como resultado de auditoria já registrado, não apresentados como uma nova execução nesta alteração. A confirmação de ausência de novos arquivos contaminados é sustentada pela ordem do código e pelos testes de regressão do gate; arquivos de execuções anteriores não são apagados e devem ser tratados separadamente.

## Evidências preservadas

- Dataset V3: SHA-256 `04a858e542f8a77ffa7ba2aba0916e961364b1f705cebf901103c55913e1d68d`.
- Checkpoint-base fixado pelo pré-teste SFT V3: SHA-256 `f641a68aa1bd1ca8c7d6b74b07e90771e8e1deb19057188b5485696b80e53d25` (não confundir com o checkpoint de pré-treino Gutenberg citado em outros relatórios).
- Blob Git do relatório original, anterior a este adendo: `3350536aa3cb30127bcfea27c8498fb5f297fa71`; o histórico do Git preserva essa versão, sem apagar as métricas originais.
- Relatório de auditoria e métricas acima permanecem inalterados quanto aos valores originais; esta seção acrescenta a política operacional e o bloqueio.
- Os 1.200 diálogos e a autorização existente não foram editados nem reemitidos com permissões ampliadas.
- Nenhum treinamento, exportação de pesos, liberação de geração ou deploy foi executado por esta alteração.

## Plano para novos dados e validação independente

1. Não reutilizar os 1.200 diálogos V3 atuais como split treino/validação; manter o conjunto como evidência experimental bloqueada.
2. Criar um novo conjunto de instruções com tarefas e respostas originais realmente diversas, evitando moldes repetidos, respostas genéricas recicladas e frases de recusa usadas como preenchimento. Variar domínio, intenção, estrutura, extensão, contexto, estilo e dificuldade; incluir casos de incerteza, correção de premissas, cálculo verificável, explicações e diálogos multi-turno.
3. Separar por origem, autor, tarefa e família de template antes da redação final; fazer deduplicação exata, normalizada e lexical. Revisar amostras semanticamente para os casos de similaridade limítrofe e registrar justificativas.
4. Construir uma validação independente, de autoria separada e isolada do treino, sem compartilhar prompts, respostas, templates, exemplos derivados ou autores/famílias do treino. Manter também um teste final lacrado que não seja usado para seleção de hiperparâmetros.
5. Aprovar documentalmente cada fonte e cada registro antes de usar: origem/licença, titular, permissão de treino privado, escopo, restrições, data e hash no rights_registry/allowlist. A autorização V3 não se estende a dados novos; exigir autorização específica para o novo dataset e para seu uso de validação.
6. Executar o pré-teste apenas quando o novo split independente passar; guardar manifests, IDs, hashes, auditorias, versões do tokenizer e relatórios. Depois, treinamento experimental privado, avaliação cega e comparação com a base. Só considerar integração após aprovação humana e gate de qualidade; sem deploy automático.

