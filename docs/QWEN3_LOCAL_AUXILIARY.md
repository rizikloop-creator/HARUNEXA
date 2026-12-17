# Qwen 3 local como auxiliar da HARUNEXA

**Estado: integração local preparada; instalação e execução no computador do proprietário ainda não foram confirmadas.**

## Objetivo e limites

Qwen3-0.6B é um modelo auxiliar local para comparação e geração de rascunhos isolados. Ele não substitui o Transformer próprio da HARUNEXA, não é fallback do site público e não participa automaticamente do treino.

A HARUNEXA continua sendo o único cérebro que poderá ser ativado como principal depois de passar nos gates independentes de qualidade. O serviço público atual permanece fail-closed.

## Por que 0.6B e Q4_0

- Modelo: `ggml-org/Qwen3-0.6B-GGUF:Q4_0`.
- Runtime: `llama.cpp`, com endpoint local compatível com Chat Completions.
- Quantização: Q4_0, para reduzir memória frente a pesos de maior precisão.
- Contexto inicial: 2.048 tokens; aumente somente depois de medir RAM e estabilidade.
- Execução: CPU por padrão (`-ngl 0`); não depende de GPU NVIDIA recente.

A página do modelo declara licença Apache-2.0. Isso se refere ao repositório/modelo indicado e não concede, por si só, direitos sobre quaisquer dados que decidamos treinar ou distribuir.

## Instalação local com Docker

Requisitos: Docker Desktop/Engine ativo, conexão para baixar a imagem e o GGUF, espaço em disco e RAM suficiente. O script mantém o serviço preso ao loopback local (127.0.0.1), não o publica na internet.

No computador que executará a avaliação:

```bash
sh scripts/run_qwen3_local.sh
```

O serviço ficará em `http://127.0.0.1:8081`; a API de chat é `/v1/chat/completions`. A primeira execução baixa a imagem e o modelo. Use Ctrl+C para encerrar.

Ajustes opcionais:

```bash
QWEN_THREADS=4 QWEN_CONTEXT=2048 QWEN_PORT=8081 sh scripts/run_qwen3_local.sh
```

O número de threads deve ser ajustado à CPU. A configuração é CPU-only de propósito, para evitar dependência de drivers antigos ou de uma GPU específica.

### Execução sem Docker

Instale uma versão recente do `llama.cpp` que suporte Qwen3 e execute:

```bash
llama-server -hf ggml-org/Qwen3-0.6B-GGUF:Q4_0 --host 127.0.0.1 --port 8081 -c 2048 -t 4 -ngl 0
```

Se o nome do quantizador não for reconhecido pela versão instalada, atualize o `llama.cpp` e confira a página do repositório GGUF antes de tentar outro arquivo.

## Subir o HARUNEXA para avaliação local

O serviço nativo já possui a rota protegida `/personal-test`. Para comparação, use um checkpoint experimental imutável em uma instância local separada — nunca configure o token no serviço público.

Em um terminal na raiz do repositório, defina um token aleatório de pelo menos 32 caracteres e inicie o serviço:

```bash
export HARUNEXA_PERSONAL_TEST_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m training.serve \
  --checkpoint /caminho/absoluto/para/checkpoint-experimental.pt \
  --host 127.0.0.1 --port 8765 --device cpu \
  --expected-sha256 SHA256_CONFIRMADO_DO_CHECKPOINT
```

Mantenha esse terminal aberto. Em outro terminal, exporte **o mesmo token** em `HARUNEXA_PERSONAL_TEST_TOKEN`, inicie o Qwen e rode o comparador. O caminho e o SHA devem corresponder ao checkpoint realmente baixado e verificado; não use um arquivo parcial ou um modelo que não tenha sido identificado.

A API de avaliação só libera o checkpoint experimental para aquele endpoint local protegido. O serviço público continua bloqueado até revisão humana independente.

## Comparação pareada e cega

O comparador usa o mesmo texto de usuário para os dois endpoints e os mesmos limites de geração. O template interno de cada modelo continua sendo o seu próprio template, portanto a comparação é equivalente em conteúdo e parâmetros, não em tokenização interna.

1. Inicie Qwen localmente.
2. Inicie um serviço HARUNEXA **isolado para avaliação**, com checkpoint imutável e a rota `/personal-test` protegida por `HARUNEXA_PERSONAL_TEST_TOKEN` (mínimo 32 caracteres). Não configure esse segredo no serviço público.
3. Defina a variável de ambiente `HARUNEXA_PERSONAL_TEST_TOKEN` no terminal.
4. Rode um smoke test de duas tarefas:

```bash
python scripts/compare_local_models.py --limit 2 --output /caminho/privado/harunexa-qwen-smoke.jsonl
```

5. Se os serviços estiverem estáveis, rode as 30 tarefas:

```bash
python scripts/compare_local_models.py --output /caminho/privado/harunexa-qwen-blind.jsonl
```

