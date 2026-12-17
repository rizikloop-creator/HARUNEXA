# HARUNEXA

**Modelo operacional atual:** Qwen3-0.6B em servidor próprio no Render, variante GGUF Q4_K_M, contexto configurado de 1.024 tokens, CPU gratuita compartilhada. O chat principal do site chama esse serviço. O teste real confirmou geração de texto visível, mas a avaliação de qualidade permanece experimental: o modelo respondeu incorretamente à conta 12 + 13 no teste bruto. A página usa uma calculadora determinística separada apenas para expressões aritméticas simples e explícitas; isso não significa que o Qwen3 tenha aprendido matemática. Histórico, sessões e memória explícita continuam no armazenamento local do navegador. A HARUNEXA permanece em laboratório até passar por avaliação independente. Consulte o [plano gradual de evolução](docs/GRADUAL_CAPABILITY_ROADMAP_2026-12-17.md) e a [documentação do servidor Qwen3](qwen3_server/README.md).

## Plano mestre de engenharia

O plano consolidado, com estado confirmado, critérios de conclusão, bloqueios de direitos e ordem de execução, está em [docs/ROADMAP_MASTER.md](docs/ROADMAP_MASTER.md).

**IA própria em desenvolvimento, com cérebro linguístico central e percepção modular.**

HARUNEXA é um projeto de pesquisa e engenharia para construir um modelo de linguagem próprio. O modelo central deverá compreender instruções, raciocinar e gerar respostas. Recuperação de conhecimento, visão e áudio serão módulos auxiliares que entregam evidências ao cérebro — nunca substitutos dele.

## Estado real do projeto
- [x] Repositório e interface web inicial.
- [x] Adaptador que informa explicitamente quando o modelo ainda não está conectado.
- [x] Testes iniciais do núcleo e pipeline de CI.
- [x] Primeiro pipeline de validação, deduplicação e separação de corpus JSONL.
- [x] Aprovação do responsável para o lote Gutenberg de 12 obras, com 10 obras de treino e duas obras inteiras reservadas para validação/teste; a preparação final no formato de treino ainda precisa passar pelo gate.
- [x] Tokenizer BPE versionado e baseline causal treinável.
- [x] Smoke training RoPE/RMSNorm concluído do zero com corpus sintético interno, manifesto e hashes (120 passos; 2 camadas; largura 64; checkpoint e teste reservado publicados como artefato).
- [ ] Avaliação linguística pt-BR, factualidade, instruções e robustez.
- [ ] Memória RAG local com proveniência e referências.
- [ ] Visão local e transcrição local de áudio.
- [ ] Integração multimodal com o modelo central.

**Estado preciso (15/12/2026):** o checkpoint sintético atual foi treinado do zero exclusivamente com 15 documentos internos de treino, 5 de validação e 3 de teste no workflow [49458313682](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49458313682). O teste reservado mediu 2.050 alvos e 5,486 bits por byte. A avaliação de diálogo permaneceu ilegível; o checkpoint comprova o pipeline, não qualidade conversacional. O deploy Render `dep-dcgr4k8u01pc73emobs0` está ativo e o site aponta para `https://harunexa-rizik-api-gmnc.onrender.com`. O endpoint confirma `ready=true`, mas `generation_enabled=false`: a conexão está disponível para diagnóstico, não para conversação. O checkpoint servido é sintético, 120 passos, contexto 64. O lote Gutenberg aprovado pelo responsável contém dez obras para treino e duas obras inteiras separadas para validação/teste: [manifesto e decisões](docs/GUTENBERG_APPROVED_BATCH_2026-12-15.md). O SFT privado corrigido treinou todas as 99 respostas dos 33 diálogos V2 sem truncamento; o experimento de 100 passos ainda gerou respostas ilegíveis nas 30 tarefas e não foi aprovado para conversação. Nenhum peso derivado foi exportado ou autorizado para distribuição. Relatório: [piloto SFT](training/PRIVATE_SFT_PILOT_2026-12-15.md).

