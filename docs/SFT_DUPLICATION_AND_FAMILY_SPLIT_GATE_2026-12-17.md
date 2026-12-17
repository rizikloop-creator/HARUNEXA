# HARUNEXA — correção de duplicações e isolamento de SFT

Data: 17/12/2026

## Estado da mudança

Esta implementação prepara e protege os próximos conjuntos conversacionais. Ela não reabre o SFT V3 bloqueado, não apaga registros, não altera respostas, não inicia treinamento real e não modifica nenhum checkpoint existente.

## Causa tratada

A divisão aleatória por registro ou somente por `group_id` não é suficiente quando o mesmo conteúdo reaparece com outro ID, quando uma pergunta recebe pequenas alterações de pontuação/acentuação, ou quando paráfrases mantêm a mesma estrutura. A duplicação pode, assim, atravessar treino e validação e produzir uma validação otimista.

O pipeline agora usa relações estáveis antes de dividir:
- `group_id`: conversa ou grupo relacionado;
- `families.origin`: origem real do conteúdo;
- `families.authorship`: autoria ou grupo de autoria;
- `families.task`: família da tarefa substantiva;
- `families.structure`: estrutura do exemplo/diálogo;
- pergunta normalizada: NFKC, caixa, acentos, pontuação e espaços;
- pergunta quase duplicada: similaridade de tokens e sequência de caracteres.

Não invente IDs de família para fazer os registros parecerem independentes. Paráfrases derivadas da mesma pergunta/origem devem conservar a mesma família.

## Causa raiz confirmada no gerador V3

A inspeção de `scripts/build_ptbr_instruction_candidates_v3.py` confirmou uma origem anterior à deduplicação:

- O gerador produz 100 diálogos por categoria em 12 categorias, totalizando 1.200 registros.
- As funções de categoria reutilizam listas pequenas de moldes de primeira pergunta e perguntas de acompanhamento fixas. Em várias categorias, o índice só acrescenta um número/rótulo de caso, troca um valor ou altera uma palavra.
- A estrutura é repetida: três trocas usuário/assistente por registro, sob o mesmo lote/código gerador.
- Os registros usam o mesmo `source_id` de lote e derivam de uma única autoria geradora. Trocar IDs de conversa ou palavras não cria outra família de origem, autoria ou estrutura.
- O gerador antigo pré-preenchia a ficha de revisão em lote como aprovada; isso não prova diversidade item a item nem cria independência entre famílias.

Portanto, a falha não é apenas um conjunto de linhas duplicadas. O próprio processo de geração cria variações superficiais de um pequeno conjunto de modelos. O V3 não será regenerado, reescrito ou apagado. O gerador agora é imutável e falha antes de escrever qualquer novo arquivo quando a auditoria de moldes, respostas ou proveniência não passa.

A conclusão para o V3 é **não dividir esse lote entre treino e validação para alegar generalização independente**: sua autoria e estrutura são compartilhadas. Os registros originais permanecem preservados para revisão/quarentena; não são descartados nem rebatizados como famílias independentes.

A auditoria de origem percorre **todos os turnos de usuário** em cada conversa, não somente a pergunta inicial. Perguntas de acompanhamento repetidas são contadas na concentração e na família de perguntas, mesmo quando a primeira pergunta de cada diálogo é diferente.

## Preparação sem perda de registros

Para um novo conjunto candidato aprovado e revisado, com os campos de direitos e famílias completos:

```bash
python -m training.prepare_sft_splits \
  --input /caminho/privado/candidatos_aprovados.jsonl \
  --output-dir /caminho/novo/ptbr-sft-v4-splits \
  --seed 42
```

O diretório de saída precisa ser novo; o script nunca sobrescreve arquivos existentes. Ele:
1. valida os direitos, a revisão humana, a categoria e as quatro dimensões de família;
2. constrói componentes conectados por grupo, família, pergunta idêntica ou pergunta quase duplicada;
3. atribui cada componente inteiro a apenas um conjunto;
4. preserva todos os registros e o texto original de cada resposta;
5. verifica treino, validação e teste, incluindo diversidade por categoria;
6. só grava os três JSONL e o manifesto se todos os controles passarem.

O manifesto guarda hashes SHA-256, contagens, grupos de perguntas duplicadas por hash e número de pares quase duplicados. Ele não publica o texto privado das perguntas.

## Portões obrigatórios

Os dois comandos, `training.train_sft` e o treinador legado `training.sft`, executam o mesmo gate antes de carregar os pesos do checkpoint. O formato antigo prompt/resposta é convertido para a mesma representação de mensagens antes da verificação. São bloqueios:
- ID duplicado, conversa exata ou grupo atravessando treino/validação;
- origem, autoria, tarefa ou estrutura compartilhada entre os conjuntos;
- pergunta idêntica ou quase duplicada atravessando treino/validação;
- metadado de família ou categoria ausente;
- categoria de treino com menos de 20 respostas distintas normalizadas ou menos de 20 famílias de perguntas independentes;
- categoria de validação/teste com menos de 5 respostas distintas ou menos de 5 famílias de perguntas independentes;
- menos de 5 famílias em cada dimensão na categoria de treino, ou menos de 2 na validação/teste;
- concentração acima de 25% no treino ou 50% na validação/teste para uma resposta exata, abertura de oito palavras ou família de pergunta.

As perguntas quase duplicadas são agrupadas para o cálculo da diversidade. Variantes artificiais não aumentam a contagem de perguntas independentes.

Repetições dentro do mesmo conjunto são relatadas por hash e IDs; nenhuma linha é removida automaticamente. Concentração alta bloqueia o SFT, mantendo o material para revisão.

## Checkpoints e execução

- O checkpoint-base continua imutável.
- O SFT só grava em caminho separado.
- O relatório de integridade acompanha os metadados do checkpoint candidato.
- O pipeline de preparação não treina e não toca nos pesos.
- A aprovação estrutural não substitui revisão humana, direitos, qualidade factual, avaliação independente ou autorização de promoção.

O conjunto V3 permanece bloqueado. Os artefatos e checkpoints anteriores não são substituídos por esta implementação.
