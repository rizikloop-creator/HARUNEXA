# Plano mestre de engenharia — HARUNEXA
**Atualizado em:** 15/12/2026  
**Objetivo:** construir e servir uma IA própria, com modelo central treinado pela equipe, conhecimento rastreável e módulos auxiliares locais. O modelo HARUNEXA é o único gerador central: não há fallback para GPT, Claude, Gemini, Grok ou APIs de outros modelos.

Este documento consolida as frentes de engenharia e direitos. Ele não declara concluídas etapas que ainda dependem de execução, aprovação humana ou evidência.

## 1. Estado confirmado no repositório

- Existe um baseline causal treinável em PyTorch, tokenizer de bytes e BPE versionado, pipeline de dados, checkpoints e avaliação.
- O smoke sintético de 100 passos/152.256 parâmetros comprovou o ciclo técnico, mas não é um modelo conversacional.
- Há checkpoints experimentais anteriores BPE-1024/15k e BPE-2048/15k preservados, com tokenizadores correspondentes; seus direitos e condições de uso permanecem pendentes.
- A PR #7 contém correções de KV-cache, comparação com/sem cache, compatibilidade de checkpoints legados, contrato do SFT e avaliação multi-turno. Os workflows associados passaram: 49452792231 e 49452792325. A PR continua em rascunho e não está incorporada à branch principal.
- A avaliação multi-turno gerou saídas, mas ainda não demonstrou qualidade conversacional suficiente. Consultar `training/MULTITURN_EVAL_FINDINGS_2026-12-15.md` na branch da PR #7 antes de tomar decisões.
- `harunexa-config.js` ainda tem `apiBaseUrl` vazio. Portanto, a interface não está conectada ao serviço próprio.
- O gate de corpus externo continua fechado. Nenhum documento externo deve ser liberado por inferência automática de licença, por lote ou apenas por metadados.


## 1.1 Resultado da avaliação multi-turno (PR #7)

O relatório `training/MULTITURN_EVAL_FINDINGS_2026-12-15.md` avaliou seis tarefas em cada um dos três checkpoints. Os três geraram texto em 6/6 chamadas, mas nenhum demonstrou atendimento claro aos critérios: resultado qualitativo 0/6 para BPE-1024/15k, BPE-2048/15k e RoPE/RMSNorm/120 passos. Essa leitura não é uma nota humana independente nem uma métrica estatística ampla; as notas manuais continuam nulas. Os modelos legados geram fragmentos literários ou pseudoportuguês, e o smoke atual não gera português coerente.

**Decisão baseada na evidência:** não iniciar pretraining/SFT de produção e não conectar esses checkpoints como cérebro conversacional pronto. Preservar os artefatos, concluir a revisão das PRs e obter corpus/instruções autorizados. Mais passos, isoladamente, não corrigem a ausência de dados linguísticos adequados.

## 2. Cérebro e arquitetura

### Existe
- Decoder-only causal treinável em PyTorch.
- Tokenizer BPE próprio aprendido apenas no conjunto de treino, com fallback para bytes.
- Baseline de atenção causal e smoke training.
- Checkpoints e benchmarks com hashes.

### Trabalho obrigatório
1. Integrar e revisar a correção de KV-cache: equivalência de logits e sequências com/sem cache, inclusive após deslizamento da janela de contexto.
2. Preservar compatibilidade estrita com checkpoints e tokenizadores antigos; nunca converter pesos silenciosamente.
3. Consolidar RoPE, RMSNorm, atenção e normalização por testes controlados, mantendo comparações reproduzíveis.
4. Corrigir e validar SFT: perda apenas nos tokens de resposta, separação por conversa/obra, gate de direitos e checkpoint de saída separado.
5. Construir avaliação pt-BR de instruções, factualidade, robustez, continuidade multi-turno e qualidade linguística.
6. Manter teste final reservado: não ajustar hiperparâmetros com base nos resultados do teste.
7. Escalar em etapas, de milhões para tamanhos maiores, somente quando houver hardware, dados autorizados e avaliação que justifiquem o aumento.

## 3. Direitos e conhecimento

