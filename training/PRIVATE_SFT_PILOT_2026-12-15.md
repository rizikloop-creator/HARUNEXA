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

