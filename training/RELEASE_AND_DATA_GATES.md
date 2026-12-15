# Gate de dados, treinamento e publicação — HARUNEXA

**Status: BLOQUEADO para treinamento de produção e publicação de novo checkpoint.**

## Preservação

- Não sobrescrever nem converter os três checkpoints experimentais existentes.
- Manter os dois checkpoints literários de 15k e seus tokenizadores pareados como artefatos de pesquisa; nunca apontá-los para o serviço conversacional.
- Manter o checkpoint sintético de 120 passos como baseline experimental, identificado como não validado para conversação.
- Manter os testes de atenção/KV-cache existentes; qualquer alteração futura exige comparação numérica e de geração com e sem cache.

## Decodificação UTF-8

O serviço deve decodificar estritamente. Bytes inválidos gerados pelo modelo não podem ser substituídos silenciosamente por U+FFFD e apresentados como resposta normal. O endpoint deve rejeitar a saída com HTTP 422 e código `invalid_generated_utf8`, incluindo intervalo de bytes e motivo. Isso é um diagnóstico de geração, não uma correção dos pesos nem um indicador de qualidade linguística.

## Dados de instrução pt-BR

1. Criar exemplos originais, sem copiar obras ou respostas protegidas.
2. Cada exemplo deve ter origem, autor/revisor, data, licença/autorização e hash.
3. Revisar gramática, naturalidade, factualidade, segurança, diversidade e aderência à instrução.
4. Dividir por conversa/família de exemplos, nunca por linhas aleatórias.
5. Manter benchmark reservado em diretório de avaliação, sem incluí-lo no treino.
6. Enquanto houver status `draft_requires_human_review`, os dados não podem alimentar treinamento.

## Direitos e autorização

- O gate de fontes externas continua fechado até aprovação humana documentada por fonte/documento e verificação de licença na fonte primária.
- A autorização para dados sintéticos internos não concede automaticamente direitos de distribuição ou uso comercial dos pesos.
- Não iniciar pretraining ou SFT de produção com dados em HOLD, candidatos, sem identificação ou sem autorização comprovada.

## Avaliação independente obrigatória

Executar benchmark reservado em cinco eixos: português brasileiro, conversação, raciocínio, matemática e seguimento de instruções. Usar pelo menos dois avaliadores humanos independentes, cegos para a identidade do checkpoint, mais verificadores determinísticos para matemática e formato.

Registrar por item: prompt, saída integral, hash do checkpoint, tokenizer, seed, parâmetros, versão do benchmark, nota de cada avaliador e justificativa. Reportar concordância entre avaliadores e adjudicar divergências.

### Gate mínimo proposto para publicação

- Zero saídas com UTF-8 inválido no conjunto de avaliação.
- Nenhuma resposta crítica inventada ou instrução essencial ignorada.
- Média >= 3,5/4 em cada eixo, sem eixo compensar outro.
- >= 90% de acerto em matemática verificável e seguimento de restrições de formato.
- >= 80% de aprovação humana em conversação e português natural.
- Nenhuma regressão material contra a versão publicada nos mesmos testes.
- Auditoria de direitos e proveniência aprovada.
- Reprodutibilidade: hash, configuração, tokenizer e relatório anexados ao artefato.

Esses valores são gates internos conservadores, não certificação externa. Se qualquer condição falhar, o checkpoint permanece experimental e não substitui o serviço publicado.

## Estado atual

- Os três checkpoints experimentais devem permanecer preservados.
- Os checkpoints literários de 15k não são modelos conversacionais.
- O piloto SFT de 100 passos usou apenas 11 diálogos sintéticos (9 treino/2 validação), com 128 tokens de validação; não demonstrou qualidade útil.
- O benchmark `eval/ptbr_capabilities_v1.json` é um rascunho reservado e requer revisão humana antes de ser usado como referência oficial.
- Nenhum novo treinamento é autorizado por este documento.