1. Revisar cada documento individualmente no `rights_registry.tsv`, incluindo edição, autoria, tradução, origem, licença exata, URL de evidência, privacidade e permissões para treinamento, uso comercial e distribuição de pesos.
2. Gerar a allowlist exclusivamente por `scripts/validate_rights_registry.py`; não editar allowlist manualmente para contornar o gate.
3. Separar treino, validação e teste por obra/documento ou grupo de conversa, evitando vazamento entre divisões.
4. Importar somente itens aprovados, com manifesto, hashes e proveniência.
5. Alimentar o RAG apenas com conteúdo autorizado; cada trecho recuperado deve manter fonte, versão e referência.
6. Atualizar o RAG incrementalmente após revisão de novos documentos, sem retreinar o cérebro a cada atualização de conhecimento.

## 4. BC-TEXTO / Biblioteca Comum — UEL

- A fila histórica de PDFs e grupos de autores é material de revisão, não corpus liberado.
- A amostra anteriormente auditada ficou em revisão manual; nenhum item deve ser considerado aprovado apenas por detecção automática de CC BY, CC0 ou outra licença.
- Revisar arquivo a arquivo: título, autor, edição, tradução, licença aplicável, URL de evidência e permissões específicas.
- Não baixar o pacote integral de aproximadamente 57 GB. Trabalhar com URLs selecionadas e limites de tamanho.
- Não misturar resultados de snapshots diferentes (por exemplo, filas de 50 e 20 itens).
- Só depois da decisão humana registrar os direitos, gerar allowlist, importar e produzir manifesto/hash.

## 5. DOU, legislação e STF

- Distinguir sempre texto normativo, jurisprudência e doutrina.
- Para o DOU, manter revisão de privacidade, dados pessoais, versão oficial, hashes e direitos; CC0 declarado não equivale a aprovação automática.
- Para STF, definir fontes oficiais e revisar separadamente os direitos e condições de uso de ementas, acórdãos e relatórios.
- Priorizar jurisprudência como RAG com citações verificáveis antes de considerar qualquer treinamento.
- Não produzir resposta jurídica como fato sem evidência; declarar limites e citar documento, órgão, versão e trecho.
- Manter dispositivos legais e registros jurídicos auditáveis.

## 6. Serviço e interface

1. Executar o serviço de inferência com checkpoint identificado e endpoint próprio.
2. Testar contrato, autenticação, limites de requisição, logs sem conteúdo sensível e carregamento seguro de pesos.
3. Configurar `harunexa-config.js` somente com a origem HTTPS efetivamente implantada; nunca inserir segredos no frontend.
4. Testar conversa completa na interface, memória explícita, RAG e respostas sem evidência.
5. Não publicar endpoint aberto nem pesos sem controles de segurança e decisão de direitos.
6. A interface deve informar claramente quando o serviço não está conectado; não simular respostas.

## 7. Sequência de execução

| Ordem | Entrega | Critério de conclusão |
|---|---|---|
| 1 | Revisar PR #7 e coordenar PRs #2–#5 | Revisão de código, testes e direitos; merge deliberado, sem automerge |
| 2 | Fechar diagnóstico do modelo | Relatório multi-turno analisado e limitações registradas |
| 3 | Concluir gate do primeiro corpus | Pequeno lote com aprovação documental individual e allowlist validada |
| 4 | Executar treino real controlado | Dados autorizados, splits por obra, configuração/hash/checkpoint reproduzíveis |
| 5 | Avaliar e iterar arquitetura | Teste reservado, bits por byte e tarefas pt-BR; sem alegar capacidade não medida |
| 6 | Validar SFT | Somente instruções aprovadas; base preservada e saída separada |
| 7 | Servir o cérebro próprio | Endpoint seguro e interface conectada exclusivamente à HARUNEXA |
| 8 | Ativar RAG autorizado | Recuperação com proveniência e citações corretas |
| 9 | Escalar e integrar percepção | Mais parâmetros/dados e módulos locais de visão/áudio com avaliações próprias |
| 10 | Expandir jurídico/STF | Fontes oficiais, direitos, privacidade e citações estáveis |

## 8. Regras que não podem ser quebradas

