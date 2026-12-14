# Plano de avaliação

Nenhum checkpoint será considerado utilizável apenas porque a loss diminuiu.

## Gates obrigatórios
1. **Dados:** licenças e proveniência revisadas; duplicatas; contaminação entre splits; PII e segredos.
2. **Treino:** seed, configuração, hardware, tempo, tokens, checkpoint e logs reproduzíveis.
3. **Linguagem pt-BR:** gramática, compreensão, resumo, paráfrase, perguntas factuais com fonte, instruções de vários passos.
4. **Raciocínio:** aritmética, lógica, código executado em sandbox e casos adversariais.
5. **Confiabilidade:** alucinação, recusa apropriada, prompt injection, robustez a entradas longas e desconhecidas.
6. **Regressão:** comparar com o checkpoint anterior no mesmo conjunto congelado.
7. **Multimodal:** medir ASR e visão isoladamente antes dos testes integrados.

Relatar acurácia por tarefa, taxa de erro, perplexidade quando aplicável, latência p50/p95, memória e limites conhecidos. Conjunto de teste fica fora do treino. Não publicar pontuação sem scripts, versão dos dados e ambiente.

## Benchmark de checkpoint

`training/benchmark.py` percorre o fluxo inteiro de dados em janelas contíguas e determinísticas, contabilizando cada alvo seguinte uma única vez. O relatório inclui SHA-256 do checkpoint e do JSONL, configuração do modelo, passo salvo, ambiente, número de alvos, entropia cruzada média em bytes, perplexidade em bytes e throughput.

Comando:

```bash
python training/benchmark.py --checkpoint checkpoints/harunexa-baseline.pt --data data/processed/test.jsonl --output benchmark-report.json
```

O benchmark é uma medida de previsão do próximo byte. Não mede diretamente qualidade de conversa, conhecimento factual, raciocínio ou segurança. O conjunto `test` deve permanecer congelado e não pode orientar seleção de hiperparâmetros.

## Avaliação de capacidades em pt-BR

O conjunto inicial de fumaça está em `data/evaluation/ptbr_smoke_v1.jsonl`. Ele contém tarefas curtas de compreensão, formato de instruções, resumo, matemática, lógica, conhecimento, calibração de incerteza, resistência a instruções conflitantes, código e segurança.

Gere respostas reproduzíveis para revisão humana:

```bash
python training/evaluate_tasks.py \
  --checkpoint checkpoints/harunexa-baseline.pt \
  --tasks data/evaluation/ptbr_smoke_v1.jsonl \
  --output reports/ptbr-smoke.json \
  --device auto --seed 42
```

O relatório registra SHA-256 do checkpoint e do conjunto, configuração, tokenizer, parâmetros de geração, latência por tarefa, resposta e critérios de revisão. `manual_score` fica vazio deliberadamente: não há pontuação automática nem alegação de acurácia. Um revisor deve avaliar cada resposta contra os critérios e registrar notas. O conjunto é um smoke test pequeno, não representa desempenho geral, não deve entrar no treino e não substitui um teste independente congelado.