## Primeiro treinamento experimental — 14/12/2026 (histórico)

O workflow [HARUNEXA synthetic smoke training](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49309925811) concluiu com sucesso, com 100 passos e 152.256 parâmetros. Esse primeiro teste foi um smoke inicial e permanece preservado como histórico; não representa o checkpoint sintético mais recente.

## Treinamento sintético mais recente — 15/12/2026

O workflow [49458313682](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49458313682) treinou do zero a arquitetura RoPE + RMSNorm + SwiGLU + KV-cache por 120 passos em CPU, com 2 camadas, largura 64 e tokenizer UTF-8 em bytes (vocabulário 257). O corpus original interno foi dividido por documento em 15 registros de treino, 5 de validação e 3 de teste. No conjunto de teste reservado, 2.050 alvos tiveram entropia cruzada média por token de 3,7990, perplexidade por token de 44,6576 e 5,486 bits por byte. A avaliação de diálogo de 12 tarefas continua ilegível. A ficha humana de 15/12/2026 em [training/generation_reviews/2026-12-15-known-checkpoints.json](training/generation_reviews/2026-12-15-known-checkpoints.json) pontua os checkpoints conhecidos abaixo do gate; perda menor não autoriza ajuste conversacional. O checkpoint tem SHA-256 `762152fddb5b6e659cee65381e7be9aa54caca9c92d681f1d01b1bdd19b2ab42`. Isso valida a execução do treinamento, não capacidade linguística útil, factualidade ou raciocínio.
## Arquitetura planejada
1. **HARUNEXA GPT:** modelo causal de linguagem próprio.
2. **Dados:** JSONL com texto, fonte, licença declarada, idioma e divisão.
3. **Treinamento:** tokenizer versionado, checkpoints, seeds e configuração registrada.
4. **Avaliação:** perda de validação, perplexidade, testes pt-BR, factualidade, instruções e regressões.
5. **Memória RAG:** documentos, busca lexical/semântica, trechos recuperados e referências.
6. **Percepção:** OCR/visão e ASR locais; resultados estruturados enviados ao cérebro.
7. **Aplicação:** interface como cliente; inferência e segredos não ficam no frontend.

## Primeiro corpus jurídico candidato

Três atos oficiais (Constituição compilada, Lei de Acesso à Informação e LGPD) foram selecionados para revisão individual, com base no art. 8º, IV, da Lei 9.610/1998. O uso inicial previsto é RAG jurídico com citação, não pretraining geral. Ainda não foram aprovados nem importados: [candidatos e procedimento](docs/FIRST_LEGAL_CORPUS_CANDIDATES_2026-12-15.md).

## Autorização obrigatória para treinamento

Todo pré-treinamento deve ser iniciado com `--manifest`. O gate confere hashes, proveniência e aprovação documental individual; nenhum arquivo pendente ou licença detectada automaticamente é liberado. Consulte [o procedimento de autorização](docs/TRAINING_AUTHORIZATION_GATE.md), [a auditoria do checkpoint de 15 mil passos](docs/PRETRAINING_AUDIT_2026-12-14.md) e [a seleção de fontes candidatas para o primeiro corpus externo](docs/FIRST_EXTERNAL_CORPUS_SELECTION_2026-12-15.md). O piloto SFT privado está documentado em [PRIVATE_SFT_PILOT_2026-12-15.md](training/PRIVATE_SFT_PILOT_2026-12-15.md) e não produziu um modelo conversacional pronto.

## Corpus pt-BR e revisão SFT — 15/12/2026

- [Common Voice 26.0 — revisão do recorte brasileiro](data/COMMON_VOICE_PTBR_26_REVIEW.md): candidato CC0 identificado no Mozilla Data Collective. A ingestão é local, sem re-hospedagem, e deixa os registros em revisão pendente.
- [Preparador local Common Voice pt-BR](scripts/stage_common_voice_ptbr.py): valida hash, splits, filtros de votos, remove duplicatas entre divisões e exclui metadados de falantes. Não cria autorização de treino.
- [Fila de revisão de diálogos pt-BR](docs/PTBR_SFT_REVIEW_QUEUE.md): 18 diálogos originais em rascunho, ainda não aprovados e fora do treino.
- O benchmark de 30 tarefas continua separado dos dados de treinamento. O avaliador agora usa o template de chat e o truncamento compartilhados com SFT/inferência; a comparação histórica que enviou prompts crus foi marcada como inválida para comparação pareada.