- Não usar outro modelo de IA como fallback ou gerador central.
- Não afirmar que um treino, checkpoint, teste ou aprovação ocorreu sem artefato verificável.
- Não liberar corpus por lote ou por detecção automática de licença.
- Não contaminar teste reservado nem misturar obras entre splits.
- Não sobrescrever checkpoints originais; registrar hashes e manter saídas separadas.
- Módulos auxiliares (RAG, visão e áudio) fornecem evidências estruturadas; o cérebro HARUNEXA formula a resposta.
- Quando não houver evidência suficiente, a HARUNEXA deve admitir a incerteza.

**Próximo passo imediato:** revisar a PR #7 e o relatório multi-turno, coordenando as PRs #2–#5; em paralelo, continuar somente a revisão documental individual do primeiro lote. Não iniciar pretraining/SFT de produção enquanto o gate correspondente estiver fechado.


## Atualização operacional — 15/12/2026

- **PR #7:** revisada, marcada pronta e integrada à `main` por squash. Os checks pós-merge de smoke training, recuperação de checkpoints, motor nativo, suíte geral e Pages passaram no commit `ceeaa6890b11ca94154b35a237efa1712e25d988`.
- **Treinador:** a branch de integração adiciona gate fail-closed com manifesto obrigatório, hashes, revisão por documento e proteção contra vazamento de documentos/textos entre splits. O importador passa a produzir manifestos compatíveis. Aguardando CI e merge da integração.
- **SFT privado:** executado com 11 diálogos sintéticos autorizados apenas para uso interno (9/2), base sintética de 120 passos, 100 passos de SFT. A perda de validação desceu de 3,862293 para 3,813984 em 128 alvos; comparação pareada de 30 tarefas manteve saída ilegível e notas humanas nulas. Isso valida o caminho técnico, não a qualidade do cérebro.
- **Corpus externo:** continua sem documentos liberados. Machado/BBM/BC-TEXTO/DOU continuam fora do treino até revisão individual e permissões adequadas. O conjunto de 11 diálogos não substitui o primeiro corpus externo amplo de pré-treinamento.
- **Serviço:** o motor próprio passou no teste de fumaça pós-merge e o site está publicado. `apiBaseUrl` continua vazio porque Pages não hospeda PyTorch e não existe endpoint HTTPS privado/autenticado; não conectar um endpoint de teste ou expor um servidor aberto.

**Próxima condição para treinamento de produção:** revisão humana do primeiro lote externo, allowlist exportada pelo validador, importação imutável e split por obra; depois, pretraining/SFT com benchmark reservado e avaliação linguística humana.


## Primeiro lote jurídico candidato — 15/12/2026

Foram selecionados três atos oficiais para revisão por documento: Constituição compilada, Lei 12.527/2011 e Lei 13.709/2018. A base autoral é o art. 8º, IV, da Lei 9.610/1998, que exclui atos oficiais da proteção autoral. O uso inicial recomendado é RAG jurídico com citações, preservando versão e data; os textos não formam um corpus geral de português. **Continuam em HOLD até a captura do texto canônico, conferência de versão/PII e revisão humana individual.** Nenhuma allowlist foi exportada para esses itens. Documento de triagem: docs/FIRST_LEGAL_CORPUS_CANDIDATES_2026-12-15.md.


## Consolidação e validação pós-merge — 15/12/2026

- **PR #7:** merged na main (commit `ceeaa6890b11ca94154b35a237efa1712e25d988`); KV-cache, comparação sem cache, compatibilidade estrita de checkpoints e serviço local integrado.
- **PR #8:** consolidação de autorização por manifesto, isolamento de documentos entre splits, importador, Colab, SFT privado e documentação integrada na main. PRs antigas #2–#5 foram encerradas como supersedidas por #8, com comentários preservando o escopo e o histórico.
- **Gate de pretraining:** obrigatório via `--manifest`; valida hashes, contagens, proveniência e isolamento por document_id/texto normalizado em train/validation/test. Workflow Colab e smoke atualizado.
- **Smoke atual:** run [49458313682](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49458313682) passou, 120 passos/CPU, arquitetura de 2 camadas e largura 64, 15/5/3 documentos sintéticos e manifesto interno sem fonte externa. Checkpoint SHA-256: `762152fddb5b6e659cee65381e7be9aa54caca9c92d681f1d01b1bdd19b2ab42`. Avaliação de 12 tarefas permaneceu ilegível.
- **Motor HTTP:** run [49458525711](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49458525711) passou com checkpoint sintético atual e validou carregamento, /health, duas chamadas /generate e transporte multi-turno. Não demonstra resposta coerente.
- **SFT:** piloto privado de 11 diálogos permanece como teste técnico de 100 passos, sem melhoria conversacional comprovada; peso não retido nem distribuído.
- **Fontes legais:** três textos normativos oficiais (Constituição, LAI e LGPD) foram registrados como candidatos para RAG jurídico. O art. 8º, IV, da Lei 9.610/1998 exclui atos oficiais de proteção autoral, mas snapshots, escopo normativo, privacidade e registros documentais ainda exigem revisão antes de liberar uso. Nenhum deles está na allowlist.
- **Site:** GitHub Pages publicado; serviço Python validado em runner, mas não existe endpoint HTTPS autenticado persistente. `apiBaseUrl` permanece vazio deliberadamente.


