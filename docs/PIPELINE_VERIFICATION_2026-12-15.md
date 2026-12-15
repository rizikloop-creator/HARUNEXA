# HARUNEXA — verificação do fluxo de corpus até conversa

**Data da auditoria:** 15/12/2026  
**Repositório:** `rizikloop-creator/HARUNEXA`  
**Escopo:** conferência do estado publicado; nenhuma aprovação jurídica, humana ou de qualidade foi criada automaticamente.

## Resultado executivo

O fluxo de engenharia existe, mas o caminho de produção permanece **BLOQUEADO POR DADOS E QUALIDADE**. A CI recente passa, a API própria carrega um checkpoint e o frontend consulta o serviço; isso não significa que exista um modelo conversacional aprovado.

## 1. Corpus amplo em português brasileiro com direitos aprovados

- Common Voice Scripted Speech 26.0 — pt-BR foi selecionado e recebeu aprovação humana no nível do conjunto pelo responsável do projeto. O cartão do Mozilla Data Collective declara CC0-1.0, sujeito aos termos do MDC/Mozilla.
- O arquivo oficial de 122,18 MB não está presente no ambiente de execução verificado; não há SHA-256 local, inspeção do conteúdo real, revisão de privacidade por transcrição nem confirmação dos splits a partir do arquivo baixado.
- Common Voice é fala lida para ASR/linguística, aproximadamente 5h57, não um corpus de conversas, instruções ou raciocínio. O preparador disponível prepara apenas texto/transcrições, não os áudios.
- BC-TEXTO, Corpus Carolina, DOU, MEC Livros, BBM/Machado, Project Gutenberg e livros CC0 agregados continuam como candidatos/HOLD até validação da fonte, edição e direitos por documento. O registro de direitos ainda não contém linhas aprovadas e não há allowlist liberada.
- A cópia do Common Voice deve ser obtida diretamente pelo Mozilla Data Collective. Não a subir ao GitHub, não a espelhar ou re-hospedar, e não tentar identificar falantes.

**Resultado:** nenhum corpus externo amplo está liberado para pré-treinamento de produção.

## 2. Revisão e validação individual

- Foram lidas individualmente as 33 conversas originais da fila V2; a pré-revisão assistida verificou continuidade básica, clareza e consistência de exemplos.
- Foram corrigidos quatro vínculos de fontes claramente desalinhados: JavaScript functions, calor/transferência térmica, transições de fase/ebulição e SQL. Foi removida uma referência irrelevante a `const` de uma recomendação genérica de projeto.
- Esta pré-revisão assistida não substitui revisão humana final, validação factual independente, privacidade ou decisão jurídica.
- O responsável autorizou explicitamente os 33 diálogos somente para treinamento interno privado. Os 33 registros agora têm `INTERNAL-PRIVATE-TRAINING`, `user_authorized_synthetic` e `training_permission=yes`; uso comercial e distribuição de pesos permanecem `no`.
- A revisão humana final de qualidade continua pendente nos 33: `review_status=pending`, sem revisor/data preenchidos. Portanto, 0 estão prontos para treinamento.
- A fila anterior de 18 diálogos também permanece pendente.
- As três obras MEC selecionadas e as obras piloto BBM continuam em HOLD até inspeção do arquivo/edição digital exata e de seus elementos editoriais.

**Resultado:** autorização privada registrada em escopo limitado; pré-revisão assistida concluída; aprovação humana final de qualidade ainda não registrada.

## 3. Instruções e dados de qualidade

- Há 33 diálogos multi-turno originais em 12 categorias, com três turnos de usuário e três respostas por conversa.
- A autorização explícita do responsável foi registrada em `data/authorizations/ptbr_instruction_candidates_v2.authorization.json` e vinculada aos 33 registros: interno privado `yes`; comercial `no`; distribuição de checkpoint `no`.
- A revisão de qualidade ainda está pendente nos 33 registros: 0 aprovados e 0 prontos para SFT. O pré-audit separa `private_use_authorized`, `human_quality_review_approved` e `training_ready`.
- O benchmark fixo de 30 tarefas continua separado do treino; não pode ser reaproveitado como SFT.
- O lote anterior de 11 diálogos continua com autorização interna própria (9 treino/2 validação), sem uso comercial ou distribuição dos pesos.