## Preparação do corpus

Antes de baixar qualquer dado, consulte o [catálogo de fontes e licenças](data/SOURCES.md). Nenhuma fonte externa está aprovada automaticamente; a triagem atual separa candidatas, restrições e fontes bloqueadas por licença ambígua.

Requer Python 3.10+ e usa apenas a biblioteca padrão:

    python scripts/prepare_dataset.py --input data/raw/corpus.jsonl --output data/processed --min-chars 40
    python -m unittest discover -s tests -v

Cada linha de entrada deve ser um objeto JSON com os campos obrigatórios:

    {"text":"Texto de exemplo suficientemente longo...","source":"identificador-da-fonte","license":"CC-BY-4.0","language":"pt-BR","split":"train"}

Divisões aceitas: \`train\`, \`validation\` e \`test\`. O pipeline valida os campos, rejeita registros inválidos, remove duplicatas normalizadas entre todas as divisões e gera arquivos separados, \`rejected.jsonl\` (sem copiar o texto rejeitado) e \`manifest.json\` com hashes SHA-256.

**Importante:** preencher o campo \`license\` não prova que temos direito de usar o conteúdo. A licença, os termos da fonte, privacidade, consentimento e direitos precisam ser revisados por uma pessoa antes de incluir qualquer dado no treinamento. Não inserir credenciais, dados pessoais sensíveis ou conversas privadas. Todo comando que aprende merges ou ajusta vocabulário de tokenizer também exige um manifesto autorizado para os arquivos exatos; não use diagnósticos de tokenizer para derivar artefatos de corpus pendente.

## Importação controlada de livros em português

A fonte candidata \`dataseek/ptbr-books-publicos\` declara CC0, mas isso não substitui a revisão da obra e da tradução na fonte original. O cartão também alerta que o texto não passou por remoção abrangente de dados pessoais. **Não existe allowlist pré-aprovada.**

O fluxo correto começa pelo cadastro por documento, não por uma allowlist preenchida manualmente:

1. Copie \`data/rights_registry.template.tsv\` para \`rights_registry.tsv\` e preencha uma linha para cada documento efetivamente revisado. O cabeçalho tem 18 campos; consulte \`data/RIGHTS_REVIEW.md\`.
2. Confirme edição, autoria, tradução, origem, licença e permissão para o uso pretendido. Se houver dúvida, não aprove.
3. Gere a allowlist somente pelo validador:

    python scripts/validate_rights_registry.py --registry data/rights_registry.tsv --export-allowlist data/allowlist.tsv

4. Instale a dependência e execute o importador:

    pip install -r requirements-data.txt
    python scripts/import_hf_books.py --allowlist data/allowlist.tsv --output data/processed

O exportador mantém os 18 campos da revisão, incluindo permissão para uso comercial, distribuição dos pesos e obrigações de atribuição. O importador lê o mesmo formato, revalida todos os campos, preserva a revisão completa no manifesto e resolve o conjunto do Hugging Face para um SHA de commit imutável. Ele agrupa todos os trechos de cada arquivo na mesma divisão e grava o identificador do documento em cada registro.

O filtro de e-mail/URL/telefone é heurístico e não garante anonimização. Inspecione amostras e o manifesto antes de qualquer experiência. Não use o campo de licença como prova isolada e não treine a partir de arquivos JSONL sem proveniência revisada.

## Executar pelo iPhone no Google Colab

Notebook pronto para abrir no Colab: [HARUNEXA — primeiro treino experimental](https://colab.research.google.com/github/rizikloop-creator/HARUNEXA/blob/main/notebooks/harunexa_colab_training.ipynb). Ele clona o repositório, pede o registro de direitos preenchido, valida as 18 colunas, exporta a allowlist, importa os dados, mostra amostras e executa um treino curto. A sessão Colab é temporária: baixe o checkpoint e as métricas ao final. GPU gratuita e tempo de execução não são garantidos.

## Auditoria de fontes candidatas para o primeiro corpus

Antes de treinar, consulte:
- [Revisão legal/técnica do Corpus Carolina](data/CAROLINA_SOURCE_REVIEW.md). Há divergência de versão e licença do cabeçalho; nenhum item aprovado.
- [Revisão do MEC Livros](data/MEC_LIVROS_SOURCE_REVIEW.md). Seção pública de domínio público e política de acervo com critérios jurídicos/editoriais; nenhum livro aprovado ainda.
- [Revisão do Project Gutenberg](data/PROJECT_GUTENBERG_SOURCE_REVIEW.md). A triagem de 13–14/12 não aprovou eBooks; em 15/12/2026 #54829 e o lote descrito na seção 8 foram aprovados depois da limpeza da plataforma. #69187 e #67740 seguem em HOLD.
- [Revisão do recorte Diário Oficial da União](data/DOU_SOURCE_REVIEW.md). A fonte declara CC0 e tem base promissora para atos oficiais, mas requer auditoria de privacidade e revisão humana.
- [Auditoria do DOU no Google Colab](https://colab.research.google.com/github/rizikloop-creator/HARUNEXA/blob/main/notebooks/harunexa_dou_source_audit.ipynb). Baixa somente um Parquet de 30 MB fixado por commit e SHA-256, gera relatório sem copiar o texto e não autoriza treino.
- [Auditoria manual pelo GitHub Actions](https://github.com/rizikloop-creator/HARUNEXA/actions/workflows/dou-source-audit.yml): use **Run workflow** para gerar o relatório sem texto; o workflow não é executado em cada push.
- [Procedimento de auditoria do DOU](docs/dou_audit.md).

**Estado atual:** Carolina, MEC Livros e o recorte do DOU continuam sem documento aprovado para treinamento. A exceção já registrada é o lote Project Gutenberg citado acima, não estas outras fontes.

## Baseline experimental de treinamento

O treinador e o decoder-only causal já estão implementados. O tokenizer legado usa bytes UTF-8 (257 IDs incluindo EOS). Também há um tokenizer BPE próprio com fallback para bytes, que aprende merges somente no conjunto de treino e registra a tabela no checkpoint. Checkpoints antigos continuam usando o tokenizer de bytes original. O modelo usa o vocabulário do tokenizer selecionado (bytes UTF-8 no modo legado ou BPE com fallback para bytes), atenção causal via scaled dot-product attention e checkpoint com configuração, estado do otimizador e melhor perda de validação. Requer Python 3.10+ e PyTorch 2.0+ instalado (a implementação usa atenção causal via \`scaled_dot_product_attention\`):

    pip install -r requirements-training.txt
    python training/train.py --train data/processed/train.jsonl --valid data/processed/validation.jsonl --manifest data/processed/import_manifest.json --steps 1000

Novo treinamento com BPE aprendido apenas no conjunto train:

    python training/train.py --train data/processed/train.jsonl --valid data/processed/validation.jsonl --manifest data/processed/import_manifest.json --tokenizer bpe --tokenizer-vocab-size 2048 --steps 1000

Para comparar tamanhos de vocabulário sem contaminar a avaliação, use o mesmo conjunto de treino para aprender cada tokenizer e mantenha validação/teste apenas para medição:

    python training/tokenizer_compare.py --train data/processed/train.jsonl --valid data/processed/validation.jsonl --test data/processed/test.jsonl --manifest data/processed/import_manifest.json --vocab-sizes 1024 2048 4096 8192 --output tokenizer-comparison.json

O relatório registra hashes dos arquivos, tempo de aprendizado, tamanho real do vocabulário, tokens por documento, bytes por token e velocidade de codificação. Isso mede compressão e custo do tokenizer — não determina sozinho qual vocabulário produz o melhor modelo. A escolha final exige treinar modelos comparáveis e avaliar perda e tarefas em dados nunca usados no ajuste.

Para avaliar um checkpoint em um fluxo completo de validação ou teste, sem amostragem aleatória, execute:

    python training/benchmark.py --checkpoint checkpoints/harunexa-baseline.pt --data data/processed/test.jsonl --output benchmark-report.json

O relatório registra hashes SHA-256 do checkpoint e dos dados, configuração, ambiente, quantidade de alvos avaliados, entropia cruzada média em bytes, perplexidade em bytes e velocidade. Use \`test.jsonl\` apenas depois de congelar o modelo; não escolha hiperparâmetros com base no conjunto de teste.

Para um teste curto em máquina limitada, reduza os parâmetros, por exemplo:

    python training/train.py --train data/processed/train.jsonl --valid data/processed/validation.jsonl --manifest data/processed/import_manifest.json --steps 5 --batch-size 2 --block-size 32 --layers 1 --heads 2 --width 32 --eval-interval 1 --eval-batches 1

Os arquivos de treino e validação precisam conter texto suficiente para o contexto escolhido. O script grava um checkpoint apenas quando a perda de validação melhora e gera um arquivo de métricas ao lado dele. A perda/perplexidade é medida em bytes, não em palavras ou tokens de um tokenizer subword. Treinar exige um computador/ambiente de execução com PyTorch; o iPhone pode abrir a interface e o GitHub, mas não é o ambiente adequado para treinar esse modelo.

**Limite importante:** esse baseline é um experimento pequeno para verificar o ciclo de treinamento, não um modelo conversacional pronto, nem algo comparável a GPT de grande escala. Ainda precisamos de um corpus real autorizado, tokenizer mais eficiente, treino em hardware adequado, avaliações independentes e iterações de arquitetura. Não iniciar treino com conteúdo cuja licença e origem não tenham sido revisadas.

## Princípios
- O modelo próprio permanece como único gerador central de respostas.
- Módulos auxiliares retornam dados estruturados, confiança e proveniência.
- Sem fallback silencioso para APIs de outros modelos.
- Segredos nunca ficam no frontend nem no Git.
- Cada módulo tem testes próprios e testes de integração.
- Datasets, configurações, checkpoints e relatórios devem ser versionados.
- O sistema deve admitir quando não há evidência suficiente.
- Não executar código enviado por usuários no servidor; limitar uploads e requisições e revisar segurança antes de qualquer lançamento.

## Eficiência do treinamento BPE

O treinador agrega documentos UTF-8 exatamente idênticos e preserva a multiplicidade de cada documento como peso nas frequências dos pares. Isso evita reprocessar cópias idênticas a cada merge sem alterar a ordem das merges; um teste compara o resultado com a implementação de referência anterior. O ganho depende da taxa de duplicação do corpus e não deve ser presumido para conjuntos em que quase todos os documentos são únicos. Use tokenizer_compare.py para medir o comportamento na base concreta antes de escolher o vocabulário.

## Primeiro corpus-piloto: shortlist documental

A shortlist inicial contém três edições de obras originais de Machado de Assis, com metadados individuais da Biblioteca Brasiliana Guita e José Mindlin (USP) marcando os itens como domínio público. Consulte [a revisão e as condições de aprovação](data/CORPUS_PILOT_SHORTLIST.md). **As três obras ainda estão pendentes de revisão humana; nenhuma foi aprovada, baixada ou incorporada ao corpus.** Não preencher a aprovação automaticamente.

## Pacote de revisão humana do piloto BBM/USP

As três edições candidatas agora têm fichas individuais de conferência, mapa de paginação, lista de elementos editoriais a identificar e campos vazios para a decisão humana. Comece por [BBM_PILOT_REVIEW_PACK.md](data/BBM_PILOT_REVIEW_PACK.md). As fichas são [Dom Casmurro](data/BBM_REVIEW_DOM_CASMURRO.md), [Memórias póstumas de Brás Cubas](data/BBM_REVIEW_MEMORIAS_POSTUMAS.md) e [Quincas Borba](data/BBM_REVIEW_QUINCAS_BORBA.md). Nenhuma aprovação é criada por esses documentos.

## Auditoria local de amostras de PDF

O utilitário \`scripts/audit_pdf_samples.py\` analisa apenas um PDF já existente no ambiente local. Não acessa a rede, não modifica o arquivo e não inclui o texto no corpus. Ele produz métricas por página, avisos e trechos de páginas distribuídas pelo documento. Consulte [o guia da auditoria local de PDF](data/PDF_SAMPLE_AUDIT.md).

Exemplo:

    pip install -r requirements-data.txt
    python scripts/audit_pdf_samples.py --pdf caminho/arquivo.pdf --sample-count 9 --output relatorios/auditoria.json


## Conectar o cérebro experimental ao site

A integração do navegador já usa o serviço nativo em `/health` e `/generate`. A implantação de demonstração está definida em [render.yaml](render.yaml), com instruções em [docs/RENDER_DEPLOY.md](docs/RENDER_DEPLOY.md). Ela busca o checkpoint smoke sintético no GitHub Actions, confere o SHA-256 e só então inicia o serviço. O endpoint configurado no site é `https://harunexa-rizik-api.onrender.com`.

