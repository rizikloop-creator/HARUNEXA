# HARUNEXA — resultados do diagnóstico de tokenizadores

## Estado

Diagnóstico concluído no workflow `HARUNEXA tokenizer diagnostics`:
https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49334707065

O diagnóstico **não treinou nenhum modelo de linguagem**. Cada tokenizador foi aprendido somente no conjunto `train.jsonl`; validação e teste foram usados exclusivamente para medir compressão, fragmentação e reconstrução exata.

Direitos do corpus: `PENDING_INDEPENDENT_HUMAN_REVIEW`. Estes resultados não constituem autorização comercial nem autorização para distribuir checkpoints.

## Identidade dos dados e comparabilidade

| Split | Documentos | SHA-256 |
|---|---:|---|
| Treino | 1.583 | `f60f19f8df9917dd808b7da609f4b2a238a32468344a4e6a73a75822b255096a` |
| Validação | 89 | `2542a9cb7f5decea0c4233a54a405ddc63784ff106ea1b2d5a2c3ba4c76aa873` |
| Teste | 72 | `c49afd9c72cbede227ab6dedcd682c896a3ae9772c3490f3def26c5bdb7bc621` |

O SHA-256 do teste coincide com o registrado no benchmark do checkpoint de 5.000 passos. O hash serializado do tokenizador 1.024 também coincide com o tokenizador guardado nesse checkpoint:
`ee18e773eb0049d09247b736ecd5c1a869829ca35464371b1e5354011b4b2fc8`.

## Resultados

Bytes por token (maior é mais compressão); fragmentação indica a fração de unidades separadas por espaços que viraram mais de um token. A amostra de fragmentação foi limitada a 10.000 unidades por split.

| Vocabulário | Treino: bytes/token | Validação: bytes/token | Teste: bytes/token | Fragmentação no teste |
|---:|---:|---:|---:|---:|
| 512 | 2,023916 | 2,053360 | 2,005267 | 72,45% |
| 1.024 | 2,517430 | 2,566055 | 2,489444 | 68,55% |
| 2.048 | 2,944296 | 2,991501 | 2,906002 | 61,59% |

Todos os três tokenizadores reconstruíram exatamente todos os documentos nos três splits. Não houve perda de bytes UTF-8.

No teste, o tokenizador 2.048 precisou de aproximadamente 14,3% menos tokens que o 1.024 para representar os mesmos 540.650 bytes. O 512 é o menos eficiente dos três por essa medida.

## Interpretação correta

- 2.048 é o melhor candidato de eficiência de tokenização entre os três testados.
- Isso **não** prova que um modelo treinado com 2.048 escreverá melhor, terá menor erro ou conversará melhor.
- O benchmark de tokenizador não avalia gramática, coerência, factualidade ou seguimento de instruções.
- Métricas de perplexidade por token de tokenizadores diferentes não devem ser comparadas diretamente. O benchmark já registra bits por byte, que é uma normalização mais útil, mas ainda deve ser acompanhado de avaliação de geração.
- A amostra de fragmentação considera sequências separadas por espaços; pontuação anexada, números e outros grupos também podem entrar na contagem. Não chamar esse valor de avaliação linguística.
- O modelo usa embeddings de token e saída de vocabulário com pesos compartilhados. Passar de 1.024 para 2.048 aumenta a matriz compartilhada em 1.024 × 128 = 131.072 parâmetros, mantendo a largura 128.

## Próxima comparação de modelo — proposta

A execução de 15.000 passos com vocabulário 1.024 continua sendo a referência atual e deve ser finalizada e avaliada antes de começar outra execução de treinamento.

Se os resultados forem válidos, o candidato seguinte será um treinamento do zero com vocabulário 2.048. Para que a janela de contexto em bytes fique aproximadamente equivalente à configuração 1.024/256, usar inicialmente bloco de 220 tokens:

- 1.024 × 256 tokens × 2,489444 bytes/token ≈ 637,3 bytes por sequência.
- 2.048 × 220 tokens × 2,906002 bytes/token ≈ 639,3 bytes por sequência.

Configuração proposta: mesmos arquivos e hashes de dados, 15.000 passos, batch 8, 4 camadas, 4 cabeças, largura 128, dropout 0,1, seed 42, warmup 200, learning rate máximo 0,0003 e mínimo 0,00003, com bloco 220 e vocabulário 2.048. Esse desenho mantém a exposição média em bytes por sequência próxima; não torna os experimentos idênticos em todas as dimensões.

Antes de comparar geração, ajustar/confirmar o protocolo para que as amostras dos dois checkpoints tenham orçamento de saída em bytes semelhante, não apenas o mesmo número de tokens. Aplicar a mesma seleção de prompts de obras reservadas e a mesma rubrica humana sem revelar o nome do checkpoint aos avaliadores, quando possível.

## Critérios para decisão

A decisão não será tomada pela perda de treino isolada. Cruzar:
1. perda de validação e bits por byte no teste, com hashes dos dados e checkpoints;
2. custo, número de parâmetros e velocidade de inferência;
3. amostras de geração com prompts e orçamento de saída comparáveis;
4. pontuação humana de ortografia, gramática, coerência, coesão, naturalidade, repetição e fidelidade ao prompt.

Não iniciar ajuste conversacional enquanto as amostras não passarem os critérios de `training/GENERATION_EVALUATION.md`. O gate continua exigindo revisão humana de todas as amostras e ausência de texto ilegível ou colapso de repetição.
