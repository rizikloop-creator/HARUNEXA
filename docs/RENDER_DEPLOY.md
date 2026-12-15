# Publicar a API experimental da HARUNEXA no Render

## O que esta implantação faz

- Cria um serviço Docker para o cérebro nativo em PyTorch.
- Baixa o asset público `harunexa-synthetic-smoke.pt` da GitHub Release `harunexa-synthetic-smoke`.
- Confere o SHA-256 fixado em `HARUNEXA_EXPECTED_SHA256` antes de iniciar; a inicialização falha se o hash não corresponder.
- Expõe `GET /health` e `POST /generate` em HTTPS pelo Render.
- Restringe chamadas de navegador à origem GitHub Pages e limita cada IP a seis gerações por minuto.

A Release é pública e o download do asset não depende de token. Ao publicar um checkpoint novo, atualize o asset da Release e o SHA-256 correspondente em `render.yaml` e `scripts/start_render.sh`; nunca copie o hash do ZIP de um workflow para o hash do arquivo `.pt`.

## Criar o serviço pelo celular

1. Abra [Render Dashboard](https://dashboard.render.com/).
2. Entre ou crie sua conta.
3. Selecione **New → Blueprint**.
4. Conecte a conta GitHub e escolha `rizikloop-creator/HARUNEXA`.
5. Confirme o Blueprint `render.yaml` e aplique/crie os recursos.
6. Aguarde o deploy. Abra o serviço `harunexa-rizik-api` e copie a URL `https://...`.
7. Acrescente `/health` à URL. O JSON deve mostrar `"ready": true`, `"provider": "own-model"` e `"quality_status": "not_conversation_validated"`.
8. O site já aponta para `https://harunexa-rizik-api.onrender.com`. Se o Render entregar outro domínio, atualize `apiBaseUrl` em `harunexa-config.js` e ajuste `HARUNEXA_ALLOWED_ORIGINS` se a origem do Pages for diferente.

## Limites importantes

- O plano Free é para demonstração, não produção: serviços gratuitos entram em suspensão após 15 minutos sem tráfego e podem levar cerca de um minuto para acordar. O disco é efêmero; por isso, o checkpoint é baixado e validado novamente quando o contêiner inicia.
- O plano Free oferece 512 MB de RAM. Se o Render encerrar o contêiner por memória, será necessário reavaliar o tamanho do serviço. Não altere para plano pago sem conferir o custo e autorizar.
- O limite de seis requisições por IP/minuto usa o endereço encaminhado pelo proxy e é mantido em memória do processo; é um freio básico, não autenticação forte. CORS e cabeçalho Origin não impedem chamadas feitas fora do navegador. Trate o endpoint como demonstração pública; não envie dados pessoais/sensíveis ou segredos.
- A aplicação não grava corpos das mensagens nos logs, mas o tráfego é processado pelo provedor de hospedagem.
- O checkpoint atual usa 2 camadas, largura 64, contexto 64 e só 120 passos de treino sintético. Foi criado para validar o caminho técnico, não para responder bem. O site exibirá **EXPERIMENTAL** e pode produzir texto incoerente.

## Verificação após publicar

No navegador, abra o site e confirme **Cérebro conectado · EXPERIMENTAL**. Envie uma pergunta simples e confirme que a resposta vem do endpoint próprio. Se o cabeçalho disser que o endpoint está indisponível, confira o deploy e a URL de `apiBaseUrl`.

Não adicionar fallback para modelos de outros fornecedores.
