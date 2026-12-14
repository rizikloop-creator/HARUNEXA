# HARUNEXA — motor e camada cognitiva v1

**Estado:** integração experimental em validação.  
**Objetivo:** conectar o Transformer próprio existente à interface estática, sem chamar outro LLM.

## Checkpoint identificado

O artefato de treinamento existente `harunexa-machado-bpe2048-context220-15k` contém o checkpoint:
- 15.000 passos, inicialização do zero;
- vocabulário BPE 2.048, contexto 220;
- 4 camadas, 4 heads, largura 128;
- tokenizer `fast-byte-bpe` serializado dentro do próprio checkpoint;
- SHA-256: `3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35`.

A proveniência continua com `PENDING_INDEPENDENT_HUMAN_REVIEW` para os direitos do corpus. Por isso, o checkpoint é usado nesta etapa apenas para validação técnica interna. Não publicar os pesos, não revendê-los e não iniciar treinamento adicional com esse corpus antes da revisão de direitos.

## Componentes adicionados

- `training/serve.py`: servidor HTTP nativo com `GET /health` e `POST /generate`; carrega checkpoint e tokenizer correspondentes, verifica SHA-256 opcional e faz geração com PyTorch.
- `training/smoke_checkpoint.py`: teste reproduzível do checkpoint real, verificando hash, passo, configuração, tokenizer e saída não vazia.
- `src/core/engine.js`: contrato de cliente HTTP do modelo próprio; não gera respostas falsas quando a API não está configurada.
- `src/core/memory.js`: memória longa explícita em localStorage, salva apenas com `/lembrar`, pesquisável e removível.
- `src/core/planner.js`: planos persistentes e etapas ordenadas, com transições validadas.
- `src/core/reflection.js`: verificações estruturais de saída (vazio, eco, repetição); não é verificador semântico ou factual.
- `src/core/orchestrator.js`: injeta instruções, memórias relevantes e o plano ativo na chamada ao modelo.
- `src/app.js`: liga interface, motor, memória, planos e anexos de texto.

## Executar o servidor localmente

Baixe o checkpoint e os arquivos do tokenizer pelo artefato GitHub Actions acima, sem adicioná-los ao repositório. No ambiente Python com dependências `requirements-training.txt` e `requirements-training-fast.txt` instaladas:

```bash
python -m training.serve \
  --checkpoint outputs/harunexa-machado-bpe2048-context220-15k.pt \
  --expected-sha256 3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35 \
  --host 127.0.0.1 --port 8765
```

O checkpoint traz o tokenizer dentro do estado serializado; não é necessário fornecer um arquivo separado. O serviço responde em `http://127.0.0.1:8765/health` e `/generate`.

Para apontar a interface a um backend HTTPS, configure `apiBaseUrl` em `harunexa-config.js`. Essa configuração é pública: nunca coloque chaves privadas no JavaScript do navegador. Em produção, restrinja origens CORS e proteja o serviço com autenticação/limite de requisições no proxy ou na plataforma de hospedagem. Não exponha uma instância sem proteção na internet.

## Comandos da memória e dos planos

- `/lembrar texto`: salva um registro explicitamente autorizado pelo usuário neste navegador.
- `/memoria`: lista os registros e seus IDs.
- `/esquecer ID`: remove um registro.
- `/limpar-memoria`: apaga toda a memória local.
- `/plano objetivo :: etapa 1 | etapa 2`: cria um plano persistente.
- `/planos`: lista planos.
- `/etapa ID número iniciar|concluir|bloquear`: atualiza uma etapa na ordem definida.

Memória e planos são locais ao navegador e não sincronizam entre dispositivos. Etapas são rastreadas, mas ainda não executam ações externas automaticamente.

## Anexos e capacidades ainda não conectadas

A interface aceita texto simples, Markdown, CSV e JSON até 500 KB, limitado a um trecho de contexto. PDF com imagens, OCR, ASR/áudio, percepção visual e pesquisa web ainda não têm adaptadores operacionais no produto. Não devem ser apresentados como recursos prontos.

## Limites de capacidade

O checkpoint foi pré-treinado em literatura de Machado de Assis, não recebeu supervised fine-tuning conversacional aprovado nem treinamento de preferências. Conectar o motor comprova inferência real, mas não o torna equivalente ao ChatGPT. Respostas podem ser literárias, confusas ou incorretas. A camada de reflexão atual detecta apenas problemas estruturais e não valida fatos.

Próximas etapas: executar o smoke test com o checkpoint real; avaliar respostas no benchmark congelado; obter corpus pt-BR contemporâneo com direitos aprovados; depois implementar adapters de pesquisa/arquivos/percepção e treinar capacidades de instrução somente com dados aprovados.
