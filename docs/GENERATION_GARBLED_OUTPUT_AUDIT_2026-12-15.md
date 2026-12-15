# Auditoria da geração incoerente — 15/12/2026

## Conclusão executiva

A resposta ilegível não foi causada por um erro único de CSS ou pela ausência da API. A API carregou e executou um modelo próprio. O problema principal é a qualidade dos pesos: o serviço público estava usando um checkpoint de demonstração com apenas 120 passos, treinado em um conjunto sintético minúsculo, com vocabulário byte-level de 257 IDs e contexto de 64 tokens. Esse checkpoint não foi treinado para diálogo e nunca passou por validação conversacional.

A camada byte-level aceita todos os bytes UTF-8, mas o modelo pode gerar sequências de bytes que não formam texto UTF-8 válido. O decodificador do serviço substitui essas sequências por U+FFFD, que aparece no navegador como caracteres de substituição. Isso é um sintoma da geração inválida do modelo, não evidência de que o mapeamento byte+1/ID esteja trocado.

## Checkpoint público atual

- SHA-256: `ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0`
- Origem: release experimental `harunexa-synthetic-smoke`
- 120 passos de pré-treinamento sintético
- Arquitetura: RoPE/RMSNorm, 2 camadas, largura 64
- Tokenizer: UTF-8 byte-level, vocabulário 257
- Contexto: 64 tokens
- SFT: 0 passos
- Estado reportado pela API: `not_conversation_validated`, `experimental=true`

O arquivo baixado pelo Render tem 1.794.257 bytes e o SHA-256 foi verificado antes do carregamento. O serviço confirma `ready=true` e `provider=own-model`. Isso comprova carregamento e inferência, não qualidade linguística.

## Tokenização, decodificação e janela de contexto

O tokenizer byte-level usa o mapeamento UTF-8 byte + 1, reservando ID 0 para EOS. O caminho inverso remove 1 de cada ID e remonta os bytes. Esse mapeamento é coerente com os testes de round-trip do repositório.

O serviço usa `decode(errors="replace")` para não interromper a resposta quando o modelo gera bytes inválidos. Assim, sequências inválidas aparecem como caracteres de substituição. O modelo atual tem pouquíssimos passos e pode amostrar bytes arbitrários.

Também havia um problema de truncamento: quando a conversa excedia a janela de 64 tokens, o prompt byte-level era cortado em posições arbitrárias, potencialmente no meio de acentos ou emojis. Corrigimos o caminho de byte-level para ajustar os cortes a limites UTF-8 válidos. Isso elimina entradas de prompt com fragmentos de caractere, mas não transforma pesos subtreinados em um modelo conversacional.

## Recuperação dos checkpoints históricos de 15 mil passos

Os dois artefatos originais e seus tokenizadores pareados foram baixados dos artefatos do GitHub Actions. Os hashes abaixo foram conferidos nos arquivos recuperados e também correspondem ao manifesto de validação.

| Artefato | Checkpoint SHA-256 | Tokenizer SHA-256 | Vocabulário / contexto |
|---|---|---|---|
| Machado BPE-1024, 15k | `a7633f4e78db071cf0531d785339ddab3cd7005f2b3f6ad3b4ae7c3dfcd9d356` | `b38549fde87aed1a91070f9c94873435b760a871c0c3ac1854e6be393cef6b69` | 1.024 / 256 |
| Machado BPE-2048, 15k | `3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35` | `7cda5c5756bc3f6748fb90cdef3bf72e70f7739ad4dfe0edcb1f9a505562f0a1` | 2.048 / 220 |

Ambos são checkpoints da arquitetura antiga `legacy-layernorm-learned-position-v1`, com 4 camadas, 4 cabeças e largura 128. Os 37 tensores de cada checkpoint foram verificados como finitos. A validação automatizada confirmou SHA-256, identidade do tokenizer embutido e do sidecar, round-trip do tokenizer, carregamento estrito do state_dict, forward e execução de geração.

**Eles não são substitutos prontos para o checkpoint público atual.** Foram treinados para continuação literária em textos de Machado de Assis, não para seguir instruções. Nos testes conversacionais em português, ambos produziram saídas sem resposta útil — nomes de personagens, fragmentos literários e sequências incoerentes. A avaliação tinha 6 tarefas e notas humanas nulas; portanto, não existe aprovação de qualidade.

### Comparação de perplexidade

Os relatórios literários históricos informam aproximadamente 1,8907 bits por byte para BPE-1024 e 1,8507 bits por byte para BPE-2048. Perplexidade por token não deve ser comparada entre tokenizadores de tamanhos diferentes. Mesmo a pequena diferença em bits por byte não demonstra capacidade conversacional; os exemplos gerados continuam fracos e a revisão de qualidade não aprovou nenhum deles.

### Restrição de direitos

A proveniência do corpus de Machado registra `PENDING_INDEPENDENT_HUMAN_REVIEW`. O cartão da fonte declara CC0, mas a própria auditoria não considera essa declaração prova jurídica suficiente para treinamento, uso comercial ou distribuição dos pesos. Por isso, o workflow de treinamento dessa fonte está deliberadamente bloqueado. Os checkpoints foram recuperados e inspecionados, mas não foram promovidos, retreinados, publicados nem conectados ao Render.

## Atenção e KV-cache

