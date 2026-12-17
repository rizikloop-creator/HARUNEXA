# Auditoria de causa-raiz — pré-treino Gutenberg BPE-2048

Data da auditoria: 15/12/2026 (horários dos Actions em UTC podem aparecer como 16/12).

## Estado de execução verificado

- O workflow `HARUNEXA approved Gutenberg pretraining — BPE 2048` existe e está ativo.
- A primeira execução observada nesta sequência, run `49687259453`, falhou antes de validar direitos ou iniciar treino. O teste `test_common_voice_local_owner_review_manifest_authorizes_train_split_only` gravava os JSONL com os dois caracteres literais `\\n`, em vez de uma quebra de linha. O leitor recebeu uma linha com JSON concatenado e levantou `JSONDecodeError: Extra data`.
- O fixture foi corrigido em `tests/test_training_authorization.py`.
- A execução subsequente `49690926016` passou pela suíte de regressão, pela validação dos 12 registros de direitos e pela preparação do corpus com preservação da sequência de palavras. No momento desta auditoria, a etapa de treino de 15.000 passos estava em andamento; ainda não há resultado final, checkpoint confirmado ou avaliação desse candidato.
- Os checkpoints históricos BPE-1024/15k e BPE-2048/15k citados em auditorias anteriores não devem ser confundidos com o candidato do lote aprovado de 12 obras. Seus próprios hashes e relatórios são de execuções históricas distintas.

## Dados efetivamente autorizados para esta execução

O manifesto do lote lista 12 obras completas: 10 no treino, 1 na validação e 1 no teste, mantendo obras inteiras reservadas. O workflow valida 12 registros individuais no `rights_registry.tsv`, confere os hashes do manifesto, baixa os textos originais, remove o material da plataforma e compara a sequência de palavras antes/depois da janelação.

A preparação e a validação de direitos passaram na execução `49690926016`. Isso autoriza apenas o lote explicitamente descrito no manifesto. Não libera BC-TEXTO, MEC Livros, Carolina, Common Voice ou qualquer outra fonte em HOLD.

## Configuração do candidato Gutenberg

- Tokenizador: fast byte-level BPE, vocabulário 2.048, treinado somente no split de treino.
- Modelo: decoder-only RoPE/RMSNorm, 4 camadas, 4 cabeças, largura 128.
- Parâmetros: 1.311.872 (contagem derivada da configuração do modelo).
- Contexto: 220 tokens.
- Treino: 15.000 passos, batch 2, AdamW, LR inicial 3e-4, warmup 500, decaimento cosseno, weight decay 0,1, seed 42.
- Execução: CPU no GitHub Actions, timeout de 45 minutos.
- Checkpoint salvo quando a loss de validação melhora; portanto, o passo do checkpoint pode ser anterior ao último passo registrado em métricas.

## Causa-raiz provável das gerações ruins

### O que os testes não apontam como causa principal

- O tokenizer byte-level/BPE tem testes de round-trip para português acentuado.
- A arquitetura causal tem testes de causalidade e comparação de geração com/sem KV-cache.
- Os relatórios históricos indicam UTF-8 válido nas continuações legadas avaliadas, sem caracteres U+FFFD.
- A preparação do lote Gutenberg atual passou na verificação de direitos, hashes e preservação de palavras.

Isso não prova que o modelo aprendeu linguagem; apenas reduz a probabilidade de corrupção básica no caminho de dados, tokenização ou atenção.

### Problemas estruturais encontrados

1. **Escala muito pequena:** aproximadamente 1,31 milhão de parâmetros, contexto 220. É um baseline experimental, não um modelo conversacional de grande escala.
2. **Domínio estreito e antigo:** o lote consiste em literatura clássica de Machado de Assis e Lima Barreto. Não representa português brasileiro contemporâneo, variedade de gêneros, instruções, explicações ou diálogo.
3. **Objetivo de treinamento:** o pré-treino é continuação causal de texto corrido. Não ensina, por si só, a responder perguntas, seguir formatos, recusar inferências indevidas ou manter diálogo.
4. **Formato fora da distribuição:** o benchmark conversacional usa o template de chat `INSTRUÇÕES/USUÁRIO/HARUNEXA`, que não aparece no corpus literário de pré-treino. O resultado desse benchmark mede a ausência de adaptação conversacional, além da qualidade linguística.
5. **Passos não equivalem a capacidade:** 15.000 atualizações em um corpus limitado não garantem domínio de linguagem. Loss e bits por byte devem ser analisados junto com amostras de continuação e revisão humana.

Conclusão provisória: a hipótese mais forte é a combinação de capacidade muito limitada, corpus de domínio estreito e ausência de treinamento conversacional. Não há evidência atual de um defeito fundamental de causalidade ou de mapeamento UTF-8 que explique sozinho o pseudoportuguês.

## Melhorias de pipeline realizadas nesta branch

- Corrigida a quebra de linha no fixture JSONL do teste de autorização Common Voice. A correção altera somente o fixture de teste; não aprova nem utiliza Common Voice como dado de treino.
- O job de pré-treino Gutenberg agora só executa em evento `push`; PRs não disparam treino caro automaticamente. A validação de PR continua no workflow geral de testes.
- Adicionado `training/language_quality.py`: heurísticas conservadoras para marcar respostas vazias, caracteres de substituição, sequências anormais, ausência extrema de palavras funcionais e repetição. A ausência de alertas não é aprovação de fluência.
- `training.evaluate_tasks` passa a incluir diagnósticos linguísticos por amostra e resumo agregado.
- Corrigido o resumo do workflow para registrar o passo real salvo no checkpoint, não o último passo de métricas.
- Adicionado `training.create_blind_review` para gerar pacote de revisão humana sem hash do checkpoint nem respostas de referência.
- Adicionados testes para as heurísticas e para o pacote de revisão cega.

## Gate de publicação

Nenhum checkpoint deste experimento deve ser promovido ao Render automaticamente. Antes de habilitar geração pública:
1. confirmar conclusão e integridade do checkpoint/tokenizador;
2. analisar continuações literárias no split de teste e o benchmark de 30 tarefas;
3. produzir e revisar o pacote cego, mantendo referências e identidade do modelo separadas;
4. exigir avaliação humana de legibilidade, gramática, coerência e seguimento de instruções;
5. manter `generation_enabled=false` se houver pseudoportuguês ou ausência de aprovação.

Este documento não aprova fontes em HOLD nem concede autorização adicional de direitos.