**Resultado:** autorização privada dos 33 registrada; SFT permanece bloqueado até a revisão humana final de qualidade.

## 4. Treinamento e avaliação do candidato

- Smoke training do zero: 120 passos, 2 camadas, largura 64, vocabulário byte UTF-8 257, corpus sintético mínimo (15/5/3 documentos). Serve para provar o pipeline, não qualidade de linguagem.
- SFT privado anterior: 100 passos sobre 9 conversas de treino e 2 de validação; pequena queda de loss em apenas 128 tokens-alvo de validação.
- Na avaliação corrigida de 30 tarefas, as 30 respostas do modelo-base e as 30 do SFT continuaram ilegíveis. A avaliação multi-turno anterior também não encontrou respostas satisfatórias (0/6 para cada um dos três checkpoints testados).
- As notas humanas do benchmark continuam nulas. Não há modelo candidato aprovado.
- O checkpoint SFT do piloto foi efêmero; pesos não foram exportados nem retidos.

**Resultado:** treinamento experimental executado; candidato reprovado em qualidade conversacional; novo treinamento de produção não deve começar com dados pendentes.

## 5. Integração do modelo aprovado no serviço

- O frontend configura a URL HTTPS `https://harunexa-rizik-api-gmnc.onrender.com` e consulta `/health`.
- O cliente só chama `/generate` quando o serviço confirma `generation_enabled=true` e `quality_status=conversation_validated`. A checagem é repetida antes de cada geração.
- Logs do Render confirmam que o processo ativo carregou o checkpoint sintético de 120 passos: SHA-256 `ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0`, `quality_status=not_conversation_validated`, `experimental=true`.
- O endpoint está publicado num serviço Render Free e acessível pela configuração de rede pública; CORS/limite por IP não substituem autenticação forte. Não enviar dados pessoais ou conversas sensíveis à demonstração.
- O deploy ativo do Render corresponde ao commit `c11cc0a25178dc63cca20c4b9edb1b8c34add608`; a branch main avançou depois com documentação e dados de revisão. Nenhum checkpoint aprovado foi implantado.

**Resultado:** integração técnica existe em modo experimental, mas nenhum modelo aprovado está conectado para conversas.

## 6. Conversas reais no site

O chat real não foi liberado nem testado ponta a ponta nesta auditoria, porque o endpoint informa status de qualidade não aprovado e o cliente deve bloquear a geração. Os logs de requisição consultados não retornaram eventos de API no intervalo pesquisado. Não afirmar que uma conversa real foi validada.

**Resultado:** bloqueado até o modelo passar pelo benchmark, pontuação humana independente, aprovação de qualidade e atualização controlada do checkpoint/serviço.

## CI e estado do repositório

A execução `HARUNEXA checks` #1019 (run `49522741976`) concluiu com sucesso. As etapas incluíram `npm test`, compilação Python, validador do registro legal, suíte de testes unitários, pré-auditoria dos 33 candidatos e geração da fila de revisão BC-TEXTO. Isso confirma integridade do pipeline e testes, não licença nem capacidade conversacional.

## Próxima sequência necessária

1. Obter Common Voice 26.0 diretamente do MDC e executar staging local com SHA-256, revisão individual de privacidade/qualidade e preservação dos splits.
2. Concluir aprovação humana item a item dos 33 diálogos, registrando revisor e data; a autorização privada já está registrada, e comercialização/distribuição de pesos permanecem proibidas.
3. Obter e revisar novos textos pt-BR em escala por documento, com evidências primárias e direitos compatíveis com o uso e a distribuição pretendidos. O Common Voice sozinho é insuficiente.
4. Congelar manifestos e hashes aprovados; preparar splits por documento/conversa e manter o benchmark intocado.
5. Treinar um novo candidato em ambiente com compute adequado; comparar bits por byte, contexto em bytes, perda de resposta e geração humana.
6. Aprovar somente após pontuação humana independente em instruções, factualidade, clareza, segurança e seguimento multi-turno.
7. Somente então publicar o checkpoint aprovado, reforçar a autenticação do serviço e liberar conversas reais no site.

**Atualização de consentimento:** depois desta auditoria, o responsável autorizou o uso interno privado dos 33 diálogos. A autorização foi registrada sem promover `review_status`, sem mudar pesos/checkpoints e sem liberar comercialização ou distribuição. A qualidade humana continua pendente.
