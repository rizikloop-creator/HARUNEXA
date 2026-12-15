# HARUNEXA — auditoria do pré-treinamento e do checkpoint de 15 mil passos

**Data:** 14 de dezembro de 2026  
**Escopo:** rastreabilidade do corpus, qualidade textual, checkpoint, tokenização e sensibilidade ao contexto.  
**Regra:** nenhum novo treinamento; nenhum peso alterado; nenhum checkpoint exportado.

## Resultado executivo

O problema observado não é explicado apenas pelo formato de conversa nem por falta de passos. O checkpoint foi treinado como modelo causal de continuação literária, em um corpus estreito de obras associadas a Machado de Assis. Não foi pré-treinado em uma mistura ampla de português brasileiro contemporâneo, perguntas, respostas, instruções e diálogo. A rede também é muito pequena para sustentar a expectativa de assistente geral: aproximadamente 1,60 milhão de parâmetros, quatro camadas, dimensão 128 e contexto de 220 tokens.

A evidência aponta para uma combinação de **desalinhamento entre o corpus e o objetivo de assistente**, **capacidade muito limitada** e **problemas pontuais de qualidade/normalização do texto**. Os testes não permitem atribuir causalidade isolada a cada fator. Não há base para simplesmente aumentar passos ou vocabulário.

## 1. Identidade e configuração do checkpoint

- Execução de origem: [GitHub Actions run 49357861173](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49357861173)
- Artefato original: harunexa-machado-bpe2048-context220-15k
- SHA-256: 3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35
- Passo: 15.000
- Parâmetros: 1.603.328
- Arquitetura: decoder-only causal Transformer; 4 camadas; 4 cabeças; dimensão 128; dropout 0,1.
- Contexto: 220 tokens.
- Tokenizer: fast byte-level BPE, vocabulário 2.048, frequência mínima 2, fallback de bytes UTF-8.
- Treino: CPU; seed 42; batch 8; AdamW; learning rate inicial 0,0003; warmup 200; mínimo 0,00003; weight decay 0,01; avaliação a cada 500 passos.

A contagem de parâmetros foi calculada a partir dos tensores do checkpoint. O arquivo foi carregado em modo somente leitura e o SHA-256 foi verificado.

## 2. Origem e composição do corpus

