# HARUNEXA — preparação de ajuste conversacional em português brasileiro

**Estado: pipeline implementado; um piloto SFT privado foi executado em 15/12/2026. O modelo ainda não demonstrou qualidade conversacional.**

## O que muda

O pré-treinamento atual ensina continuação de texto literário. Ele não ensina por si só a obedecer instruções, responder diretamente, manter turnos, pedir esclarecimento ou admitir desconhecimento. O SFT ajusta o checkpoint existente com exemplos de conversas e calcula a perda somente sobre os tokens das respostas da HARUNEXA.

O formato de conversa é compartilhado com a inferência em `training/chat_format.py`, para que o texto usado no treino corresponda ao prefixo usado pelo servidor. `training/train_sft.py` carrega o checkpoint existente, preserva arquitetura e tokenizer e grava um **novo** checkpoint. O original nunca é sobrescrito.

## Registro JSONL obrigatório

Cada linha representa uma conversa completa e revisada. Exemplo estrutural (conteúdo ilustrativo, não aprovado para treino):

```json
{
  "id": "ptbr-000001",
  "group_id": "ptbr-topic-0001",
  "language": "pt-BR",
  "messages": [
    {"role": "user", "content": "Explique um conceito em linguagem simples."},
    {"role": "assistant", "content": "Uma explicação clara e correta."}
  ],
  "source_id": "identificador-da-fonte",
  "license": "CC0-1.0",
  "rights_status": "verified_license",
  "rights_evidence_url": "https://exemplo.org/evidencia-da-licenca",
  "training_permission": "yes",
  "commercial_use_permission": "yes",
  "checkpoint_distribution_permission": "yes",
  "attribution_obligations": "Obrigações e forma de cumprimento.",
  "review_status": "approved",
  "reviewer": "identificador-do-revisor",
  "reviewed_at": "2026-12-14"
}
```

O exemplo acima só demonstra o esquema. Ele não é evidência de licença, revisão ou aprovação. O validador recusa licença diferente de `CC0-1.0` ou `Public-Domain`, qualquer permissão que não seja `yes`, estado diferente de `approved`, idioma diferente de `pt-BR`, registros sem revisor/evidência, conversas fora da alternância user/assistant e duplicatas exatas. Os conjuntos de treino e validação também não podem compartilhar IDs, grupos temáticos/conversas relacionadas ou conversas idênticas.

## Conteúdo que o conjunto deve cobrir

- instruções diretas e respostas objetivas;
- perguntas com contexto e instruções com várias etapas;
- diálogos com continuidade de assunto em vários turnos;
- pedidos de resumo, explicação, comparação e transformação de texto;
- matemática e raciocínio com passos verificáveis;
- perguntas factuais com fonte/proveniência e casos em que a resposta correta é admitir incerteza;
- pedidos ambíguos que exigem uma pergunta de esclarecimento;
- situações em que deve recusar ou limitar uma resposta por segurança;
- variações naturais de registro do português brasileiro, sem imitar erros ou expor dados pessoais.

Não incluir conversas privadas, dados pessoais sensíveis, credenciais, conteúdo copiado sem licença ou respostas factuais sem fonte. Separar por conversa/tema antes da divisão; paráfrases da mesma conversa não podem aparecer nos dois splits. Manter um teste final reservado e avaliado por pessoas que não escreveram as respostas do treino.

## Execução — somente depois da aprovação dos dados e dos gates linguísticos

```bash
python -m training.train_sft \\
  --checkpoint checkpoints/harunexa-base.pt \\
  --train data/conversational_ptbr/train.jsonl \\
  --valid data/conversational_ptbr/validation.jsonl \\
  --output checkpoints/harunexa-sft-ptbr.pt \\
  --steps 500 --batch-size 4 --learning-rate 0.00002
```

O treino usa o tamanho de contexto, vocabulário e tokenizer do checkpoint de origem. A perda é calculada apenas nos tokens da resposta e o melhor checkpoint de validação é gravado em outro caminho, com hash do checkpoint-base e hashes dos dados. A perda não prova naturalidade nem capacidade conversacional.

## Portões antes de treinar

1. Aprovar separadamente a qualidade linguística do checkpoint-base — o relatório atual ainda registra palavras deformadas e continuidades incoerentes.
2. Aprovar direitos e proveniência de cada registro; a existência deste pipeline não libera o corpus Machado nem qualquer fonte pendente.
3. Criar e revisar um piloto conversacional original, depois um conjunto maior com diversidade real de instruções e diálogos.
4. Congelar um conjunto de teste independente e avaliar seguimento de instruções, continuidade de turnos, clareza, factualidade, calibração, segurança e regressões na linguagem.
5. Comparar checkpoint-base e SFT com os mesmos prompts; interromper ou reverter se houver regressão relevante.

**Decisão atual:** o código está preparado, mas não há conjunto conversacional pt-BR aprovado nem gate de qualidade linguística aprovado. Portanto, não iniciar treinamento nem publicar pesos novos nesta etapa.


## Resultado do piloto privado — 15/12/2026

Foi executado um piloto com 11 diálogos sintéticos originais autorizados pelo usuário exclusivamente para treinamento privado interno (9 treino / 2 validação por grupo), usando o checkpoint smoke RoPE/RMSNorm de 120 passos, não o checkpoint Machado. O SFT executou 100 passos em CPU e manteve a base intacta. A perda de validação caiu de 3,862293 para 3,813984, medida sobre apenas 128 tokens-alvo. A comparação pareada em 30 tarefas não mostrou português legível nem respostas úteis; as notas humanas permanecem nulas. O checkpoint ajustado foi efêmero e não foi retido/distribuído. Ver `training/PRIVATE_SFT_PILOT_2026-12-15.md`.

**Decisão:** o SFT validou a compatibilidade técnica, mas não constitui um modelo melhor comprovado. Nenhum checkpoint desse piloto deve ser conectado à interface ou distribuído. Ampliar dados e qualidade linguística antes de um novo treinamento.


## Reexecutar o piloto privado

Após integrar este fluxo, abra GitHub Actions → **HARUNEXA private conversational SFT (manual, metrics only)** → **Run workflow**. Informe o ID de uma execução bem-sucedida de `synthetic-smoke-training` e o SHA-256 exato do checkpoint sintético obtido no artefato. A execução valida a autorização de uso interno dos 11 diálogos, roda SFT e comparação pareada. O workflow publica somente métricas/saídas de avaliação; não publica nem retém pesos. Não usar checkpoint Machado ou outro checkpoint com direitos pendentes.
