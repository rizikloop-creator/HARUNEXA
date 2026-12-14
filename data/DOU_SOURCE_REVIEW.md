# HARUNEXA — revisão documental do recorte Diário Oficial da União

**Fonte candidata:** `dataseek/ptbr-dou`  
**Snapshot:** commit `23d9aef6ab7744ae76ef3af222ec82ec5cc66772`  
**Decisão:** candidato de domínio jurídico/administrativo em português formal; **não aprovado ainda para treinamento**.

## 1. O que a fonte declara

O cartão do conjunto descreve 20.124 matérias do Diário Oficial da União de 2025–2026, seções DO1 e DO1E. O esquema inclui identificadores INLABS, tipo/categoria/classe de matéria, data, número da edição, página, URL do PDF oficial, título, ementa, texto integral e contagens. O cartão informa aproximadamente 75,63 milhões de caracteres (estimativa de 16,81 milhões de tokens) e arquivo Parquet de cerca de 0,04 GB.

O snapshot escolhido tem um commit identificável. No commit consultado, `data/data_0.parquet` é um objeto Git LFS de 30.169.798 bytes e SHA-256 declarado `44faec35a011fd9eab3aee68e4668dcdd7641bc4dfe76eb7305fac17ffe8d607`. Não usar `main` sem fixar novamente a revisão e o hash.

Fontes:
- Dataset e cartão: https://huggingface.co/datasets/dataseek/ptbr-dou
- Commit fixado: https://huggingface.co/datasets/dataseek/ptbr-dou/commit/23d9aef6ab7744ae76ef3af222ec82ec5cc66772
- Origem: INLABS / Imprensa Nacional — https://inlabs.in.gov.br/
- Dados abertos da Imprensa Nacional: https://www.gov.br/imprensanacional/pt-br/acesso-a-informacao/dados-abertos

## 2. Base autoral e seus limites

O cartão declara CC0 1.0 e aponta o art. 8º da Lei 9.610/1998 para textos de atos oficiais. O cartão contém uma referência tipográfica incorreta a “art. 8 § I”; a disposição pertinente é o **art. 8º, inciso IV**, que lista textos de tratados, leis, decretos, regulamentos, decisões judiciais e demais atos oficiais entre os materiais não protegidos por direito autoral.

Isso não autoriza presumir que qualquer conteúdo presente em qualquer matéria do DOU seja automaticamente um ato oficial sem direitos de terceiros. A auditoria deve verificar o tipo de matéria, a origem, o PDF oficial e excluir ou revisar conteúdos incorporados que não sejam o próprio ato oficial. A proteção autoral de compilações e outros direitos eventualmente incidentes também não é resolvida apenas por este artigo.

A Imprensa Nacional descreve seus dados abertos como informação reutilizável com crédito à fonte, e o INLABS disponibiliza PDFs/XML do DOU. Manter atribuição explícita a **INLABS / Imprensa Nacional** e citar também o dataset `dataseek/ptbr-dou`, como pede o publicador.

Referências:
- Lei 9.610/1998, art. 8º, IV: https://www.planalto.gov.br/ccivil_03/leis/l9610.htm
- Dados abertos da Imprensa Nacional: https://www.gov.br/imprensanacional/pt-br/acesso-a-informacao/dados-abertos
- INLABS — repositório oficial: https://github.com/Imprensa-Nacional/inlabs

## 3. Riscos de privacidade e qualidade informados pelo publicador

O cartão declara expressamente que o texto **não passou por higienização de dados pessoais**. Podem existir URLs, e-mails, telefones e nomes de pessoas. Também declara que não há filtragem de segurança além de verificações básicas de idioma e caracteres; spam, discurso de ódio e conteúdo adulto podem permanecer.

A origem oficial não torna dados pessoais automaticamente adequados para treino. Todo o conjunto deve passar por:
1. detecção de e-mail, telefone e identificadores pessoais;
2. revisão dos casos sinalizados, distinguindo dados de contato institucionais de dados pessoais;
3. análise de nomes e dados sensíveis em contexto, que regex simples não detecta;
4. revisão de spam, duplicações, texto quebrado, anexos e conteúdo de terceiros;
5. conferência de amostras com o PDF oficial.

