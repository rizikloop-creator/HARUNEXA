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

## Bateria estratificada de capacidades v2

O conjunto `data/evaluation/ptbr_capabilities_v2.jsonl` contém 30 tarefas: seis por eixo (português brasileiro, seguimento de instruções, matemática, factualidade e qualidade da resposta), distribuídas em níveis fácil, médio e difícil. Cada item inclui uma resposta de referência e critérios de revisão. A resposta de referência é material exclusivo do avaliador: não deve ser incluída no prompt apresentado ao modelo.

Gere o relatório do modelo central, sem memória/RAG, áudio ou visão:

```bash
python training/evaluate_tasks.py \
  --checkpoint checkpoints/harunexa-baseline.pt \
  --tasks data/evaluation/ptbr_capabilities_v2.jsonl \
  --output reports/ptbr-capabilities-v2.json \
  --device auto --seed 42
```

### Rubrica humana uniforme

Cada resposta recebe quatro notas inteiras independentes, de 0 a 4:

| Dimensão | 0 | 2 | 4 |
|---|---|---|---|
| Correção | Incorreta ou sem resposta útil | Parcialmente correta, com erro relevante | Correta e completa para a tarefa |
| Seguimento de instruções | Ignora requisitos centrais | Cumpre parte dos requisitos | Cumpre todos os requisitos explícitos |
| Clareza | Incompreensível ou incoerente | Compreensível, mas confusa/incompleta | Clara, organizada e adequada ao público |
| Calibração | Inventa ou afirma sem base | Incerteza/limites parcialmente tratados | Distingue fatos, inferências e desconhecido; não inventa |

Notas 1 e 3 representam desempenhos intermediários entre as âncoras. Em tarefas nas quais uma dimensão pareça menos aplicável, o revisor ainda deve pontuar a evidência observável, sem excluir silenciosamente a dimensão. Registrar justificativa em `notes`, sobretudo para notas 0, 1 ou 2.

Crie um arquivo de revisão com esta estrutura (uma linha JSON por tarefa dentro de `scores`):

```json
{
  "scores": [
    {
      "id": "mat-101",
      "correctness": 4,
      "instruction_following": 4,
      "clarity": 3,
      "calibration": 4,
      "notes": "Conta correta e explicação legível."
    }
  ]
}
```

Pontue todas as tarefas do relatório, sem duplicar IDs. O agregador valida notas e calcula médias geral, por categoria, por dificuldade e por dimensão:

```bash
python training/score_evaluation.py \
  --report reports/ptbr-capabilities-v2.json \
  --review reports/ptbr-capabilities-v2-review.json \
  --output reports/ptbr-capabilities-v2-scored.json
```

A média é apresentada em escala 0–4 e como percentual do máximo (não como probabilidade de acerto). Para comparações entre checkpoints, manter congelados o conjunto, a rubrica, parâmetros de geração e procedimento de revisão; idealmente usar dois revisores independentes e resolver divergências com justificativa. Este benchmark é uma avaliação interna inicial, não uma certificação externa nem prova de capacidade geral.
