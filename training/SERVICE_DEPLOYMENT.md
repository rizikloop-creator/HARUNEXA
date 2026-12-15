# Serviço próprio da HARUNEXA — execução local e integração

O frontend já usa `src/core/engine.js` para chamar os endpoints `GET /health` e `POST /generate`. O serviço Python em `training/serve.py` carrega o checkpoint local, reconhece a arquitetura legada ou atual e não faz fallback para outro modelo.

## Pré-requisitos

- Docker e Docker Compose, ou Python 3.12 com as dependências de `requirements-training.txt` e `requirements-training-fast.txt`.
- Um checkpoint local íntegro e seu tokenizer correspondente embutido no checkpoint.
- Para checkpoint legado, manter o carregador `training.checkpoint_compat`; não tentar carregar os pesos antigos como RoPE/RMSNorm.
- Não usar checkpoint cujo status de direitos impeça o uso pretendido. Os dois checkpoints Machado de 15k continuam em revisão de direitos; a validação técnica não libera uso comercial nem distribuição.

## Execução local com Docker

1. Copie `.env.example` para `.env` e altere `HARUNEXA_CHECKPOINT_PATH` para o caminho absoluto do seu checkpoint.
2. Execute `docker compose up --build`.
3. Verifique `http://127.0.0.1:8765/health`. A resposta deve indicar `provider: own-model`, arquitetura, passo, SHA-256 e tokenizer.
4. Sirva os arquivos do frontend por um servidor local, por exemplo na origem `http://localhost:5500`.
5. Em `harunexa-config.js`, configure `apiBaseUrl: "http://127.0.0.1:8765"`. Não inclua tokens privados nesse arquivo.
6. Abra o frontend e confirme que o status mostra o checkpoint, não apenas “endpoint configurado”.

O Compose publica a porta somente em `127.0.0.1`; o serviço não fica acessível pela rede pública por padrão. Para interromper: `docker compose down`.

## Execução direta sem Docker

```bash
python -m pip install -r requirements-training.txt
python -m pip install -r requirements-training-fast.txt
python -m training.serve \
  --checkpoint /caminho/absoluto/harunexa.pt \
  --host 127.0.0.1 --port 8765 --device cpu \
  --expected-sha256 SHA256_DO_CHECKPOINT
```

Para o modelo BPE, a biblioteca `tokenizers` é necessária. O JSON do tokenizer deve estar dentro do checkpoint. Não trocar sidecars entre BPE-1024 e BPE-2048.

## Integração com GitHub Pages

O domínio da página publicada tem origem `https://rizikloop-creator.github.io`. Para apontar o frontend para um serviço remoto, `apiBaseUrl` precisa ser a origem HTTPS do serviço, sem acrescentar `/health` ou `/generate`; o cliente anexa essas rotas.

**Ainda não configure um backend público sem proteção.** CORS não é autenticação: qualquer cliente pode enviar HTTP diretamente ao endpoint. O serviço atual não oferece login nem autenticação por usuário. Antes de expor o endpoint à internet, coloque-o atrás de uma camada autenticada, com HTTPS, limitação de taxa, limites de custo/uso e controles de acesso; não exponha um checkpoint sem aprovação dos direitos. Uma chave embutida em `harunexa-config.js` seria pública e não resolveria isso.

Até existir uma hospedagem privada e autenticada, manter `apiBaseUrl` vazio no site público é intencional e correto. A interface informa que não há núcleo conectado, em vez de inventar respostas. O GitHub Pages hospeda apenas o frontend estático; não executa PyTorch nem o serviço Python.

## Verificação após conectar

- `GET /health`: `ready=true`, `provider=own-model`, model_id, checkpoint SHA, passo, arquitetura e tokenizer.
- `POST /generate`: envia uma lista de mensagens e opções; a resposta deve conter o texto e o identificador do modelo.
- Testar conversa com mais de um turno, depois salvar explicitamente uma memória no painel e iniciar uma nova conversa. O contexto local só é injetado quando houver correspondência lexical; a memória não é automaticamente inferida nem salva.
- Adicionar ao `KnowledgeStore` somente fontes que já passaram pelo registro de direitos; a busca atual é lexical, não pesquisa na internet.
- A avaliação semântica, factual e de raciocínio exige revisão humana; o serviço não afirma que a reflexão por regex verifica fatos.

## Limite atual

A integração de código entre navegador e API está pronta para configuração, mas o site publicado ainda não está conectado: não há URL de backend remoto, autenticação ou infraestrutura de hospedagem configurada. Este documento fornece execução privada local e define o bloqueio de segurança para produção.