## Atualização operacional — 15/12/2026 — conexão do cérebro

- **PR #9 integrada:** corrige a lacuna restante da PR #5. O workflow de diagnóstico Machado está bloqueado, e `training.diagnose_tokenizer` / `training.tokenizer_compare` exigem manifesto validado antes de ler textos ou ajustar merges.
- **PR #10 integrada:** prepara a API própria para demonstração no Render. O contêiner busca o checkpoint smoke público do Actions, verifica o SHA-256 antes de carregar, limita chamadas por IP e restringe a origem do navegador.
- **Site:** `harunexa-config.js` aponta para `https://harunexa-rizik-api.onrender.com`; o Pages foi publicado com sucesso no commit `fe30e7bdb6e84591bbe0d5893d133c066bc32cfd`.
- **CI pós-merge:** suíte geral, teste do motor nativo com checkpoint real, build e deploy do Pages passaram nos runs 49461908340, 49461908300 e 49461906425.
- **Ação externa pendente:** o proprietário ainda precisa criar o Blueprint no painel Render. Até o serviço existir, o site mostrará o endpoint como indisponível. Instruções: `docs/RENDER_DEPLOY.md`.
- **Limite de qualidade:** o serviço serve somente o smoke checkpoint sintético de 120 passos (2 camadas, largura 64, contexto 64). A avaliação conversacional continua insuficiente; a interface marca o modelo como EXPERIMENTAL. Não é cérebro conversacional de produção, não autoriza novo pretraining/SFT de produção e não substitui o primeiro corpus externo autorizado.
- **Limites de hospedagem:** o Blueprint usa o plano Free, com suspensão após 15 minutos sem tráfego e memória de 512 MB; pode haver cold start e reinícios. O endpoint da demonstração é público e não deve receber dados pessoais/sensíveis.


## Prioridade permanente — expansão da biblioteca e do conhecimento (15/12/2026)

O objetivo de longo prazo confirmado é construir uma HARUNEXA avançada, com biblioteca ampla, diversificada e rastreável, sem trocar o cérebro causal próprio por um modelo externo. A expansão deve cobrir português brasileiro, ciência, matemática, tecnologia, história, cultura, educação, dados públicos e conhecimento estruturado, além de módulos separados de áudio/visão.

A expansão seguirá camadas:
1. **Metadados CC0 para descoberta:** OpenAlex, com hashes e URLs de origem; não confundir licença do registro bibliográfico com direitos do artigo.
2. **Grafo CC0 de fatos estruturados:** Wikidata, preservando QIDs, referências, qualificadores e linguagem; revisar a confiabilidade de cada afirmação.
3. **Texto integral por documento:** MEC/BNDigital/BC-TEXTO/Corpus Carolina/SciELO/arXiv e outras fontes somente após revisão da obra, edição, tradução, licença, privacidade e permissões específicas.
4. **Conhecimento jurídico e governamental:** coleções apartadas, com versões, datas de vigência e citação de fonte primária.
5. **Instruções e percepção:** dados originais/revisados pt-BR, ASR/Common Voice em pipeline separado e datasets de visão sob licenças próprias.

A regra de direitos permanece fail-closed. Nenhum índice, grafo, arquivo obtido de URL pública ou resultado de busca entra automaticamente em RAG, embeddings, tokenizer fitting, pretraining ou SFT. Os artefatos de descoberta não são substitutos de um corpus de treinamento aprovado.

