# HARUNEXA — plano técnico de qualidade, contexto e avaliação

Este plano separa melhorias de software que podem ser testadas agora de mudanças que exigem novo treinamento e um corpus aprovado. Nenhuma alteração neste documento aprova dados ou declara um modelo pronto.

## Estado de referência

- O núcleo atual é um Transformer decoder-only com atenção causal via PyTorch SDPA.
- A configuração-base versionada usa janela de 128 posições, 4 camadas, 4 cabeças e dimensão 128.
- A janela faz parte da arquitetura/checkpoint. Alterar apenas `training/config.json` não amplia um checkpoint já treinado.
- A geração anterior usava temperatura e top-k. Esta branch acrescenta top-p e penalidade de repetição como controles de amostragem; eles não ensinam gramática nem substituem SFT.
- Memória local é explícita e persistida no navegador. Ela não é aprendizado dos pesos do modelo.
- O índice de conhecimento local só aceita registros com status aprovado e proveniência; aprovação de licença continua sendo uma decisão externa e documentada.
- Revisão automática do texto é estrutural. Não prova correção factual, semântica ou jurídica.

## Sequência de trabalho

### 1. Geração e qualidade linguística
1. Congelar checkpoint, tokenizer, configuração e hash.
2. Rodar o mesmo conjunto de prompts com os mesmos seeds.
3. Comparar parâmetros de geração: temperatura, top-k, top-p e repetition penalty.
4. Revisar fluência, gramática, coesão, pertinência, repetição e obediência à instrução por avaliadores humanos.
5. Não ajustar decoding para mascarar um modelo que ainda não aprendeu padrões linguísticos.

### 2. Memória e continuidade
- Manter memórias explícitas, pesquisáveis, apagáveis e com limite.
- Recuperar por correspondência de termos, relevância e recência; inspecionar falsos positivos.
- Selecionar mensagens recentes com orçamento de contexto, preservando a pergunta mais recente.
- Tratar memórias como contexto potencialmente desatualizado, não como verdade absoluta.

### 3. Raciocínio e planejamento verificáveis
- Planos devem registrar objetivo, etapas, status e transições permitidas.
- Toda conclusão de etapa precisa corresponder a uma ação/teste observado.
- Avaliar decomposição de tarefas, cálculo, identificação de premissas, incerteza e consistência.
- A aplicação pode apresentar justificativas resumidas e verificações, não cadeia privada de pensamento.

### 4. Recuperação com fontes
- Indexar somente material aprovado após revisão humana de origem, licença, integridade e escopo.
- Cada registro deve guardar ID, título, conteúdo, fonte, URL HTTPS, licença e status.
- A busca lexical retorna trechos e IDs. O modelo só pode citar IDs efetivamente recuperados.
- Se não houver fonte adequada, responder que a evidência está ausente. Não fabricar bibliografia.
- A busca semântica com embeddings fica como etapa posterior, com avaliação separada de recall@k e precisão@k.

### 5. Contexto e Transformer
- A janela de 128 posições é insuficiente para conversas longas, sobretudo com tokenizer byte-level.
- Experimentos propostos para novos checkpoints: 256, 512 e 1024 posições, mantendo tokenizer, dados e demais hiperparâmetros constantes.
- Cada experimento exige novo checkpoint, hash, perfil de memória/latência e avaliação em teste isolado.
- Aumentar janela aumenta custo de atenção e não garante qualidade. Não alterar dimensão posicional de checkpoint existente sem plano de migração validado.
- SDPA já usa a implementação otimizada disponível no PyTorch. KV cache, RoPE/positional scaling ou outras mudanças arquiteturais exigem implementação e testes próprios; não estão declaradas como concluídas.

### 6. Portão de avaliação
Executar antes/depois no mesmo split congelado:
- bits por byte em dados de validação/teste comparáveis;
- eficiência de contexto e taxa de truncamento;
- tokens/segundo, latência p50/p95 e memória máxima;
- avaliação humana de fluência, gramática, coerência, instrução, raciocínio, incerteza e groundedness;
- recuperação: precision@k, recall@k, MRR e taxa de citação correta;
- regressões: repetições, respostas vazias, alucinação de fontes e perda de contexto.

## Como executar a avaliação humana

```bash
python -m training.evaluate_tasks \
  --checkpoint checkpoints/SEU_CHECKPOINT.pt \
  --tasks data/evaluation/ptbr_quality_v1.jsonl \
  --output evaluation/ptbr-quality-report.json \
  --device auto --seed 42
```

O relatório gerado deixa `manual_score` vazio. Dois revisores devem pontuar cada critério em escala 0–4 e registrar divergências. Não converter automaticamente esse escore em aprovação de checkpoint.

## Rubrica humana (0–4)

- 0: incorreto, irrelevante ou inventa fatos/fontes.
- 1: falhas graves; atende pouco ao pedido.
- 2: parcialmente correto; lacunas ou problemas de clareza.
- 3: correto e claro; pequenas falhas.
- 4: completo, natural, coerente, verificável e dentro do escopo.

Registrar também: fluência, gramática, coerência, seguimento de instrução, fundamentação, incerteza adequada e repetição. A média não substitui a inspeção de erros críticos.

## Restrições
- Não treinar com registros HOLD, sem identificação, sem licença verificada ou sem aprovação humana.
- Não misturar o conjunto de avaliação ao treino ou à seleção de hiperparâmetros.
- Não comparar perplexidade por token entre tokenizadores diferentes como critério decisivo.
- Não declarar capacidades com base em smoke tests sintéticos.
