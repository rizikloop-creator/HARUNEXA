# Modo de avaliação pessoal protegido (experimental)

Este modo permite observar a geração do checkpoint atual sem alterar seu status de qualidade e sem abrir a geração pública.

## Ativação no serviço isolado

1. Configure no ambiente do serviço de avaliação a variável secreta `HARUNEXA_PERSONAL_TEST_TOKEN` com um valor aleatório de pelo menos 32 caracteres. Nunca coloque o token no Git, em HTML, no JavaScript do navegador, em logs ou em mensagens.
2. Mantenha `HARUNEXA_EXPECTED_SHA256` apontando para o SHA-256 do checkpoint que será avaliado.
3. Restrinja `HARUNEXA_ALLOWED_ORIGINS` ao endereço privado da interface de avaliação e mantenha HTTPS.
4. Não configure esse segredo no serviço público atual. O ideal é um serviço Render separado, com acesso privado e o mesmo artefato/checkpoint imutável.
5. Faça deploy somente deste branch em um serviço de avaliação separado depois de revisão do PR. Não altere o serviço público nem o branch `main`.

## Chamada

Envie POST para `/personal-test` com:
- `Authorization: Bearer <TOKEN>`
- `Content-Type: application/json`
- corpo no formato `{"messages":[{"role":"user","content":"..."}],"options":{"max_new_tokens":48}}`

O endpoint aceita somente token válido, aplica limite de 3 chamadas por minuto por cliente e retorna campos explícitos `experimental: true` e `personal_evaluation_only: true`. Token ausente/incorreto retorna 404. O endpoint público `/generate` continua sem o opt-in e permanece bloqueado para checkpoints não validados.

## Limites e privacidade

- O token não é fornecido por este PR; deve ser gerado e guardado como segredo no serviço isolado.
- Não há armazenamento de prompts pelo endpoint; ainda assim, evite enviar dados pessoais, segredos ou informações sensíveis.
- A geração experimental não altera `quality_status`, `generation_enabled`, pesos, tokenizer ou checkpoint.
- Não use as respostas como dados de treinamento. Os diálogos V4 permanecem excluídos.
- Saídas podem ser incoerentes, truncadas ou ilegíveis. Registre-as apenas como evidência de avaliação, nunca como respostas aprovadas.
