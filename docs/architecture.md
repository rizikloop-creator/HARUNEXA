# Arquitetura técnica

## Fluxo de uma interação
1. A aplicação recebe texto e/ou anexos.
2. Visão e ASR locais convertem anexos em observações estruturadas, com confiança e localização temporal/espacial quando aplicável.
3. O recuperador RAG busca trechos relevantes e devolve texto, identificador de documento e localização.
4. O orquestrador constrói um contexto delimitado e o envia ao **HARUNEXA GPT**.
5. O cérebro central interpreta a solicitação e produz a resposta final.
6. A camada de avaliação registra latência, falhas e métricas sem guardar conteúdo sensível desnecessariamente.

## Contratos dos módulos
- `language_core`: recebe mensagens e contexto; gera tokens. É a única autoridade geradora.
- `memory_retrieval`: retorna trechos e proveniência; não redige a resposta final.
- `vision`: retorna descrição estruturada/OCR, confiança e regiões; não conversa com o usuário.
- `audio_asr`: retorna transcrição, idioma provável, timestamps e confiança.
- `research`: retorna páginas/trechos, URLs e datas; evidência externa deve ser identificada.
- `evaluation`: executa testes isolados e ponta a ponta.

## Regra de não substituição
Nenhum adaptador pode chamar outro LLM para gerar respostas em nome do cérebro. Modelos auxiliares permitidos são estritamente perceptivos (OCR, ASR, embeddings, detecção/descrição visual) e devem ser locais quando possível. Toda chamada ao cérebro usa o checkpoint oficial HARUNEXA e registra a versão.

## Evolução de escala
O ByteGPT é apenas um teste do pipeline de treino. Antes de aumentar parâmetros, selecionar tokenizer subword, arquitetura validada, corpus amplo licenciado, infraestrutura GPU e avaliação independente. Treino de fronteira exige escala de dados e computação muito superior a um celular ou execução simples no GitHub Actions.

## Implementação experimental v1 — motor próprio e cognição funcional

O contrato do motor foi dividido em cliente browser (src/core/engine.js) e serviço nativo de inferência (training/serve.py). O serviço carrega o checkpoint PyTorch e o tokenizer embutido, valida compatibilidade de vocabulário e, quando configurado, SHA-256. Endpoints: GET /health e POST /generate. Nenhuma chamada a LLM externo é permitida.

A memória de longo prazo inicial é explícita e local ao navegador (src/core/memory.js); o histórico recente continua separado. O planejador (src/core/planner.js) persiste objetivos e estados de etapa, exigindo ordem de conclusão. O orquestrador inclui memórias relevantes e plano ativo no contexto (src/core/orchestrator.js). A revisão de rascunho (src/core/reflection.js) verifica apenas sinais estruturais; não é verificação semântica, factual ou de segurança.

O serviço de inferência está preparado para execução local e a interface usa harunexa-config.js para conhecer o endpoint remoto. GitHub Pages, isoladamente, não hospeda esse processo Python: é necessária uma máquina/serviço Python persistente para a interface enviar geração real. Não colocar credenciais em arquivos JavaScript públicos.

**Limites:** o checkpoint BPE-2048 de 15k é um modelo base treinado em literatura, sem fine-tuning conversacional. Geração real não equivale à qualidade do ChatGPT. Memória/planos ainda não executam ações externas automaticamente. Pesquisa web, PDF, OCR, ASR e visão permanecem adaptadores futuros, não funcionalidades prontas.
