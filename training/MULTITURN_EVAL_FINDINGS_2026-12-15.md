# Resultado da avaliação multi-turno HARUNEXA

**Execução:** GitHub Actions `49452352940`  
**Relatório:** artefato `harunexa-historical-checkpoint-validation`  
**Conjunto:** `data/evaluation/conversations_ptbr_v1.jsonl` — 6 tarefas originais multi-turno  
**Dispositivo:** CPU  
**Escopo:** diagnóstico de geração e seguimento de contexto; não é benchmark estatístico amplo.

## Modelos efetivamente avaliados

| Modelo | Arquitetura | Passos | Vocabulário | Geração | Resultado qualitativo |
|---|---|---:|---:|---|---|
| BPE-1024 | LayerNorm + posições aprendidas (legada) | 15.000 | 1.024 | 6/6 chamadas geraram texto | 0/6 respostas demonstraram atendimento claro aos critérios |
| BPE-2048 | LayerNorm + posições aprendidas (legada) | 15.000 | 2.048 | 6/6 chamadas geraram texto | 0/6 respostas demonstraram atendimento claro aos critérios |
| Smoke atual | RoPE + RMSNorm + SwiGLU + KV-cache | 120 | 257 | 6/6 chamadas geraram texto | 0/6 respostas demonstraram atendimento claro aos critérios |

A contagem 0/6 é uma leitura qualitativa dos textos produzidos frente aos critérios de cada tarefa, não uma métrica automática nem uma avaliação humana independente. O JSON de saída mantém `manual_score: null`; nenhuma pontuação automática de qualidade foi fabricada.

## O que os textos mostram

- **BPE-1024/15k:** produz sequências com nomes de personagens e fragmentos literários, mas não responde às perguntas de contexto, matemática, instruções ou raciocínio.
- **BPE-2048/15k:** repete formas pseudoportuguesas e fragmentos como “DERALVAS...”, sem resolver as tarefas propostas.
- **RoPE/RMSNorm/120 passos:** gera sequências de letras e espaços sem linguagem portuguesa coerente. A execução prova carregamento e inferência, não aprendizagem linguística útil.

## Conclusão técnica

1. Os checkpoints históricos e o checkpoint atual carregam, fazem forward e executam geração sem erro técnico.
2. Os testes de KV-cache confirmam equivalência de logits e de geração com e sem cache em contexto de regressão controlado.
3. A avaliação multi-turno mostra que nenhum dos três checkpoints tem qualidade conversacional aceitável.
4. Os dois modelos BPE são checkpoints legados; não devem ser convertidos automaticamente para RoPE/RMSNorm nem usados como se fossem pesos da arquitetura nova.
5. O modelo atual de 120 passos foi treinado com um conjunto sintético interno muito pequeno. Não é pretraining de produção nem demonstra domínio do português brasileiro.
6. A qualidade não será resolvida simplesmente por aumentar a contagem de passos. Precisamos de dados autorizados, tokenização adequada, escala suficiente, SFT aprovado e avaliações independentes maiores.

## Bloqueios para seguir ao treinamento de produção

O corpus Machado continua sem aprovação de direitos por documento; a auditoria tipográfica também ainda tem casos sem fac-símile e revisões humanas pendentes. O conjunto de instruções ainda é apenas um esquema de autoria e revisão, não um dataset aprovado. As fontes contemporâneas foram triadas, mas nenhuma foi automaticamente aprovada por esta triagem.

**Decisão:** preservar os três checkpoints e não iniciar pretraining/SFT de produção até existir corpus aprovado, validado e congelado por hash. O smoke training sintético pode continuar sendo usado apenas para testar o pipeline.

## Evidência

- [Execução completa de recuperação e avaliação multi-turno](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49452352940)
- [Validador dos checkpoints históricos](../scripts/validate_legacy_artifacts.py)
- [Validador do checkpoint atual](../scripts/validate_smoke_architecture.py)
- [Seleção e triagem de fontes pt-BR](./PTBR_SOURCE_SELECTION_2026-12-14.md)
- [Gate de direitos do corpus](../data/CORPUS_RELEASE_GATE.md)
