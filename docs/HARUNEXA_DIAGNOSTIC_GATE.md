# Gate de diagnóstico antes de novos experimentos de treinamento

**Estado:** protocolo de auditoria. Não declara testes executados nem aprova qualquer checkpoint.

## Regra de bloqueio

Não iniciar outra rodada de pré-treino/SFT, aumentar passos ou trocar o modelo servido até concluir e registrar os diagnósticos abaixo. O candidato Gutenberg BPE-2048/15k já apresentou saídas conversacionais ilegíveis nas 30 tarefas inspecionadas; bits por byte e perda, isoladamente, não demonstram capacidade conversacional. Preservar os artefatos e hashes existentes.

## 1. Baseline imutável

Antes de qualquer alteração:
- registrar commit do código, ambiente, versão de PyTorch, dispositivo, seed e configuração;
- identificar checkpoint, tokenizer, manifesto de dados e todos os SHA-256;
- guardar métricas e gerações existentes sem sobrescrevê-las;
- confirmar qual checkpoint é apenas diagnóstico, qual pode ser carregado em avaliação privada e qual permanece servido;
- manter o serviço público fail-closed (`generation_enabled=false`).

Saída obrigatória: manifesto da auditoria com os caminhos e hashes exatos.

## 2. Arquitetura Transformer

Inspecionar `training/model.py` e os testes correspondentes:
- confirmar dimensões de embedding, número de camadas/cabeças, dimensão por cabeça e compatibilidade com o checkpoint;
- verificar a máscara causal: cada posição só pode atender posições permitidas, nunca tokens futuros;
- verificar RoPE, índices/offsets posicionais e comportamento na janela de contexto;
- verificar RMSNorm, atenção e projeções com tensores finitos;
- comparar logits e tokens gerados com e sem KV-cache, incluindo prefixos incrementais e limites/deslizamento da janela;
- confirmar que carregar um checkpoint incompatível falha, sem conversões ou substituições silenciosas.

Critério: testes numéricos e de equivalência passam antes de alterar a arquitetura. Qualquer diferença deve ser explicada e coberta por teste de regressão.

## 3. Tokenizer, UTF-8 e formato de conversa

Inspecionar `training/tokenizer.py`, `training/fast_tokenizer.py`, `training/chat_format.py` e os metadados do checkpoint:
- verificar que o tokenizer foi aprendido somente no split de treino;
- conferir tamanho real do vocabulário, IDs especiais, EOS e limites dos IDs;
- executar round-trip de texto em pt-BR: acentos, cedilha, pontuação, números, quebras de linha e caracteres Unicode;
- comparar encode/decode do mesmo texto entre treinamento, avaliação e serviço;
- exigir decodificação estrita para saída gerada; bytes inválidos devem produzir erro rastreável, nunca substituição silenciosa por U+FFFD;
- confirmar que o prompt de inferência usa exatamente o formato para o qual o modelo foi treinado, com a ordem correta de turnos, separadores e máscara de loss.

Critério: round-trip e identidade do tokenizer passam para o artefato exato; o serviço rejeita metadados incompatíveis.

## 4. Corpus e autorização

Inspecionar os arquivos reais consumidos pela execução, não apenas os nomes do workflow:
- verificar manifesto, hashes de cada arquivo, proveniência, edição/versão, autoria e finalidade autorizada;
- confirmar revisão documental individual e direitos para cada fonte, tradução e transcrição;
- inspecionar amostras originais e normalizadas, UTF-8, duplicatas, truncamentos, texto corrompido, boilerplate e desbalanceamento;
- medir distribuição de bytes/tokens, comprimento, vocabulário, frequência, proporção de texto em português e cobertura dos domínios;
- confirmar separação por obra/documento/família antes do split; nenhuma obra ou grupo pode aparecer em treino, validação e teste;
- manter validação e teste independentes; não reutilizar conjuntos reservados para selecionar hiperparâmetros.

Critério: o gate fail-closed de autorização aprova os arquivos exatos e todas as contagens/hashes coincidem. Ausência de evidência significa HOLD, não aprovação.

## 5. Treinamento e supervisão

Inspecionar `training/train.py`, preparação de exemplos e checkpoints:
- confirmar alinhamento causal entrada/alvo (token seguinte), EOS e máscara de loss;
- confirmar cobertura integral das respostas e ausência de cortes silenciosos;
- verificar batches, padding, acumulação de gradiente, learning rate, scheduler, clipping, precisão mista e estados de optimizer;
- checar NaN/Inf, gradientes, curva de treino/validação e sinais de overfitting;
- verificar retomada a partir de `.last.pt` e consistência de manifesto/configuração/tokenizer;
- fazer experimento de depuração apenas em cópia isolada, com dados autorizados e validação não reservada.

Critério: processo reproduzível, sem perda de exemplos, sem corrupção de pesos e com métricas interpretáveis. Uma loss menor não aprova a qualidade das respostas.

## 6. Geração e avaliação