Não publicar os textos ou relatórios com trechos sensíveis durante a auditoria. O relatório automatizado deve guardar apenas índices/IDs e contagens de sinalizadores, sem copiar o corpo da matéria.

## 4. Papel na base HARUNEXA

Este recorte tem valor como **complemento formal/jurídico-administrativo**. Não representa conversa cotidiana, gíria, literatura, explicação didática ou variedade geral do português brasileiro. Não deve compor sozinho o primeiro corpus geral, nem dominar a mistura de treinamento. Após aprovação, limitar sua participação e medir separadamente seus efeitos no benchmark.

A avaliação pt-BR de 30 tarefas continua congelada e fora do treinamento.



## 7. Resultado da auditoria real do snapshot fixado

**Execução:** GitHub Actions, run [49191069316](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49191069316), commit do pipeline `9ff3bc08e6ff7826dba4d627686fe99c55f3d6d8`. O workflow terminou com sucesso.

Verificações de integridade:
- Parquet: 30.169.798 bytes.
- SHA-256: `44faec35a011fd9eab3aee68e4668dcdd7641bc4dfe76eb7305fac17ffe8d607` (correspondente ao snapshot fixado).
- Linhas esperadas e auditadas: 20.124.
- Erros de JSON: 0.
- IDs `id_materia` duplicados: 0.
- Caracteres do corpo examinados em memória: 75.633.413.
- Hosts dos PDFs: todos os 20.124 links usam `pesquisa.in.gov.br`.

Resultado da triagem automática:
- 18.718 `candidate_for_human_review`: passaram nas verificações básicas do auditor, mas **não estão aprovados**.
- 1.406 `hold_review_required`: precisam de revisão específica.
- 1.339 registros têm ao menos um sinalizador heurístico de privacidade/conteúdo. Os tipos de sinalizador foram: 1.201 ocorrências de termos associados a contexto sensível, 120 telefones, 32 CPFs formatados e 0 e-mails detectados. Os grupos se sobrepõem; não somar as categorias para obter total de registros.
- 88 registros não têm o identificador curto `identifica`; 21 deles também têm sinalizador de privacidade, resultando em 1.406 registros retidos no total.

O sinalizador de contexto sensível pode produzir falsos positivos. Telefones e CPFs formatados são indícios que precisam ser conferidos; não se declarou que todos sejam dados pessoais válidos. A busca por regex também não detecta todos os nomes ou dados sensíveis.

**Permissão:** 0 registros aprovados. Todas as 20.124 linhas permanecem com `training_allowed=false` e `embedding_allowed=false`. A categoria `candidate_for_human_review` significa somente que não foram encontrados os bloqueios automáticos acima; ainda é necessário abrir a fonte oficial, confirmar que a matéria é o próprio ato oficial, verificar material de terceiros, privacidade, qualidade e fazer revisão humana.

O relatório sem o corpo das matérias foi guardado como artifact do Actions por 14 dias. O Parquet/JSONL bruto permaneceu em diretório temporário e não foi adicionado ao Git.


## 7. Auditoria automatizada ampliada — resultado consolidado (14/12/2026)

**Execução:** [GitHub Actions run 49192488248](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49192488248), conclusão success, commit do executor `c2d79920ac66eb3d0153b732096f163def3be3de`.

A segunda auditoria percorreu o mesmo Parquet fixado, com as verificações de privacidade, origem, integridade e qualidade textual ampliadas:

- Registros lidos: **20.124**; erros de JSON: **0**.
- Texto examinado em memória: **75.633.413 caracteres**.
- Comprimento real do texto: mínimo 500, mediana 1.570, máximo 120.797 caracteres.
- Contagem publicada de caracteres (`n_chars`) coincide exatamente com o texto em todos os registros: diferença mínima/mediana/máxima **0**.
- IDs `id_materia` duplicados: **0**.
- Textos idênticos após normalização de espaços, Unicode e caixa: **7**.
- Resultado automatizado: **18.193 candidate_for_human_review** e **1.931 hold_review_required**.
- Sinalizadores: 1.201 registros sinalizados por termos relacionados a contexto sensível; 554 registros com sequência de caractere repetido; 120 registros com telefone; 32 com CPF em formato reconhecível; 23 com caractere de controle inesperado; 7 textos duplicados normalizados. As categorias se sobrepõem e podem representar falsos positivos; não somar os valores para calcular total de registros.
- Domínio dos PDFs: os 20.124 links apontam para `pesquisa.in.gov.br`.

