# HARUNEXA — resultado V6 category-aware, 17/12/2026

## Decisão

**REPROVADO PARA PROMOÇÃO CONVERSACIONAL.** O SFT V6 terminou com sucesso técnico e os testes passaram, mas a geração continua sem qualidade suficiente. Não alterar o checkpoint servido nem habilitar geração pública.

## Artefatos

- Workflow: GitHub Actions run `50144789607` — concluído com sucesso.
- Base: BPE-2048, 15.000 passos; SHA-256 `165829c625946c446e42ad46f2fa9fa5c75ba7d8e49d3aea772dc2e88c802bae`.
- Candidato V6: SHA-256 `8784b0f389b80df730d97e5586470932e308ad5f2bf240f9223eb78f9e4d9732`.
- Candidato: passo total 15.800 (800 passos de SFT); contexto 220; vocabulário 2.048; 4 camadas; 4 cabeças; largura 128; arquitetura RoPE/RMSNorm.
- Última perda de validação de resposta: `3.706113` no passo SFT 800. A perda é métrica de otimização, não prova de capacidade conversacional.

## Qualidade conversacional — mesmas 30 tarefas

| Métrica | Base BPE-2048 | SFT V6 |
|---|---:|---:|
| Tarefas | 30 | 30 |
| Respostas não vazias | 30 | 30 |
| Textos de resposta distintos | 30 | 12 |
| Média de caracteres | 313,7 | 12,1 |
| Mediana de caracteres | 321,5 | 4 |
| Respostas com até 20 caracteres | 0 | 23 |
| Bytes UTF-8 inválidos | 0 | 0 |

A base gera trechos literários incoerentes com as perguntas. O V6 encurtou ainda mais a geração: 19 das 30 respostas automáticas foram exatamente `Não.`. As demais, em geral, foram fragmentos curtos sem relação com a pergunta. Portanto, reduzir a perda de validação não resolveu o colapso de geração.

## Comparação pareada cega — Qwen3 Q8_0

Configuração: modelo `Qwen/Qwen3-0.6B-GGUF:Q8_0`; contexto 220; 128 tokens máximos; temperatura 0,2; top-k 40; top-p 0,95; penalidade de repetição 1,08; mesmo system prompt e mesmos prompts; modo de raciocínio Qwen desativado; ordem A/B aleatória; chave de identidade armazenada separadamente.

Após analisar os pares e a chave privada, as métricas agregadas foram:

| Métrica | HARUNEXA V6 | Qwen3 0.6B Q8_0 |
|---|---:|---:|
| Tarefas pareadas | 30 | 30 |
| Textos distintos | 15 | 30 |
| Média de caracteres | 11,7 | 237,8 |
| Mediana de caracteres | 4 | 233,5 |
| Respostas com até 20 caracteres | 23 | 1 |
| Respostas exatamente `Não.` | 16 | 0 |

O Qwen3 foi claramente mais útil e desenvolvido nesta comparação. **Ele também errou**: por exemplo, respondeu que a Terra é o maior planeta, colocou o Brasil na África e calculou incorretamente o consumo do carro. A comparação não torna o Qwen infalível; mostra que o candidato HARUNEXA atual é muito pior em capacidade conversacional.

A pontuação humana independente dos pares ainda não foi registrada. Os resultados agregados acima são uma análise técnica dos outputs, não um parecer humano independente. A chave A/B permanece separada e não faz parte do artefato para revisores.

## Causa provável e próximo diagnóstico

A V6 corrigiu duas falhas de amostragem: preservou todos os 2.880 turnos de treino e deu massa efetiva igual às categorias, equilibrando aberturas repetidas dentro de cada categoria. Mesmo assim, a geração não melhorou de forma material.

O conjunto autorizado ainda contém respostas com padrões muito repetidos e o pré-treino é estreito. Além disso, a configuração do modelo é muito pequena para competir com um modelo 0,6B: a arquitetura V6 tem aproximadamente 1,31 milhão de parâmetros (embeddings compartilhados, quatro blocos de largura 128). Não é razoável esperar paridade com Qwen3 0.6B apenas aumentando os passos.

A próxima correção não deve ser simplesmente aumentar passos ou taxa de aprendizado. Antes de outro treino, auditar o alinhamento entre mensagens e respostas, o contexto usado em SFT versus inferência, o peso de EOS/stop e a cobertura de exemplos por tarefa; depois produzir um conjunto novo, autorizado, variado e com respostas completas por tarefa. Manter o benchmark final reservado fora do treino.

## Promoção / serviço

Nenhum checkpoint foi promovido. Os dois serviços Render permanecem no checkpoint sintético experimental de 120 passos, vocab 257, contexto 64, hash `ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0`, com `generation_enabled=false`.

A autorização atual cobre treinamento e validação internos privados apenas; não autoriza uso comercial, distribuição de checkpoint, publicação de pesos derivados ou implantação pública. Assim, não publicar o checkpoint V6 no Render nem ativar geração pública. O checkpoint original e os serviços servidos permanecem intactos.

## Artefatos de revisão

- Relatório agregado: este documento.
- Pares A/B sem identidade: `harunexa-sft-v6-category-aware-blind-review`.
- Chave de identidade A/B: artefato privado separado; não compartilhar com revisores cegos.