Inspecionar `training/serve.py`, o formato de prompt e os parâmetros de decodificação:
- verificar carregamento de checkpoint/tokenizer pareados e hash esperado;
- comparar geração interna e geração pelo endpoint privado com o mesmo prompt;
- testar encerramento por EOS, limite máximo, repetição, contexto longo e recuperação de erros;
- usar prompts pt-BR de validação não reservada, cobrindo instruções, matemática, ciência, programação, factualidade, incerteza e diálogos com vários turnos;
- revisar todas as saídas quanto à legibilidade, correção, coerência, completude, cumprimento de instrução, repetições, conteúdo inventado e UTF-8;
- repetir em comparação cega com a mesma versão do benchmark, mesmo prompt e parâmetros documentados;
- manter respostas de referência e rubricas fora do payload enviado aos modelos.

Critério: avaliação humana independente registra as notas e justificativas. Falhas críticas ou resultados abaixo dos limites previamente definidos bloqueiam a promoção.

## 7. Portões de decisão

| Etapa | Evidência exigida | Decisão se falhar |
|---|---|---|
| Arquitetura | testes causais, RoPE/RMSNorm, KV-cache, checkpoint | corrigir código/testes; não treinar |
| Tokenizer/formato | hashes, round-trip, IDs especiais, alinhamento de prompt | corrigir tokenizer/formato; preservar pesos |
| Dados/direitos | manifesto válido, hashes e revisão individual | HOLD; não usar os dados |
| Treinamento | execução reproduzível, loss/gradientes válidos, exemplos completos | corrigir pipeline; não promover |
| Geração | UTF-8 estrito, prompts e decodificação controlados | corrigir inferência |
| Qualidade | avaliação humana cega em validação e teste independente | não habilitar geração pública |

## 8. Condição de promoção

Somente promover a HARUNEXA quando todos os portões estiverem aprovados com evidências versionadas, os limites de qualidade tiverem sido definidos antes da avaliação final, a revisão humana independente estiver concluída e os direitos dos dados estiverem documentados. A promoção exige decisão explícita e reversível, hash do checkpoint e plano de rollback. Até lá, nenhum checkpoint novo substitui o servido e o serviço público permanece com geração desativada.


## Achados da inspeção estática inicial — 17/12/2026

Esta seção registra somente o que foi conferido no código da branch main, não uma avaliação completa do treinamento nem uma aprovação do modelo.

1. **RoPE / configuração:** `ModelConfig.validate` exigia que `n_embd` fosse divisível por `n_head`, mas não exigia dimensão por cabeça par. A função `apply_rotary_emb` agrupa a última dimensão em pares por `reshape(..., -1, 2)`. Assim, por exemplo, `n_embd=9, n_head=1` poderia passar pela validação e falhar ao executar RoPE. Correção fail-fast e teste de regressão preparados separadamente na PR #33; ainda aguardam CI/revisão e não foram mesclados.
2. **Atenção causal / KV-cache:** existem testes para impedir influência de tokens futuros, comparar logits com cache por token e em blocos e comparar geração com/sem cache após rollover de contexto. Isso é cobertura útil, mas ainda não substitui validar o checkpoint experimental real e seus tamanhos/configurações.
3. **Tokenizer:** o ByteBPE implementa fallback byte-level e `decode` UTF-8 estrito; os testes cobrem acentos, cedilha, emoji, newline, determinismo, save/load e IDs inválidos. Ainda falta vincular esses testes ao tokenizer exato do checkpoint BPE-2048/15k e conferir seu hash/round-trip do artefato real.
4. **Geração versus helper legado:** `training/serve.py` decodifica a saída do serviço com UTF-8 estrito e rejeita bytes inválidos. Já `training/data.py::decode_tokens` usa `errors="replace"`. É necessário rastrear todos os callsites do helper legado e garantir que relatórios ou avaliações offline não escondam bytes inválidos; não foi concluído que isso afete o caminho servido.
5. **Treino:** `sample_batch` constrói pares deslocados de próximo token (`x=data[start:start+block]`, `y=data[start+1:start+block+1]`) e a avaliação de linguagem verifica cobertura de tokens. Isso confirma o alinhamento básico do LM, mas não comprova a adequação do corpus, suficiência de dados conversacionais, qualidade de SFT ou capacidade de seguir instruções.
6. **Formato de conversa:** o serviço usa template de papéis e prompt de sistema definido em `training/chat_format.py`; o pré-treinamento causal usa fluxos de texto. É necessário auditar se as tarefas/diálogos aprovados de SFT fornecem cobertura e volume suficientes para ensinar esse formato, preservando a separação por famílias e os direitos.

**Conclusão:** nenhuma dessas inspeções isoladas explica por completo as saídas ilegíveis do candidato. Não começar outro treino até executar o protocolo completo, terminar o rastreamento de decodificação e validar os artefatos reais de dados/tokenizer/checkpoint. A PR #33 corrige somente a validação de dimensão RoPE; não aprova o modelo nem resolve a qualidade conversacional.