### Divergência no campo n_words

A contagem publicada de palavras apresenta diferença em relação à contagem simples por `str.split()`: mínimo -297, mediana +57, máximo +6.104. O cartão do dataset não documenta o algoritmo de tokenização usado em `n_words`. Por isso, essa diferença permanece como **diagnóstico**, não como bloqueio nem como prova de texto corrompido. A contagem de caracteres, que coincide exatamente, é uma métrica independente. Não filtrar documentos apenas pelo delta de `n_words` até entender o método do publicador.

### O que os estados significam

`candidate_for_human_review` significa apenas que o auditor não encontrou os bloqueios heurísticos configurados. Não confirma que a matéria inteira seja um ato oficial, que não tenha conteúdo de terceiros ou que esteja sem dados pessoais não detectáveis. Os 1.931 itens retidos precisam ser triados por motivo; os candidatos também precisam de revisão documental e editorial.

**Permissão de uso continua: zero documentos aprovados.** Em todas as linhas, `training_allowed=false` e `embedding_allowed=false`. Nenhum texto foi adicionado ao corpus de treinamento.

Foi preparada uma planilha CSV com amostra estratificada de 100 registros (40 candidatos sem sinalizador, 25 retidos por sinalizadores de privacidade, 20 retidos por qualidade e 15 retidos por outros motivos), com IDs, títulos, links e campos vazios de revisão humana. A amostra não contém o corpo das matérias. Ela serve para revisar fonte PDF, natureza do ato, conteúdo de terceiros, privacidade e integridade textual antes de tomar qualquer decisão.

O relatório completo sem texto, entregue pelo Actions como artifact temporário, contém métricas e indicadores por registro. O Parquet e JSONL bruto permaneceram em diretório temporário e não foram adicionados ao Git.

## 6. Ferramentas de auditoria preparadas

- `scripts/audit_dou_records.py`: varre um JSONL exportado, detecta sinalizadores de privacidade/origem e mede qualidade textual (duplicatas normalizadas, contagem de palavras/caracteres, mojibake, caracteres de controle e textos muito curtos) sem gravar o corpo das matérias no relatório.
- `scripts/fetch_and_audit_dou.py`: baixa somente o Parquet fixado, valida tamanho, SHA-256 e total de linhas, cria JSONL temporário dentro de diretório temporário e gera o relatório sem texto.
- `notebooks/harunexa_dou_source_audit.ipynb`: execução pelo Google Colab.
- `.github/workflows/dou-source-audit.yml`: execução manual pelo GitHub Actions, com relatório como artefato temporário de 14 dias.

Essas ferramentas não preenchem o registro de direitos e não marcam documentos como aprovados. O primeiro relatório precisa ser analisado por humano antes de qualquer importação.

## 5. Condições antes de aprovar

- Fixar o snapshot e verificar hash do Parquet antes de ler os dados.
- Confirmar que cada registro é uma matéria oficial do DOU, seção DO1/DO1E, com PDF em domínio oficial INLABS/Imprensa Nacional.
- Identificar e remover/segregar conteúdo que não seja o texto do ato oficial ou que incorpore terceiros.
- Executar o auditor de metadados/privacidade e revisão humana de uma amostra estratificada por tipo e categoria.
- Revisar integralmente os grupos sinalizados por e-mail, telefone, identificadores pessoais e conteúdo sensível; não assumir que nomes próprios são inofensivos nem removê-los cegamente quando fazem parte do ato.
- Preservar `id_materia`, `article_id`, data, título, categoria e PDF de origem em manifesto de proveniência não distribuído com texto sensível.
- Separar treino/validação/teste por matéria/origem; nunca por parágrafos aleatórios da mesma matéria.
- Registrar a revisão humana no fluxo de direitos antes de copiar qualquer texto para o conjunto de treino.

**Estado atual: 0 documentos aprovados pela HARUNEXA.** A declaração CC0 e a base legal tornam a fonte promissora, mas cada registro ainda precisa de revisão jurídica/editorial humana. Nenhum texto desta fonte foi ingerido ou treinado nesta etapa.