O relatório JSONL embaralha por tarefa as etiquetas de resposta A/B e não inclui respostas de referência nem critérios de correção. O arquivo adjacente `.key.json` contém a identidade dos modelos e os tempos; mantenha-o privado e separado dos avaliadores. A pontuação semântica deve ser humana e cega: legibilidade pt-BR, factualidade, cumprimento da instrução, coerência, completude e honestidade. Nenhum placar automático de heurísticas aprova conversação.

O benchmark é somente avaliação. Não copiar suas perguntas/respostas para treino, não ajustar o modelo com base no teste final reservado e não usar o arquivo de chave durante a revisão humana.

## Dados sintéticos e direitos

Para melhorar o Transformer próprio, priorize:
- diálogos e explicações escritos originalmente por humanos com autorização explícita para treinamento interno;
- exemplos revisados individualmente quanto a factualidade, naturalidade pt-BR, segurança, privacidade, completude e originalidade;
- proveniência por registro, hash, autoria, origem e finalidade autorizada;
- divisão por famílias/origem/autoria/tarefa/estrutura antes da separação treino/validação/teste;
- validação final escrita por pessoa diferente dos autores do conjunto de treino.

Saídas do Qwen não entram automaticamente no SFT nem no pré-treino. Podem, no máximo, ser guardadas como candidatos separados para revisão de qualidade e direitos; qualquer uso posterior exige decisão documentada, sem misturar benchmark e treino. Não usar saídas de ChatGPT/OpenAI para desenvolver o modelo. Não reutilizar lotes que tenham sido retirados ou marcados como pendentes/hold.

## Plano de evolução do Transformer próprio

O candidato Gutenberg BPE-2048/15k produziu métrica estatística no texto de teste, mas não demonstrou respostas conversacionais compreensíveis nas tarefas inspecionadas. Não basta continuar o mesmo checkpoint por mais passos.

Próxima sequência:
1. concluir a revisão dos PRs de loader/checkpoint, eficiência de treino e validação SFT, sem mesclar branches incompatíveis às cegas;
2. fechar uma nova base de dados autorizada, com volume e diversidade de pt-BR adequados ao objetivo;
3. escrever/revisar exemplos originais de instrução e diálogo em lote separado;
4. verificar família, autoria, direitos, PII, duplicatas e cobertura integral; congelar uma validação independente;
5. treinar um novo candidato preservando todos os checkpoints e tokenizadores anteriores;
6. medir loss/bits por byte, tempo, estabilidade, qualidade das gerações e resultados cegos;
7. fazer SFT somente depois de o pré-treino gerar português legível e o conjunto de instruções estar aprovado;
8. repetir a avaliação em conjunto reservado, revisar manualmente e manter `generation_enabled=false` até aprovação.

## Restrições de hospedagem

Não instalar este GGUF no Render Free atual. O `render.yaml` do projeto seleciona `plan: free`, e o plano operacional documentado anteriormente limita essa instância a 512 MB; o GGUF oficial Qwen3-0.6B Q8_0 tem 639 MB, antes do runtime e do cache. Mesmo o Q4_0 exige medição real de memória e não deve ser presumido compatível com essa instância. O serviço auxiliar deve rodar no computador local, em uma máquina própria com RAM suficiente ou em um runner temporário separado; nunca no mesmo serviço público com fallback automático.

Não expor a porta 8081 à internet. Para acessar de outro aparelho na rede local, desenhar autenticação, CORS, firewall e TLS primeiro. Não inserir tokens em JavaScript público, Git ou relatórios compartilhados.

## Referências oficiais

- Modelo Qwen3-0.6B-GGUF e licença: https://huggingface.co/Qwen/Qwen3-0.6B-GGUF
- Quantização Q4_0 de Qwen3-0.6B: https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF
- Execução Qwen3 com llama.cpp: https://github.com/QwenLM/Qwen3/blob/main/docs/source/run_locally/llama.cpp.md
- Estado do treinamento e dos gates: `docs/ROADMAP_MASTER.md`, PR #26 e PR #31.


## Uso confirmado no iPhone 13

O fluxo realmente testado pelo responsável está documentado em `docs/IOS_QWEN3_WORKFLOW.md`: PocketPal no iPhone com `Qwen3-0.6B-Q8_0.gguf` (639 MB). O script Docker deste documento é uma alternativa para computador/servidor próprio e baixa Q4_0; não é um instalador para iOS nem executa o mesmo arquivo Q8_0 do iPhone. A integração HTTP automática com o app não faz parte do fluxo gratuito padrão. A comparação manual no celular é exploratória até ser possível igualar e registrar os parâmetros nos dois modelos.

Antes de novos experimentos de treinamento, aplicar também o gate de diagnóstico `docs/HARUNEXA_DIAGNOSTIC_GATE.md`.
