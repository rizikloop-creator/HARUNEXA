# Piloto SFT privado HARUNEXA — 15/12/2026

## Objetivo e limites

Verificar o caminho técnico de SFT conversacional em português brasileiro sem usar obras de terceiros com direitos pendentes. O piloto não é treinamento de produção e não autoriza uso comercial ou distribuição de pesos.

## Dados e autorização

- Base: checkpoint experimental original sintético, RoPE/RMSNorm, 120 passos.
- SHA-256 da base: `29c5807a2fab4ca8137e259480b240207bc05f4bbb85cb485ad26dfaa9faa59b`.
- Dados de instrução: 11 diálogos sintéticos originais com autorização expressa registrada para treinamento interno privado.
- Divisão por grupo: 9 conversas de treino e 2 de validação.
- O gate externo continua inalterado: BC-TEXTO, BBM/Machado, DOU e demais fontes externas seguem sem aprovação.
- Uso comercial: não autorizado. Distribuição dos pesos: não autorizada.

## Execução confirmada

- Workflow: [HARUNEXA private SFT experiment](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49456045032).
- Check geral do mesmo commit: [HARUNEXA checks](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49456054070).
- SFT: 100 passos, CPU, batch 2, learning rate 1e-5, seed 42; checkpoint-base preservado.
- Perda de validação de resposta: 3.862293 no passo 10 para 3.813984 no passo 100, calculada sobre somente 128 tokens-alvo provenientes de duas conversas.
- O checkpoint ajustado foi criado apenas no runner efêmero. Hash reportado: `3250c0e2240e72dd233c10f8559fad53e858de204c3060d46ec94e530883ca55`.
- Nenhum peso foi anexado ao artefato, mantido ou distribuído. O artefato contém somente métricas e comparação de respostas.

## Avaliação pareada

- Avaliador: `harunexa-ptbr-capabilities-v2`.
- Tarefas: 30, arquivo identificado pelo SHA-256 `96ddfcf741354f47634cd9bbee8a9ffb01c189d23607a081e4ada980f3b16273`.
- Modelo-base e SFT receberam o mesmo formato de prompt e os mesmos parâmetros de geração.
- As saídas continuaram compostas por fragmentos de caracteres/espaços, sem português legível ou atendimento consistente às tarefas. O SFT alterou alguns caracteres, mas não converteu a geração em respostas úteis.
- `manual_score` continua nulo para todas as tarefas. Não foi criada pontuação semântica automática nem avaliação humana independente.

## Conclusão

**O pipeline de SFT foi executado tecnicamente, mas o modelo não adquiriu qualidade conversacional útil.** A pequena redução da perda de validação não deve ser interpretada como melhora de raciocínio, factualidade ou capacidade geral; duas conversas de validação e 128 tokens são insuficientes para uma conclusão robusta.

Não conectar esse checkpoint à interface como modelo pronto. Não reter nem publicar os pesos deste piloto. O resultado serve para validar a compatibilidade de arquitetura, tokenizer, SFT, geração e avaliação pareada.

## Próximos passos

1. Ampliar o conjunto original de instruções com revisão de qualidade e divisão por conversa, sem reutilizar o benchmark.
2. Obter e aprovar um corpus externo real por documento antes de qualquer pretraining de produção; o gate atual permanece com zero documentos externos liberados.
3. Aumentar a escala somente depois de dados autorizados e avaliação humana adequada.
4. Repetir a avaliação em um conjunto maior reservado e pontuá-la por revisores humanos independentes.
5. Implantar o serviço e conectar o site somente após existir checkpoint adequado, endpoint HTTPS seguro e política de retenção/distribuição definida.

## Correção da auditoria de prompt — 15/12/2026

Uma revisão posterior do código identificou que a execução histórica descrita acima **não usou exatamente o mesmo formato de prompt** nos dois estágios: `training.train_sft` usava o template de chat (`Você é HARUNEXA`, rótulos de papel e prefixo aberto `HARUNEXA:`), enquanto a implementação então publicada de `training.evaluate_tasks` codificava somente o texto bruto de cada tarefa. Portanto, a afirmação anterior de que treino e benchmark usaram o mesmo formato estava incorreta. As gerações históricas permanecem evidência de baixa qualidade, mas a comparação pareada anterior não é uma avaliação metodologicamente válida do SFT. O avaliador agora usa `training.chat_format.encode_bounded_prompt`, compartilhado com SFT e inferência. É obrigatório repetir as 30 tarefas com o mesmo SHA de tarefas e registrar o novo hash do checkpoint; as notas humanas continuam obrigatórias.

Também foi corrigido o truncamento do contexto: o algoritmo agora preserva o rótulo e o conteúdo mais recente do usuário antes de cortar instruções/histórico antigo. O benchmark não pode ser usado como dado de treino.


## Reexecução após correção do formato de prompt — 15/12/2026