Documentos operacionais:
- `docs/KNOWLEDGE_LIBRARY_EXPANSION_2026-12-15.md`
- `data/SOURCES.md`
- `scripts/download_openalex_metadata.py`
- `scripts/download_wikidata_core_graph.py`

### Validação de checkpoints históricos antes de qualquer SFT

Os checkpoints BPE-1024/15k e BPE-2048/15k foram baixados e seus hashes conferidos. Ambos carregam estritamente na arquitetura legada LayerNorm + posição aprendida, e ambos têm tokenizer fast-byte-bpe pareado. O byte/token round-trip para caracteres acentuados passou. Isso não valida a qualidade de linguagem nem os direitos do corpus.

O benchmark multi-turno anterior tinha um defeito: chamava o endpoint interno de geração através do gate público, que bloqueava todos os checkpoints ainda não aprovados. Portanto, `successful_generations=0` e `generation_errors=6` nesses relatórios não são resultados linguísticos e não podem ser citados como pontuação de qualidade. O avaliador offline foi separado: pode gerar amostras não aprovadas com opt-in explícito, enquanto a API HTTP e o site seguem bloqueados. Repetir o benchmark e revisar as amostras reais antes de escolher um modelo.


## Resultado de avaliação e expansão de biblioteca — 15/12/2026

- **BPE-1024/15k e BPE-2048/15k:** hashes dos pesos e tokenizadores confirmados; ambos carregam estritamente na arquitetura histórica LayerNorm + embeddings posicionais; round-trip de acentos passou. A avaliação offline corrigida gerou 6/6 saídas em cada modelo. Os dois falharam qualitativamente nas seis tarefas (contexto, matemática, instrução, raciocínio, honestidade e resumo); nenhum é elegível para SFT conversacional.
- **Avaliador offline:** separado do bloqueio de produção. O endpoint público continua fail-closed; somente o runner offline tem opt-in explícito para gerar amostras experimentais.
- **OpenAlex:** índice de 50 metadados de artigos em português com afiliação brasileira, CC0 para os metadados; não baixou abstracts/PDF/texto. 241 localizações com licença ausente, other-oa ou licenças CC variadas; nenhuma CC0/domínio público no recorte. Artefato para descoberta, não corpus.
- **Wikidata:** grafo estruturado CC0 de 28 entidades com 5.392 afirmações e referências; dois termos ambíguos ficam em revisão. Não inclui artigos da Wikipédia nem texto integral.
- **CI e Pages:** CI passou no run 49479762927; workflow de metadados Wikidata passou em 49479762930; Pages publicado no run 49479762851. Os documentos finais de aquisição e avaliação estão em docs/KNOWLEDGE_LIBRARY_EXPANSION_2026-12-15.md e docs/GENERATION_GARBLED_OUTPUT_AUDIT_2026-12-15.md.

**Decisão:** nenhum checkpoint histórico vai para o serviço público ou SFT; ambos permanecem preservados. A prioridade agora é formar texto pt-BR e instruções originais/autorizadas em escala maior e rever individualmente qualquer fonte externa antes de usar. Crescer a biblioteca continua prioridade permanente; não aumentar os passos de treino sem resolver os dados e a qualidade.

## Avanço de preparação de dados pt-BR — 15/12/2026

- Criado lote V2 de 33 diálogos originais em pt-BR, cobrindo 12 categorias (língua, matemática, programação, raciocínio, ciências, dados, segurança, incerteza, instruções e planejamento). O conteúdo permanece pending e não foi usado no treinamento.
- Pré-auditoria estrutural executada na CI: 33 registros, 33 IDs/grupos únicos, 17 com URLs de referência, zero erros de estrutura, zero direitos aprovados e zero registros autorizados. Estado `STRUCTURAL_PREAUDIT_PASSED_HUMAN_REVIEW_PENDING`.
- CI final: [49522111703](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49522111703), 256 testes aprovados; deploy Pages [49522111685](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49522111685) aprovado.
- Três fichas do MEC Livros foram triadas individualmente (Machado de Assis e Artur Azevedo); o prazo patrimonial das obras originais parece expirado, mas os arquivos digitais/transcrições e elementos editoriais continuam em HOLD. Nenhum PDF foi baixado; nenhuma allowlist foi gerada.

