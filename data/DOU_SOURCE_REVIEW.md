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


## 6. Ferramentas de auditoria preparadas

- `scripts/audit_dou_records.py`: varre um JSONL exportado, detecta sinalizadores de privacidade/qualidade e problemas de origem sem gravar o corpo das matérias no relatório.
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

**Estado atual: 0 documentos aprovados pela HARUNEXA.** A declaração CC0 e a base legal tornam a fonte promissora, mas a auditoria de privacidade, conteúdo por registro e revisão humana ainda não foram executadas. Nenhum texto desta fonte foi ingerido ou treinado nesta etapa.
