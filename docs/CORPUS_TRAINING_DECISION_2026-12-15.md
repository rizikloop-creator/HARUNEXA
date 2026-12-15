# HARUNEXA — decisão de corpus e treinamento pt-BR (15/12/2026)

## Estado em uma página

**Decisão de publicação: BLOQUEADA.** A infraestrutura de inferência está funcional, mas o modelo-base de 120 passos e o SFT privado de 100 passos não passaram na avaliação conversacional em português brasileiro. Não publicar nem conectar o checkpoint ajustado.

## Corpus

### O que pode ser usado agora
- 9 diálogos de treino e 2 de validação sintéticos originais, com autorização expressa limitada ao treinamento interno privado. Não autorizam uso comercial nem distribuição de pesos.
- 18 novos diálogos sintéticos em `data/conversations/review_queue/ptbr_multiturn_candidates_v1.jsonl`. São rascunhos e permanecem PENDING; não são dados de treinamento.
- O benchmark fixo de 30 tarefas é somente avaliação e não pode ser incorporado ao treino.

### Fonte externa pt-BR selecionada
Common Voice Scripted Speech 26.0 - Brazilian Portuguese, MDC dataset ID `cmruxo9ew00d3md07veethj6k`, CC0-1.0 conforme o cartão, 3.762 train / 862 dev / 427 test. É fala lida destinada primariamente a ASR e pesquisa linguística, não diálogo ou instrução. O cartão proíbe identificação de falantes e os termos Mozilla proíbem re-hospedar ou redistribuir o dataset e seus extratos.

O dataset não foi baixado nesta execução porque deve ser obtido diretamente pelo MDC. O preparador local `scripts/stage_common_voice_ptbr.py` foi criado e testado; valida hash e filtros, descarta metadados de falante, deduplica entre splits e grava candidatos em estado `PENDING_DOCUMENT_REVIEW`. Ele não fabrica aprovação nem cria manifesto de autorização.

Outras fontes examinadas no catálogo `data/SOURCES.md` permanecem bloqueadas ou condicionadas: Corpus Carolina tem licenças por documento; Wikipédia tem obrigações CC BY-SA; corpora web mistos e agregados não têm proveniência/licença suficientemente clara para este uso; o pacote de livros CC0 exige verificação da obra, edição e tradução por arquivo.

## Correções de treinamento e avaliação

1. SFT, inferência e benchmark passaram a usar `training.chat_format.encode_bounded_prompt`.
2. O corte de contexto preserva a mensagem atual do usuário antes de remover histórico/instruções antigas; byte-level corta em limites Unicode.
3. O benchmark deixou de mandar texto cru e agora monta o prompt canônico de conversa.
4. `sft_steps` cumulativo é salvo corretamente.
5. Os testes cobrem o prompt comum, truncamento UTF-8, máscara de loss só na resposta e metadados SFT.

O CI no commit `c11cc0a25178dc63cca20c4b9edb1b8c34add608` está sendo executado; o commit anterior `fe77f456813876a3e457248b55ed35b37a62c880` passou com 240 testes. A verificação final do commit atual deve ser confirmada antes de qualquer novo release.

## Reexecução de SFT + benchmark de 30 tarefas

Workflow: https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49473381022

- Base: 120 passos, SHA-256 `762152fddb5b6e659cee65381e7be9aa54caca9c92d681f1d01b1bdd19b2ab42`.
- SFT: 100 passos, CPU, batch 2, LR 1e-5, 9 conversas train / 2 validation.
- Loss de validação: 3,863604 no passo 10 para 3,814765 no passo 100, calculada sobre 128 tokens-alvo de duas conversas.
- Checkpoint SFT efêmero: SHA-256 `65b2f05be78ff3710194f6dc6f127c2dd4f44534aee3224b931fa8a42f06f12c`.
- 30 tarefas, mesmo arquivo congelado de avaliação (SHA-256 `96ddfcf741354f47634cd9bbee8a9ffb01c189d23607a081e4ada980f3b16273`).
- As 30 respostas do modelo-base e as 30 respostas SFT continuaram ilegíveis, formadas por fragmentos de letras/espaços. Não há notas humanas; nenhuma qualidade semântica foi aprovada.
- O workflow preservou somente métricas e respostas pareadas. `weights_exported=false`, `weights_retained=false`.

A execução anterior de avaliação tinha usado prompts crus, ao contrário do formato usado no SFT. Essa inconsistência foi corrigida antes da reexecução acima; portanto, a comparação atual é a referência tecnicamente alinhada, embora continue reprovada em qualidade.

## Portões para retreino e publicação

1. Obter o Common Voice v26 diretamente do MDC; não copiar o arquivo para GitHub ou outro mirror.
2. Executar o staging local, revisar privacidade e qualidade e concluir a análise documental exigida pelo gate por registro/documento.
3. Revisar e aprovar manualmente os 18 diálogos candidatos ou substituí-los; só então criar treino/validação por `group_id`, sem vazamento entre splits.
4. Para pré-treino de produção, obter um corpus maior, diversificado e com permissão explícita para treinamento e para o destino pretendido do checkpoint. O Common Voice de 5h57 é complemento, não base suficiente.
5. Treinar novamente a arquitetura com tokenizador pareado, contexto adequado e dados autorizados; avaliar bits por byte entre tokenizadores, eficiência de contexto, perda de validação por resposta e gerações.
6. Pontuar as 30 tarefas com revisores humanos usando a rubrica existente; incluir novas tarefas multi-turno em conjunto separado.
7. Só publicar um checkpoint se qualidade linguística, factualidade, seguimento de instruções, estabilidade multi-turno e permissões de distribuição estiverem aprovadas.

Não reduzir os portões de direitos para acelerar a execução. Não promover o checkpoint de 120 passos ou os antigos checkpoints literários de Machado como substitutos conversacionais.