A arquitetura atual RoPE/RMSNorm tem testes que comparam:
- logits do forward completo com decodificação token a token usando KV-cache;
- decodificação em blocos com forward completo;
- sequência gerada com cache e sem cache;
- reinício do cache ao ultrapassar a janela de contexto;
- invariância dos logits passados quando tokens futuros são alterados.

Esses testes passaram no CI. A arquitetura histórica LayerNorm/posições aprendidas é carregada por uma classe de compatibilidade separada e não usa o KV-cache novo. Não encontramos evidência de que o KV-cache explique a resposta ilegível do checkpoint público de 120 passos.

## SFT: auditoria e resultado real

O pipeline conversacional atual usa o mesmo formato de chat da inferência, mascara os tokens do prompt para calcular loss apenas na resposta do assistente, separa treino/validação por grupos de conversa e rejeita dados sem aprovação de direitos e revisão humana. O SFT escreve um checkpoint novo, sem sobrescrever o original.

O piloto privado existente usou 9 conversas sintéticas aprovadas para treino e 2 para validação, com 100 passos. A validação tinha apenas 128 tokens-alvo. A loss de resposta caiu de 3,8623 para 3,8140, uma melhora pequena. Na comparação pareada de 30 tarefas pt-BR, as respostas do modelo base e do SFT continuaram sendo sequências incoerentes; todas as notas humanas permaneceram nulas. O checkpoint SFT foi efêmero, não exportado e não retido.

O piloto, portanto, prova que o pipeline executa, não que o SFT corrigiu a linguagem. Não se deve aumentar os passos ou publicar pesos com base somente nessa pequena queda de loss.

Foi corrigida uma inconsistência de metadados: o treinador gravava `sft_step`, mas o servidor consulta `sft_steps`. Agora o campo cumulativo `sft_steps` é persistido e tem teste de regressão, incluindo continuação de um checkpoint que já tinha SFT.

## Correções de código já aplicadas

- `training/serve.py`: truncamento do prompt byte-level agora respeita limites UTF-8 quando o contexto fica curto.
- `training/train_sft.py`: metadado cumulativo `sft_steps` agora é gravado corretamente.
- `tests/test_model_service.py`: teste para garantir que acentos/emoji não sejam cortados no prompt byte-level.
- `tests/test_conversational_sft.py`: teste para confirmar que a contagem cumulativa de SFT chega ao checkpoint.
- `src/app.js`: o aviso inicial da página agora é atualizado pelo estado real da API; não fica exibindo “modelo não conectado” quando o health check está saudável.

O CI no commit `91b5bf3ad435448966f372fe66c7af058cd8e991` terminou com **232 testes aprovados**. O teste de truncamento UTF-8 passou. A publicação do GitHub Pages para o mesmo commit também terminou com sucesso. O smoke test HTTP do checkpoint próprio confirmou carregamento e geração, sem atribuir qualidade conversacional.

## O que ainda impede uma nova versão de qualidade

1. Falta um corpus externo pt-BR com autorização documental individual concluída. As fontes pendentes não podem ser usadas para novo pré-treinamento ou distribuição.
2. O SFT privado disponível (9/2 conversas) é pequeno demais para formar um assistente. É necessário ampliar o conjunto com instruções originais/autorizadas, revisão humana e divisão por grupos sem vazamento.
3. A avaliação de 30 tarefas já existe, mas precisa de notas humanas para correção, naturalidade, seguimento de instruções, raciocínio, memória de contexto e honestidade sobre incerteza.
4. Um novo checkpoint só deve ser publicado quando passar nas avaliações de português brasileiro, multi-turno, geração sem corrupção e regressão contra a versão anterior.

**Decisão:** manter o serviço atual identificado como experimental. Não substituir pelos pesos literários de 15k e não declarar o SFT aprovado. O trabalho restante é de dados autorizados e capacidade aprendida, não de ligar mais APIs ou aumentar arbitrariamente o número de passos.


## Correção metodológica posterior — avaliador offline

A primeira execução de `training.evaluate_conversations.py` nos checkpoints legados registrou 0/6 gerações porque `HarunexaEngine.generate` aplicava o bloqueio público a checkpoints não validados. Isso ocorreu antes da amostragem; os erros `EngineConfigurationError` significam que nenhuma resposta foi gerada nessas tarefas. Portanto, a contagem 0/6 não é pontuação de qualidade, nem evidência de que cada checkpoint respondeu mal às seis perguntas.

O fluxo foi corrigido com o parâmetro keyword-only `allow_unvalidated_for_evaluation=True`, usado exclusivamente pelo avaliador offline. A API HTTP chama `generate` sem esse parâmetro e continua bloqueando checkpoints experimentais. O teste de regressão exige que a chamada sem opt-in falhe e que a chamada offline gere a amostra preservando `generation_enabled=false` no health.

A comparação literária independente já gerou três continuações por checkpoint com prompts e seeds iguais. Ambas preservaram UTF-8 válido, mas as amostras lidas apresentaram frases quebradas, pseudoportuguês, concordância instável e diálogo sem continuidade. Essa é uma avaliação qualitativa preliminar das seis amostras, não revisão humana formal cega nem score aprovado. Nenhum dos dois checkpoints foi selecionado para SFT. A nova comparação deve incluir hashes de checkpoint/tokenizador, configuração, avaliação multi-turno real e revisão humana independente.