Fonte identificada no manifesto do treino: [ronenfilho/machado-de-assis-corpus](https://huggingface.co/datasets/ronenfilho/machado-de-assis-corpus). O arquivo bruto usado no importador tem SHA-256 482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0.

| Indicador | Resultado |
|---|---:|
| Documentos aceitos | 1.744 |
| Documentos rejeitados | 49 |
| Grupos de obras | 443 |
| Palavras no manifesto | 2.374.758 |
| Caracteres | 13.757.074 |
| Wikisource | 1.732 |
| Project Gutenberg | 12 |
| Treino / validação / teste | 1.583 / 89 / 72 |

O importador fixa o catálogo Wikisource a um commit, valida URLs HTTPS, exclui títulos identificados como traduções, rejeita textos menores que 200 caracteres, remove duplicatas textuais exatas e agrupa capítulos pelo título normalizado da obra para separar treino, validação e teste. A auditoria textual anterior reportou zero vazamento de IDs de documento e zero duplicatas exatas entre divisões.

**Limite de escopo:** é um corpus literário centrado em Machado de Assis, composto majoritariamente por registros do Wikisource. Os metadados do importador marcam o idioma como pt, não como pt-BR. O conjunto não representa uma amostra ampla do português brasileiro atual nem um conjunto de instruções conversacionais.

## 3. Qualidade e higiene do texto

A auditoria de qualidade anterior sinalizou 402 de 1.744 documentos (23,05%). Os sinalizadores podem se sobrepor; suas contagens não devem ser somadas como documentos distintos.

| Sinalizador | Treino | Validação | Teste |
|---|---:|---:|---:|
| Documentos curtos | 284 | 9 | 7 |
| Caracteres de controle | 62 | 2 | 0 |
| Tokens misturando letras e números | 30 | 4 | 2 |
| Repetição alta de quadrigramas | 6 | 0 | 0 |
| Muitas frases muito longas | 14 | 0 | 1 |
| Entidades HTML | 1 | 0 | 0 |

Os caracteres de controle encontrados incluem U+0092, U+0093, U+0094, U+0096 e U+0097. Isso sugere artefatos de codificação/transcrição que merecem tratamento específico. A quantidade de documentos sinalizados como curtos também recomenda revisão da segmentação. Os sinalizadores são heurísticos, não avaliação humana de cada documento.

O corpus contém grafia histórica e convenções literárias. Isso é pertinente ao material-fonte, mas contribui para o desalinhamento quando se espera que o modelo responda espontaneamente em português brasileiro contemporâneo. Não se deve modernizar silenciosamente obras históricas; as coleções e objetivos de treino devem ser separados por domínio e registro.

## 4. Curva de treino e teste reservado

- Passo 500: loss de treino 5,3770; validação 5,4363.
- Passo 8.000: loss de treino 3,7228; validação 3,9718.
- Passo 15.000: loss de treino 3,5384; validação 3,8107.
- Melhor loss de validação: 3,8107 no passo 15.000.
- Teste reservado: 186.117 alvos BPE; entropia cruzada média de 3,7264 nats/token; 1,8507 bits/byte em 540.650 bytes.

Treino e validação caem ao longo da execução, com diferença final de aproximadamente 0,272 nats/token. Isso não mostra, por si só, padrão claro de overfitting severo. A métrica mede previsão do próximo token no domínio literário; não mede qualidade conversacional, factualidade nem obediência a instruções.

## 5. Comparação de tokenizadores disponível

Há dois checkpoints de 15 mil passos, produzidos com o mesmo corpus e o mesmo arquivo de teste (SHA-256 c49afd9c72cbede227ab6dedcd682c896a3ae9772c3490f3def26c5bdb7bc621):

| Modelo | Vocabulário | Contexto | Alvos no teste | Bytes/token aproximado | Bits/byte |
|---|---:|---:|---:|---:|---:|
| BPE-1024 | 1.024 | 256 | 217.248 | 2,489 | 1,8907 |
| BPE-2048 | 2.048 | 220 | 186.117 | 2,905 | 1,8507 |

No mesmo conjunto de bytes, BPE-2048 representa o texto com cerca de 14,3% menos tokens. Seu resultado de bits/byte é aproximadamente 2,1% menor. **Mas a comparação não isola o tokenizer:** os contextos dos modelos são diferentes (256 versus 220), embora ambos usem a mesma arquitetura-base e 15 mil passos. Portanto, não se deve declarar BPE-2048 vencedor de qualidade linguística com base nesses números. Perplexidade por token não foi usada para escolher entre tokenizadores.

Para isolar o efeito de tokenização será necessário, em experimento futuro, contexto comparável também em bytes, mesma divisão, orçamento equivalente de dados/compute e avaliação humana pareada. Isso exigiria treinamento novo; não foi feito nesta auditoria.

## 6. Teste controlado de contexto no mesmo checkpoint

Foi executada uma comparação somente de inferência com o checkpoint BPE-2048 original, sem otimização de pesos. O contexto 110 reutiliza os mesmos pesos e as primeiras 110 posições aprendidas; o comparador 220 usa o contexto nativo. Foram usados três prefixos de obras do teste reservado, com as mesmas seeds por amostra, temperatura 0,8, top-k 40 e até 96 tokens gerados.

Resultado: nenhum dos dois contextos produziu continuidades linguisticamente consistentes. Em “Maria Cora/I”, as respostas compartilham fragmentos iniciais, mas ambas se degradam; em “Casada e Viúva”, ambas geram construções malformadas; em “As ondinas (1864)”, 220 tende a produzir mais fragmentos pseudo-poéticos, enquanto 110 gera diálogo também incoerente. A amostra é pequena e não sustenta um ranking geral entre contextos.

**Conclusão:** ampliar de 110 para 220 tokens, sozinho, não resolveu a coerência. O contexto não parece ser o principal bloqueio demonstrado por esta amostra. A janela de 220 ainda é curta para conversas extensas.

## 7. Capacidade do modelo-base

Com 1,60 milhão de parâmetros, 4 camadas, largura 128 e contexto 220, o modelo tem capacidade muito restrita para aprender simultaneamente sintaxe, semântica, conhecimentos gerais, instruções, manutenção de contexto e estilo conversacional. Isso é uma limitação estrutural clara em relação à ambição de um assistente geral. Entretanto, os testes atuais não quantificam quanto da falha vem da arquitetura e quanto vem do corpus; não foi treinado um modelo maior de controle.

O SFT privado anterior usou apenas 9 conversas de treino e 2 de validação, e os resultados foram ruins mesmo após corrigir o formato de prompt. Aquele piloto não fornece dados suficientes para superar as limitações do pré-treino e do modelo-base. Não justifica aumentar passos às cegas.

## 8. Decisões e critérios seguintes

1. **Não aumentar agora passos, vocabulário ou tamanho do modelo.** A auditoria identificou primeiro um desalinhamento de dados e uma limitação de capacidade.
2. **Manter o corpus Machado em coleção literária separada.** Não descartar automaticamente obras históricas, mas não tratá-las como corpus representativo de assistente moderno.
3. **Revisar os 402 documentos sinalizados**, priorizando caracteres de controle, artefatos de OCR/transcrição e segmentação de documentos curtos. Preservar originais e transformações rastreáveis.
4. **Manter direitos em HOLD.** O manifesto registra CC0 como declaração do publicador e marca a decisão de direitos como PENDING_INDEPENDENT_HUMAN_REVIEW. Não é aprovação legal para treino comercial nem distribuição de pesos.
5. **Preparar avaliação pt-BR separada** com instruções, diálogo, perguntas factuais, explicações, resumos, código e seguimento de contexto, com respostas de referência e revisão humana.
6. Antes de qualquer novo treino, exigir amostra aprovada, divisão por documento/obra, bits por byte, eficiência de contexto em bytes, comparação humana de saídas e manifesto de proveniência.

## 9. Limitações e reprodutibilidade

- A comparação de contexto 110/220 usa apenas três amostras.
- A comparação BPE-1024/BPE-2048 é observacional e confunde vocabulário com contexto (256 versus 220).
- O benchmark de teste mede next-token prediction no domínio literário, não capacidade conversacional.
- A revisão de 402 documentos usa heurísticas automatizadas; os casos precisam de revisão humana antes de qualquer decisão de limpeza/aprovação.
- Direitos autorais e direitos de edição/transcrição permanecem sob revisão humana independente.
- O workflow criado para repetir a auditoria no runner falhou ao baixar o artefato antigo com erro Bad credentials. O código passou na verificação geral de compilação/testes do repositório, mas a execução integral desse workflow não foi concluída. Os resultados aqui vêm dos artefatos/relatórios existentes e da comparação local de inferência com o checkpoint original.
- Não houve novo treinamento, alteração de pesos, publicação de checkpoint ou distribuição de dados integrais.

## Referências internas

- [Checkpoint e artefatos de 15k](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49357861173)
- [Código de importação do corpus](../training/import_machado_corpus.py)
- [Arquitetura do modelo](../training/model.py)
- [Benchmark de bits por byte](../training/benchmark.py)


## 10. Correção do bloqueio no caminho de treinamento

A inspeção do fluxo executável encontrou uma brecha adicional à auditoria de dados: `training.import_machado_corpus` registrava `PENDING_INDEPENDENT_HUMAN_REVIEW`, mas ainda escrevia arquivos JSONL de treino/validação/teste. Os workflows Machado BPE-1024 e BPE-2048 chamavam `training.train` em seguida, sem exigir nem conferir uma autorização por documento. O estado pendente estava visível no manifesto, mas não era uma condição impeditiva para o treinador.

A correção proposta nesta branch:

- torna `--manifest` obrigatório no treinador;
- verifica os hashes, tamanhos e contagens dos arquivos exatos utilizados;
- aceita corpus externo somente com manifesto de importação e fichas documentais aprovadas, conferindo cada `document_id`, origem, licença e evidência;
- mantém como única exceção técnica o corpus sintético original interno, explicitamente marcado e sem fontes de terceiros;
- desativa os dois workflows de treino Machado enquanto a revisão individual de direitos estiver pendente;
- preserva o smoke test sintético como teste de funcionamento do pipeline, sem tratá-lo como corpus de capacidade geral.

Os checks anteriores do commit auditado passaram, mas eles não testavam essa barreira ponta a ponta. A nova suíte de autorização adicionada nesta branch cobre manifesto pendente, documento externo sem aprovação, aprovação individual correspondente e adulteração de arquivo após a geração do manifesto. A liberação efetiva depende da execução bem-sucedida dos checks desta branch e da integração revisada; o PR permanece em rascunho e não foi mesclado automaticamente.

**Estado do corpus real:** continua bloqueado até que existam registros humanos completos e evidências válidas para os documentos exatos. Nenhum novo treinamento com o corpus Machado foi executado nesta correção.


## 11. Implementação do gate de autorização — 15/12/2026

Na branch de integração subsequente, o validador fail-closed de direitos foi incorporado ao treinador: `training.train` exige manifesto, valida SHA-256/bytes/contagem, cruza cada documento com sua ficha individual e recusa vazamento entre treino/validação/teste por ID ou texto normalizado. O importador `scripts/import_hf_books.py` agora produz manifesto compatível com esse gate, incluindo hashes dos splits, revisão documental, commit imutável da fonte e avisos de privacidade. O workflow de Machado permanece desativado. Essa correção fecha a lacuna operacional identificada nesta auditoria, mas não aprova nenhum dos 64 documentos nem o corpus Machado.
