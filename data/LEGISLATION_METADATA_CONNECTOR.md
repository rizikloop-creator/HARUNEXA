# HARUNEXA — conector de metadados legislativos

**Estado:** implementação inicial do extrator Schema.org/Legislation; coleta ao vivo ainda precisa de execução e verificação funcional no ambiente de CI.

## Evidência oficial confirmada

- O portal do Senado informa que o LexML publica metadados de normas federais em JSON-LD, usando Schema.org/Legislation, e orienta extrair o bloco `<script type="application/ld+json">` da página de cada norma: https://projeto.lexml.gov.br/institucional/noticias/portal-lexml-disponibiliza-metadados-das-normas-juridicas-federais-com-marcacao-schema-org-legislation-1
- A página real da Lei nº 11.340/2006 no LexML expõe URN, título, data, ementa e links para publicação original e texto atualizado: https://www.lexml.gov.br/urn/urn:lex:br:federal:lei:2006-08-07;11340
- O Senado documenta serviços SIGEN para pesquisa e detalhamento por URN, código e tipo/número/ano: https://www12.senado.leg.br/dados-abertos/conjuntos?grupo=legislacao&portal=legislativo
- A página do webservice de pesquisa do Senado aponta para Swagger, mas o esquema OpenAPI não foi recuperado nesta revisão. Portanto, nenhum cliente SIGEN foi inventado.
- O LexML documenta pesquisa SRU/XML, mas a URL concreta de serviço e o acesso automatizado precisam de validação funcional antes de ativar esse adaptador. A existência do protocolo não prova que o endpoint responde a robôs.

## O que o código faz

`scripts/harvest_legislation_metadata.py` recebe uma lista explícita de URLs HTTPS em hosts oficiais allowlisted, baixa somente HTML limitado a 2 MB, procura JSON-LD Schema.org/Legislation e grava campos descritivos mínimos, hash do bloco de metadados e proveniência.

- Não coleta texto integral.
- Não segue redirecionamento para fora dos hosts permitidos.
- Não aceita domínios arbitrários.
- Deduplica por identificador.
- Registra erros sem copiar corpos de documentos.
- Mantém `training_allowed=false`, `embedding_allowed=false` e `rag_allowed=false` em todos os registros.

## Execução controlada

Após merge/checkout:

```bash
printf '%s\\n' 'https://www.lexml.gov.br/urn/urn:lex:br:federal:lei:2006-08-07;11340' > data/legislation_metadata_urls.txt
python scripts/harvest_legislation_metadata.py --urls-file data/legislation_metadata_urls.txt --output reports/legislation-metadata.json
python -m unittest tests.test_harvest_legislation_metadata -v
```

A lista é deliberadamente pequena e contém apenas uma página de norma identificada. O manifesto gerado é metadado candidato, não texto para RAG ou treino.

## Limitações e próximo gate

1. Executar os testes unitários e a coleta de uma URL em GitHub Actions.
2. Confirmar se o JSON-LD está presente no HTML entregue a clientes automatizados (HTTP 200 sozinho não basta).
3. Verificar o link oficial de texto original no Planalto/DOU/Senado e comparar a versão exata separadamente.
4. Recuperar o OpenAPI/Swagger do SIGEN e validar os parâmetros antes de implementar seu adaptador.
5. Validar endpoint SRU do LexML com resposta XML real, incluindo `explainResponse` ou `searchRetrieveResponse`; uma página HTML de desafio não é sucesso.
6. Revisar termos, privacidade e direitos por ato. Nenhum registro fica aprovado automaticamente.

**Decisão:** etapa de conector em desenvolvimento; não iniciar ingestão textual, embeddings, RAG ou treinamento nesta fase.


## Resultado da primeira coleta automatizada e adaptação

A execução real confirmou que a página LexML servida ao runner não apresentou o bloco JSON-LD documentado na resposta HTTP recebida, apesar da documentação institucional indicar esse formato. O conector foi adaptado para usar um fallback estritamente limitado aos metadados visíveis da página (título, descrição, data e identificador da URL), com `extraction_method` explicitando o método. Esse fallback também foi implementado para a ficha de legislação do Senado. Ele não baixa texto integral e não usa ementas longas como texto de treino. A próxima execução exige pelo menos dois registros (LexML e Senado), e as permissões continuam todas falsas. O uso do fallback não prova que a API SIGEN foi consumida: o adaptador SIGEN continua pendente de validação do Swagger.