**Aviso de qualidade:** o checkpoint disponível foi treinado por apenas 120 passos em um corpus sintético mínimo e ainda não passou na avaliação conversacional. A interface identifica a conexão como **EXPERIMENTAL**; conectar o serviço comprova transporte e inferência, não um cérebro conversacional pronto. Não envie dados pessoais ou conversas sensíveis para a demonstração pública.


## Expansão da biblioteca de conhecimento — 15/12/2026

A prioridade permanente é ampliar a biblioteca HARUNEXA em ciência, educação, história, cultura, dados públicos e conhecimento estruturado, mantendo o cérebro causal próprio como gerador central. A pesquisa de fontes, a camada metadata-only OpenAlex, o grafo CC0 do Wikidata e as regras de aquisição estão em [KNOWLEDGE_LIBRARY_EXPANSION_2026-12-15.md](docs/KNOWLEDGE_LIBRARY_EXPANSION_2026-12-15.md). O primeiro artefato OpenAlex contém metadados de descoberta somente; não autoriza o uso de artigos integrais. Toda obra/texto exige revisão de direitos por documento.


## Biblioteca avançada e rastreável

A expansão contínua da biblioteca HARUNEXA é uma prioridade do plano mestre. Começamos por dois artefatos de descoberta separados: metadados científicos OpenAlex CC0 e grafo estruturado Wikidata CC0, com manifestos e hashes. Eles não autorizam baixar ou treinar sobre artigos integrais. Consulte [o plano de expansão e direitos](docs/KNOWLEDGE_LIBRARY_EXPANSION_2026-12-15.md).

## Novos candidatos de instrução pt-BR — 15/12/2026

O lote v2 permanece com 33 diálogos originais, autorização só para treinamento interno privado e a aprovação registrada em `docs/PTBR_INSTRUCTION_CANDIDATES_V2.md`. Uso comercial e distribuição de pesos continuam proibidos. O contrato de CI desse arquivo não muda.

O lote v3, separado, tem 1.200 diálogos originais nas mesmas 12 categorias. O responsável pediu centenas ou milhares nesta conversa e o lote foi marcado como aprovado para treino privado, com a limitação explícita de que isso não é leitura humana independente de cada item. Contas e exemplos de código foram calculados no gerador. Não autoriza uso comercial, publicação do conjunto nem distribuição de pesos. Ver `docs/PTBR_INSTRUCTION_CANDIDATES_V3.md`.

Três livros do catálogo MEC foram triados individualmente, mas os arquivos digitais permanecem em HOLD até conferir a edição/transcrição: `docs/MEC_LIVROS_RIGHTS_TRIAGE_2026-12-15.md`.