- Workflow: [HARUNEXA private conversational SFT](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49473381022).
- Checkpoint-base: SHA-256 `762152fddb5b6e659cee65381e7be9aa54caca9c92d681f1d01b1bdd19b2ab42`, etapa 120, RoPE/RMSNorm, byte tokenizer, vocabulário 257, contexto 64.
- SFT: 100 passos, CPU, batch 2, learning rate 1e-5, seed 42; os mesmos 9 diálogos de treino e 2 de validação internos e privados.
- Loss de validação de resposta: 3.863604 no passo 10 para 3.814765 no passo 100, em apenas 128 tokens-alvo de duas conversas. É uma redução pequena (aprox. 1,26%) e não prova competência conversacional.
- Checkpoint SFT efêmero: SHA-256 `65b2f05be78ff3710194f6dc6f127c2dd4f44534aee3224b931fa8a42f06f12c`. Nenhum peso foi exportado ou retido.
- Benchmark pareado: 30 tarefas, mesmo arquivo e SHA-256 `96ddfcf741354f47634cd9bbee8a9ffb01c189d23607a081e4ada980f3b16273`, agora enviado com o template de chat e o corte de contexto compartilhados entre SFT, inferência e avaliação.
- Hash do modelo-base na comparação: `762152fddb5b6e659cee65381e7be9aa54caca9c92d681f1d01b1bdd19b2ab42`; hash SFT: `65b2f05be78ff3710194f6dc6f127c2dd4f44534aee3224b931fa8a42f06f12c`.
- Resultado observado: 30/30 respostas do modelo-base e 30/30 respostas do SFT continuaram sendo fragmentos de letras e espaços sem conteúdo em português legível. Todas atingiram o limite de 160 tokens. Os campos de nota humana permaneceram nulos; não foi inventada uma pontuação semântica.
- Artefato de relatório: `harunexa-private-sft-metrics-only` (métricas e respostas pareadas apenas; sem pesos).

**Conclusão da reexecução:** o problema de formato do prompt foi corrigido e treino/benchmark agora usam a mesma representação. A causa principal continua sendo falta de capacidade aprendida nos pesos e insuficiência extrema do conjunto de SFT. A queda pequena de loss não converteu a geração em português legível. Não publicar nem implantar este checkpoint SFT.



## Reexecução corrigida — todos os turnos do lote V2 (15/12/2026, 21:42 UTC)

- Workflow: [HARUNEXA private pt-BR SFT experiment — all assistant turns](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49654297505), executado no commit `44bc9eb86f7cc6635dd4096a134cfc1593fd3b5e`.
- Testes: `test_all_assistant_responses_in_33_dialogues_are_used_losslessly` e `test_all_99_assistant_responses_are_fully_covered_without_loss` passaram; a CI geral e a verificação de PR também passaram.
- Pré-voo: 33 conversas, divisão por grupo de 27 treino / 6 validação; **99 respostas** verificadas (81 treino / 18 validação); 254 janelas de treino e 59 de validação; 1.610 tokens-alvo de resposta na validação; `answer_truncations=[]`; reconstrução exata de todos os tokens e zero perda.
- Base: checkpoint sintético imutável, SHA-256 `ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0`, etapa 120, contexto 64, tokenizer UTF-8 em bytes.
- SFT: 100 passos, CPU, batch 2, learning rate 1e-5, seed 42. A perda de validação de resposta foi 3,891003 no passo 10 e 3,845971 no passo 100, calculada em 1.610 tokens-alvo.
- Checkpoint SFT efêmero: SHA-256 `7ccf5e8564aa0e32192284e79204a7653c2d842229f157249c10122ae8e14e7b`. O arquivo de pesos não foi retido nem publicado; o checkpoint-base original permaneceu intacto.
- Avaliação pareada: mesmo benchmark reservado de 30 tarefas, SHA-256 `96ddfcf741354f47634cd9bbee8a9ffb01c189d23607a081e4ada980f3b16273`, mesmo template de chat e mesmo limite de geração. Foram geradas 30 respostas para a base e 30 para o SFT. Na inspeção dos textos, as saídas continuaram como sequências pseudoportuguesas ilegíveis, sem resposta compreensível às tarefas. Não foi atribuída nota humana independente; o relatório mantém `human_scores=NOT_REVIEWED`.
- Artefato de métricas e avaliações, sem pesos: `harunexa-private-sft-all-turns-metrics-only`, ID `16933716746`.

**Decisão:** o defeito de omissão de turnos foi corrigido e o pipeline SFT completo foi executado sem perda de respostas. Porém, o SFT não transformou o checkpoint sintético de 120 passos em um modelo conversacional. O candidato continua **não aprovado** e não deve ser conectado ao site. A próxima prioridade é o pré-treinamento real com o lote Gutenberg aprovado, mantendo as duas obras inteiras reservadas e o teste final intocado; depois será necessário repetir a avaliação pt-BR e somente então considerar novo SFT.