**Bloqueio de treinamento permanece:** os 11 diálogos previamente autorizados para uso privado interno já foram usados num piloto SFT que falhou na avaliação de 30 tarefas. Os 33 novos diálogos ainda não foram aprovados individualmente e não ampliam o corpus autorizado. Não foi treinado novo candidato nem houve integração ao serviço. Não usar os checkpoints históricos sem corrigir os direitos do corpus Machado e a qualidade das respostas.


## Consentimento explícito para o lote V2 de instruções — 15/12/2026

O responsável confirmou explicitamente que os 33 diálogos originais em pt-BR podem ser usados **somente em treinamento interno privado da HARUNEXA**. A autorização foi registrada nos registros individuais e em `data/authorizations/ptbr_instruction_candidates_v2.authorization.json`.

- Permissão de treinamento interno privado: `yes`.
- Uso comercial: `no`.
- Distribuição/publicação dos pesos derivados: `no`.
- Publicação do dataset, sublicenciamento ou transferência: `no`.
- Revisão humana final de qualidade: continua pendente em todos os 33 registros.
- Registros prontos para SFT neste momento: 0.

A autorização de uso não altera o gate de qualidade. O SFT continua exigindo `review_status=approved`, revisor e data válidos em cada conversa. Não preencher esses campos automaticamente nem iniciar treino até terminar a revisão humana individual.

O auditor e a CI foram atualizados para contabilizar separadamente autorização privada, aprovação humana de qualidade e prontidão para treinamento. A fila V2 não altera a autorização da fila de 18 diálogos nem de quaisquer fontes externas.


## Estado operacional confirmado após a correção do checkpoint — 15/12/2026

Esta atualização substitui somente os estados de implantação descritos acima que ficaram desatualizados; os registros históricos de experimentos e decisões anteriores permanecem preservados.

