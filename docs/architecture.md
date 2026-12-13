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