## Resultados executados — 17/12/2026

Esta seção registra os artefatos e execuções efetivamente inspecionados. Ela não altera o estado de aprovação do modelo.

### Artefato Gutenberg BPE-2048/15k

O artifact Actions `16962276592` (run `49712772585`) foi baixado e sua integridade foi verificada:

- ZIP SHA-256: `5788893860e01e3eaaa6ab9208f3e2073c5642964c9c93ae64cdea1c1a92fd3b`.
- Checkpoint SHA-256: `165829c625946c446e42ad46f2fa9fa5c75ba7d8e49d3aea772dc2e88c802bae`.
- Tokenizer externo SHA-256: `42cb1a8afbda12079d2006d6d0969b96a1e6a657d87cb404ae81d991728ac5d5`.
- Checkpoint: 15.000 passos; configuração vocab 2048, contexto 220, 4 camadas, 4 cabeças, largura 128; arquitetura declarada `rope-rmsnorm-v2`; tokenizer `fast-byte-bpe` com vocabulário 2048.
- Tensores do checkpoint são finitos e as formas das matrizes principais correspondem à configuração. O checkpoint incorpora o metadata JSON do tokenizer; a exportação externa possui hash próprio e deve continuar pareada ao mesmo artefato.
- Manifesto da preparação: 12 obras verificadas no registro de direitos, 10 treino / 1 validação / 1 teste; 1.969 / 162 / 159 janelas, respectivamente. Todas as obras registraram preservação da sequência de palavras. Isso é a aprovação documental do lote específico no projeto, não uma liberação geral de outras fontes.

### Resultado de geração

O relatório do mesmo candidato contém 30 tarefas, todas sem nota humana (`manual_score=null`). As amostras inspecionadas não respondem aos pedidos: geram fragmentos literários, repetições e nomes/personagens; portanto, o candidato falha em qualidade conversacional. Métricas de linguagem foram: 1,9634209601 bits/byte na validação e 2,0487421807 bits/byte no teste. Esses valores não anulam a falha no benchmark.

### Rastreamento UTF-8

- `training/data.py::decode_tokens` usava `errors="replace"`.
- Call sites encontrados: diagnóstico de amostras em `training/train.py` e avaliação offline em `training/evaluate_tasks.py`, no caminho de tokenizer byte legado.
- `training/serve.py` já possui decodificação estrita para saída do servidor.
- PR #34 altera o helper legado para UTF-8 estrito e faz o avaliador registrar `invalid_utf8`, offset, motivo e bytes em hexadecimal, sem gerar texto substituto. A PR precisa passar CI antes de ser integrada.

### Arquitetura e treinamento

- Os testes existentes no repositório cobrem causalidade (tokens futuros não alteram logits anteriores), RoPE, RMSNorm, comparação de logits/geração com KV-cache e rollover do contexto.
- PR #33 acrescenta rejeição antecipada de dimensão ímpar por cabeça para RoPE; CI passou, mas a PR permanece separada e não integrada.
- PR #30 passou nos testes CPU de retomada, acumulação e salvamento. O caminho AMP/CUDA ainda não foi executado. A execução Gutenberg deste candidato ocorreu em CPU com configuração de pré-treino documentada; não se deve inferir que AMP foi validado.

### SFT v3 anterior

A execução privada da PR #18 (run `49681087145`) terminou com sucesso técnico: 1.200 conversas, 960 treino / 240 validação e cobertura sem perdas das 3.600 respostas do assistente; o SFT de 600 passos foi executado em uma cópia do checkpoint-base. O relatório permaneceu `EXPERIMENTAL_NOT_APPROVED_FOR_CONVERSATION`, sem revisão humana independente item a item, sem notas humanas, sem exportação de pesos e sem deploy. As saídas base/SFT inspecionadas continuaram fracas; não há aprovação para repetir esse lote ou promover esse SFT.

### Decisão atual

- Auditoria de hashes/configuração do artefato BPE-2048: **concluída**.
- Registro de direitos e isolamento por obra para o lote Gutenberg desta execução: **conferidos**.
- Arquitetura causal/RoPE/RMSNorm/KV-cache: **testes automatizados aprovados**, com correção preventiva de dimensão par aguardando integração.
- UTF-8 no caminho legado offline: **correção preparada na PR #34; aguarda CI**.
- Qualidade conversacional: **reprovada** para o candidato BPE-2048/15k e para o SFT v3 avaliado.
- Comparação cega HARUNEXA × Qwen3 no mesmo dispositivo/parâmetros: **não executada**; o modelo PocketPal do iPhone não está acessível como endpoint de teste nesta execução.
- Novo treinamento e promoção: **bloqueados**. O candidato existente falhou; uma nova rodada sem um conjunto conversacional independente, revisado e autorizado repetiria o problema. Manter o serviço público desativado e os artefatos originais intactos.
