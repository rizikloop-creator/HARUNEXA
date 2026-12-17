# Plano gradual de evolução da HARUNEXA — 17/12/2026

## Objetivo operacional

- **Uso principal neste momento:** Qwen3 carregado localmente no PocketPal. A página `avaliacao.html` serve de apoio para copiar perguntas e registrar respostas; no iPhone, ela não possui ligação automática com a API HTTP local do PocketPal.
- **HARUNEXA:** permanece preservada como projeto de modelo próprio e laboratório experimental. Não é apresentada como modelo conversacional aprovado.
- **Comparação:** Qwen3 funciona como referência de avaliação com perguntas equivalentes. Respostas do Qwen3 não entram automaticamente no corpus de treino da HARUNEXA.

## Estado de partida confirmado

O serviço privado de avaliação da HARUNEXA carrega um checkpoint smoke de 120 passos, vocabulário 257 e contexto 64. O próprio serviço informa `not_conversation_validated`, geração pública bloqueada e caráter experimental. Esse artefato demonstra que a infraestrutura de inferência funciona; não demonstra capacidade conversacional. O checkpoint e seu hash devem permanecer preservados.

## Sequência de evolução e critérios de passagem

### Etapa 0 — preservar e medir

- Guardar checkpoints-base, manifests, hashes, configurações e relatórios já existentes.
- Registrar cada experimento em diretório/identificador próprio; nunca sobrescrever o baseline.
- Comparar HARUNEXA e Qwen3 com as mesmas perguntas, registrando versões, parâmetros e respostas sem misturar os históricos dos modelos.
- Não ativar a HARUNEXA como cérebro principal enquanto não passar por avaliação independente.

**Saída exigida:** baseline reprodutível, com artefatos identificados e nenhuma substituição silenciosa.

### Etapa 1 — qualidade e diversidade dos dados

- Validar origem, autoria, licença, integridade e autorização individual por documento.
- Detectar duplicatas exatas e aproximadas sem apagar respostas únicas e válidas.
- Agrupar famílias por origem, autoria, tarefa e estrutura antes de separar treino, validação e teste.
- Bloquear treino quando a diversidade mínima ou a independência dos conjuntos não estiver demonstrada.
- Preservar exemplos longos por janelas verificáveis; nunca truncar silenciosamente.
- Não usar o conjunto reservado de avaliação para treino ou seleção repetida de hiperparâmetros.

**Saída exigida:** manifesto auditável, hashes conferidos, zero vazamento entre divisões e diversidade demonstrada. Se algum item falhar, parar e relatar o bloqueio.

### Etapa 2 — tokenização e português

- Validar ida e volta de UTF-8, acentos, pontuação, símbolos e texto longo.
- Comparar os tokenizadores experimentais, incluindo BPE 2.048, em corpus representativo.
- Medir cobertura, bytes por token, fragmentação de palavras, custo de memória e perda de texto.
- Fixar um tokenizador somente quando o artefato, o hash e os testes forem reproduzíveis.

**Saída exigida:** nenhuma perda de caracteres, configuração versionada e aprovação dos testes de português antes de iniciar um treino maior.

### Etapa 3 — capacidade do Transformer

- Medir primeiro a capacidade real de CPU, RAM, armazenamento e tempo disponível.
- Testar alterações de largura, camadas, cabeças, contexto e orçamento de treino em experimentos isolados.
- Aumentar uma dimensão por vez quando isso permitir atribuir ganhos ou regressões.
- Acompanhar loss e perplexidade, mas também legibilidade, coerência, instruções, repetição, continuidade e factualidade.
- Manter o checkpoint-base intacto e publicar somente checkpoints experimentais com manifests e hashes.

**Saída exigida:** ganho reproduzível em validação e em tarefas reservadas, sem regressões críticas de português ou estabilidade. Não presumir que mais parâmetros, passos ou contexto significam melhor inteligência.

### Etapa 4 — treinamento conversacional (SFT)

- Só iniciar depois da aprovação das etapas de direitos, diversidade, tokenização e testes de integridade.
- Usar exclusivamente dados autorizados e com proveniência.
- Separar autores, origens, famílias e estruturas entre treino e avaliação.
- Confirmar aproveitamento integral das respostas, sem truncamento silencioso.
- Preservar o modelo-base e gerar um checkpoint SFT experimental separado.

**Saída exigida:** avaliação cega independente, relatório de erros e aprovação humana explícita antes de qualquer promoção.

### Etapa 5 — conhecimento, memória e ferramentas

- Implementar recuperação de documentos (RAG) com origem, trechos e referências.
- Manter memória explícita, editável e separada dos pesos do modelo.
- Adicionar pesquisa, cálculo e programação como ferramentas controladas, com resultados verificáveis.
- O modelo deve distinguir resposta gerada, informação recuperada e resultado de ferramenta; não inventar fontes nem dizer que executou algo que não executou.

**Saída exigida:** testes de fidelidade às fontes, segurança, continuidade e comportamento quando não sabe.

### Etapa 6 — áudio e visão

- Começar somente depois de o núcleo textual passar os critérios anteriores.
- Validar cada modalidade isoladamente, com direitos, dados, métricas e avaliação próprios.
- Integrar resultados de áudio/visão como evidências estruturadas para o modelo central; não tratar módulos auxiliares como substitutos do cérebro linguístico.
- Vídeo fica para uma etapa posterior, depois de áudio e visão estáveis.

**Saída exigida:** testes multimodais independentes e integração sem degradar o desempenho textual.

### Etapa 7 — promoção controlada

A HARUNEXA só pode substituir o Qwen3 como modelo de uso principal quando:
1. passar o benchmark reservado e a revisão humana cega;
2. apresentar respostas legíveis e úteis em português;
3. demonstrar qualidade em raciocínio, matemática, programação, conhecimento e diálogo;
4. não apresentar falhas críticas de factualidade, segurança, repetição ou continuidade;
5. tiver checkpoint, tokenizer, hashes, configuração e procedimento de reversão verificados.

Até lá, Qwen3 continua como modelo operacional de referência e HARUNEXA segue em desenvolvimento isolado. Nenhuma etapa deste plano autoriza, por si só, ingestão de dados ou início de treinamento.