- **Integridade:** o serviço usa o asset público da Release harunexa-synthetic-smoke, com SHA-256 obrigatório `ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0`. O hash foi alinhado ao binário efetivamente baixado; a verificação não foi desativada.
- **Render:** deploy `dep-dcgr4k8u01pc73emobs0` concluiu como `live`. O log de inicialização confirma `ready=true`, `provider=own-model`, arquitetura `rope-rmsnorm-v2`, tokenizer `utf8-byte`, contexto 64, checkpoint de 120 passos e `generation_enabled=false`.
- **Site:** `harunexa-config.js` aponta para `https://harunexa-rizik-api-gmnc.onrender.com`, o domínio real do serviço. A conexão de transporte está configurada; isso não significa que a geração esteja liberada.
- **CI:** a execução geral mais recente observada concluiu com 270 testes aprovados; o deploy de Pages também concluiu com sucesso.
- **Dados:** o lote Gutenberg documentado em `docs/GUTENBERG_APPROVED_BATCH_2026-12-15.md` contém 10 obras inteiras destinadas ao treino e duas obras inteiras separadas (uma validação e uma teste), com hashes no manifesto. Memórias póstumas (#54829) permanece preservada separadamente. O lote V2 de 33 diálogos tem autorização privada e revisão do responsável; o lote V3 de 1.200 diálogos tem autorização privada em lote, sem leitura humana independente item a item. Ambos proíbem uso comercial e distribuição dos pesos derivados.
- **Bloqueio técnico decisivo:** nenhum checkpoint avaliado demonstrou ainda qualidade conversacional. O checkpoint atualmente servido continua sintético e de 120 passos; por isso a geração permanece desabilitada. Não promover nem conectar esse checkpoint como cérebro pronto.
- **Próxima sequência:** (1) consolidar e validar o corpus Gutenberg com hashes e splits por obra no formato aceito pelo gate; (2) executar pré-treinamento experimental com checkpoint novo e original preservado; (3) avaliar geração pt-BR e bits por byte no conjunto de validação, mantendo o teste reservado intocado; (4) somente após linguagem legível, executar SFT privado autorizado e avaliação humana; (5) habilitar geração no serviço apenas após aprovação.

**Não concluído:** pré-treinamento real com o lote Gutenberg, SFT válido de produção, avaliação humana independente, geração liberada, RAG de biblioteca e aprovação conversacional. O serviço está online como diagnóstico/health, não como assistente pronto.


## Resultado do SFT privado com cobertura de todos os turnos — 15/12/2026

- **Defeito corrigido:** o SFT agora cria exemplos para cada resposta do assistente, e não somente para a última resposta da conversa. Respostas longas são divididas em janelas sem perda, com cada token-alvo supervisionado uma única vez.
- **Cobertura verificada:** 33 diálogos V2, 99 respostas, 81 respostas no treino e 18 na validação, separação por grupo, 254 janelas de treino, 59 de validação e zero truncamentos.
- **Execução:** workflow [49654297505](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49654297505) passou. SFT privado de 100 passos executado somente depois de testes e pré-voo; base sintética de 120 passos preservada.
- **Resultado:** perda de validação de resposta 3,891003 (passo 10) para 3,845971 (passo 100), em 1.610 tokens-alvo. Na avaliação pareada das 30 tarefas, as saídas da base e do SFT continuaram ilegíveis/pseudoportuguesas. Não há pontuação humana independente registrada.
- **Proteção:** checkpoint SFT efêmero, SHA-256 `7ccf5e8564aa0e32192284e79204a7653c2d842229f157249c10122ae8e14e7b`; pesos não foram retidos nem enviados. A base original não foi alterada. O relatório métricas-only é o artefato `16933716746`.
- **Decisão:** pipeline corrigido e experimento concluído, mas o candidato não passa no gate de qualidade conversacional. Não habilitar geração nem substituir o checkpoint servido por este SFT.

**Próxima etapa principal:** consolidar os 10 livros Gutenberg aprovados como corpus de treino com hashes e manifesto aceito pelo gate, mantendo Memorial de Aires para validação e Relíquias de Casa Velha para teste. Executar pré-treinamento experimental em ambiente de computação adequado, comparar bits por byte e geração pt-BR e preservar todos os checkpoints anteriores. O SFT só será repetido após existir uma base linguística que gere texto legível.


## Bloqueio operacional confirmado — corpus Gutenberg (15/12/2026)

A conferência direta do branch `main` identificou uma divergência que precisa ser resolvida antes de iniciar o pré-treinamento:

- Existe `data/raw/gutenberg_approved/manifest-2026-12-15.json`, com metadados e hashes declarados para 10 obras de treino, uma de validação e uma de teste.
- O manifesto registra autorização do responsável pelo projeto, mas não contém o mapa `files`, `rights_decision=APPROVED_BY_DOCUMENT_REVIEW` nem os registros individuais `rights_review` exigidos por `training/authorization.py`.
- `data/rights_registry.tsv` e `data/allowlist.tsv` não existem no branch principal consultado. Os JSONL preparados e seus arquivos-fonte também não foram localizados nos caminhos do manifesto.
- Portanto, o manifesto atual **não passa no gate fail-closed**. A autorização do responsável para trabalhar no lote não substitui a revisão documental e a validação de hashes executáveis. Não afrouxar nem contornar o gate.

**Ação obrigatória:** recuperar os arquivos exatos das 12 obras e os JSONL preparados; conferir os hashes declarados; completar a revisão individual de obra/edição/transcrição, origem, direitos de tradução quando aplicável, evidência e permissões; gerar allowlist e manifesto exclusivamente pelo validador oficial; executar o pré-voo com treino/validação/teste separados por obra. Só então iniciar um pré-treino experimental em novo caminho de checkpoint.

**Estado:** pré-treinamento Gutenberg NÃO iniciado nesta verificação. O checkpoint sintético e os checkpoints históricos permanecem intactos. Serviço e site permanecem sem geração conversacional habilitada.


## Autorização explícita do responsável — uso conversacional experimental (15/12/2026)

- O responsável pelo projeto confirmou explicitamente, nesta data, a aprovação do uso conversacional do candidato BPE-2048 treinado por 15.000 passos, checkpoint SHA-256 `f641a68aa1bd1ca8c7d6b74b07e90771e8e1deb19057188b5485696b80e53d25` (melhor checkpoint reportado no passo 14.750).
- A execução associada é [workflow 49656358483](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49656358483). O resultado técnico reportado foi `validation_bits_per_byte=1.9631381210862628` e `test_bits_per_byte=2.049575586273697`; o resumo da execução mantinha `deployment_enabled=false` e `ptbr_manual_scores=NOT_REVIEWED`.
- Esta entrada registra a autorização expressa do responsável; não transforma métricas automáticas em avaliação humana, não declara qualidade linguística comprovada e não autoriza uso comercial nem distribuição de pesos.
- **Conciliação obrigatória antes de habilitar o serviço público:** a seção anterior desta própria página registra que o manifesto Gutenberg não passava no gate fail-closed e que o pré-treinamento não havia sido iniciado. A execução 49656358483, por sua vez, reporta treino de 15.000 passos com lote Gutenberg. Auditar o commit/branch, os arquivos efetivamente consumidos, os hashes e o manifesto da execução; corrigir o estado documental sem apagar o histórico. Até essa reconciliação, a autorização do responsável fica registrada, mas a geração no serviço não é habilitada por esta anotação.


## Reconciliação comprovada da execução Gutenberg BPE-2048 — 15/12/2026

A auditoria dos logs completos do workflow [49656358483](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49656358483), job [152942704693](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49656358483), e do artefato [16936215642](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49656358483/artifacts/16936215642) esclarece a divergência documental anterior:

- O workflow fez checkout explícito do commit `0c2a8119f21cb12e1a745954a145ed7075e86e40`, na branch `train/gutenberg-bpe2048-authorized-2026-12-15`, e não da `main` consultada na auditoria anterior.
- A etapa de direitos executou `scripts/validate_rights_registry.py --registry data/rights_registry.tsv --export-allowlist /tmp/gutenberg-rights-allowlist.tsv`. A allowlist foi gerada no runner em diretório temporário; não era esperado existir `data/allowlist.tsv` versionada.
- Em seguida, `scripts.prepare_approved_gutenberg_batch` leu o manifesto de origem e o registro individual de direitos e produziu os arquivos JSONL, o relatório e um manifesto executável em `/tmp/harunexa-gutenberg/manifest.json`. Esse manifesto temporário, não o manifesto de origem do repositório, foi passado a `training.train` e a `training.evaluate_lm`.
- Os logs confirmam 12 registros individuais validados, 12 obras preparadas, separação por obra (10 treino, 1 validação, 1 teste), preservação da sequência de palavras e pré-treino de 15.000 passos. O checkpoint SHA-256 é `f641a68aa1bd1ca8c7d6b74b07e90771e8e1deb19057188b5485696b80e53d25`; artefato ZIP SHA-256 `28ecfb7bc2a64d098f259f92e7aebdaea6f55419ce18b5cb0208492909d72209`.
- Portanto, a afirmação anterior de que o pré-treinamento Gutenberg não havia iniciado está superada pela evidência desta execução. A ausência de `data/allowlist.tsv` na `main` não invalida a execução, pois o workflow exportou a allowlist para `/tmp` e criou o manifesto executável no runner. O registro histórico da auditoria anterior permanece preservado, mas esta seção é a atualização factual posterior.

**Bloqueio de qualidade permanece:** o JSON de avaliação contém 30 gerações, sem notas humanas (`manual_score=null`). A inspeção das amostras mostra saídas desconexas/pseudoportuguês mesmo em tarefas básicas (por exemplo, diferença entre “mas” e “mais”, correção de concordância e capital do Brasil). Bits por byte mede ajuste estatístico ao corpus e não comprova capacidade de seguir instruções. A autorização expressa do responsável para uso conversacional experimental está registrada acima, mas não altera esse resultado. **Não habilitar o candidato como assistente público funcional nem substituir o checkpoint servido enquanto as respostas forem ilegíveis.**

**Próximo trabalho técnico:** investigar a causa linguística (distribuição e limpeza do corpus, tokenizer, formato de prompt/alvo causal e decodificação), criar um conjunto de instruções pt-BR autorizado e revisado, testar mudanças em cópias experimentais e comparar amostras cegas no benchmark reservado. Preservar o checkpoint BPE-2048 de 15k e o checkpoint de produção atual; nenhum deploy conversacional até passar em avaliação de qualidade.
