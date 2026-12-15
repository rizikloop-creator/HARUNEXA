# HARUNEXA — catálogo inicial de fontes de dados

Este arquivo é uma triagem técnica, não uma autorização jurídica. Nenhuma fonte abaixo foi baixada ou incorporada ao corpus da HARUNEXA. Antes de ingestão, registrar versão, URL, licença exata, termos, data de acesso e proveniência por documento/registro.

## Candidatos e decisão inicial

| Fonte | Uso potencial | Licença / condição encontrada | Decisão |
|---|---|---|---|
| Mozilla Common Voice, português | Áudio e transcrições para desenvolver/avaliar ASR; não usar como substituto de corpus de texto geral | O catálogo do Mozilla Data Collective lista Common Voice Scripted Speech 27.0 - Portuguese (locale pt) como CC0-1.0 e 4,85 GB. A documentação diz que, desde 23.0, os datasets são distribuídos exclusivamente pelo Data Collective. Não tentar identificar falantes. | **Candidato para módulo de áudio**, após confirmar a versão/arquivo obtido, os termos aplicáveis e minimizar metadados. Locale pt não equivale automaticamente a pt-BR. |
| Corpus Carolina (USP) | Português brasileiro contemporâneo, com procedência e metadados | Licenças variadas por documento. Os metadados indicam a licença de cada item; o cabeçalho do corpus está sob CC BY-NC-SA 4.0. | **Candidato condicionado**: só importar documentos cuja licença individual tenha sido validada e cujo uso pretendido seja permitido. Nunca marcar o corpus inteiro com uma licença única. |
| Wikipédia em português | Conhecimento enciclopédico e avaliação/RAG | Texto de contribuições sob CC BY-SA 4.0 e GFDL conforme os termos da Wikimedia; atribuição e compartilhamento pela mesma licença precisam ser respeitados. | **Não ingerir ainda**: revisar obrigações e implicações para o uso pretendido, mantendo histórico e atribuição por artigo. |
| ClassiCC-PT | Grande corpus web português para pesquisa de pré-treino | A página pública descreve um corpus enorme de Common Crawl, mas a página consultada não apresenta uma licença clara para o conteúdo subjacente. | **Bloqueado até confirmação documental dos direitos**. O tamanho também é inadequado para o primeiro baseline. |
| GigaVerbo-v2 | Grande corpus português com anotações de qualidade/toxicidade | O cartão consultado mostra licença “other”, sem termos claros suficientes para aprovar o uso. | **Bloqueado até localizar e revisar a licença completa**. Não baixar nem treinar por enquanto. |


## Fonte pt-BR selecionada para ingestão controlada — Common Voice 26.0

**Common Voice Scripted Speech 26.0 - Brazilian Portuguese**, Mozilla Data Collective, dataset ID `cmruxo9ew00d3md07veethj6k`, locale `pt-BR`, licença declarada `CC0-1.0`, release de 21/07/2026, arquivo de 122,18 MB. A ficha do conjunto informa 3.762 clips de treino, 862 de desenvolvimento e 427 de teste (aprox. 5h57). É um subconjunto de fala lida validada, com pelo menos uma aprovação e zero reprovações, filtrado por sotaques autodeclarados do Brasil.

- Ficha oficial MDC: https://mozilladatacollective.com/datasets/cmruxo9ew00d3md07veethj6k
- Direitos Common Voice: https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/
- Termos Mozilla: https://commonvoice.mozilla.org/en/terms

**Decisão técnica:** selecionar este recorte, e não o conjunto geral `pt` do Common Voice 27, porque o recorte v26 está explicitamente identificado como `pt-BR`. Sua finalidade primária é ASR e linguística; os textos são fala lida, não diálogos espontâneos nem respostas a instruções. Pode ser um complemento de variedade lexical/ortográfica brasileira, mas não é um corpus geral nem suficiente para ensinar conversação.

**Restrições:** não tentar identificar falantes; não copiar `client_id`, idade, gênero, sotaque, caminho de áudio ou outros metadados pessoais para o corpus HARUNEXA; não re-hospedar, publicar, espelhar ou redistribuir o arquivo, TSVs, áudio ou textos extraídos. Acesso deve ocorrer pelo Mozilla Data Collective nos termos Mozilla. A revisão heurística de e-mail/URL/CPF/telefone no preparador não garante ausência de dados pessoais.

**Estado HARUNEXA:** fonte selecionada, não baixada nesta execução. O preparador `scripts/stage_common_voice_ptbr.py` aceita o arquivo obtido diretamente pelo MDC, exige SHA-256, mantém as divisões oficiais, deduplica entre divisões e gera apenas arquivos locais de candidatos e uma planilha de revisão. Todos os registros saem com `PENDING_DOCUMENT_REVIEW`; o script não cria manifesto de autorização e o gate de treino deve continuar recusando-os até a revisão humana por documento.

## Regras obrigatórias de ingestão

1. A existência de um dataset público ou baixável não significa que seu conteúdo esteja liberado para qualquer uso.
2. A licença deve ser verificada na página oficial e na versão exata do arquivo baixado.
3. Para corpora com licenças por documento, cada registro deve carregar sua própria licença e URL de origem.
4. Excluir dados pessoais sensíveis, credenciais, dados privados e metadados pessoais que não sejam necessários.
5. Não tentar reidentificar participantes de datasets de voz.
6. Manter uma trilha de auditoria: versão, data de download, hash do arquivo original, fonte, licença, filtros aplicados e quantidade de registros aceitos/rejeitados.
7. Separar treino, validação e teste por documento/origem antes de qualquer treinamento.
8. Se os direitos forem ambíguos, não ingerir. Procurar fonte alternativa ou obter autorização.

## Referências oficiais e cartões consultados

- Mozilla Common Voice — documentação de datasets: https://common-voice.github.io/common-voice-docs/en/datasets/
- Mozilla Data Collective — catálogo de datasets: https://datacollective.mozillafoundation.org/
- Corpus Carolina (USP) — termos e procedência: https://corpuscarolina.ime.usp.br/pt-br/docs
- Corpus Carolina (USP) — download e termos: https://sites.usp.br/corpuscarolina/corpus/
- Creative Commons — resumo CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br
- ClassiCC-PT — cartão do dataset: https://huggingface.co/datasets/ClassiCC-Corpus/ClassiCC-PT
- GigaVerbo-v2 — cartão do dataset: https://huggingface.co/datasets/Polygl0t/gigaverbo-v2

**Estado:** pesquisa preliminar. Nenhum desses datasets está aprovado automaticamente para treino. O próximo passo é escolher um conjunto pequeno com licença clara e testar a ingestão mantendo a proveniência de cada registro.


## Nova candidata avaliada: PT-BR Public-Domain Books

- Cartão: https://huggingface.co/datasets/dataseek/ptbr-books-publicos
- Licença declarada pelo publicador: CC0 1.0 / domínio público.
- Tamanho declarado: 28.245 segmentos, cerca de 356 milhões de caracteres.
- Origem declarada: livros de arquivos públicos brasileiros, incluindo o portal Domínio Público.
- **Ressalvas relevantes:** o cartão informa que o texto não passou por remoção abrangente de dados pessoais; a amostra contém referências e nomes próprios; o esquema publicado contém filename, book_type e texto, mas não expõe uma licença e URL de origem individual em cada linha. A declaração CC0 do dataset não substitui a verificação dos direitos de cada obra e tradução.
- Decisão: **candidata condicionada, não liberada automaticamente para treino**. A ingestão agora exige uma allowlist manual por filename, licença CC0/domínio público validada e nota de revisão. O script também rejeita padrões simples de e-mail, URL e telefone, mas isso não é detecção completa de dados pessoais.

O importador está em `scripts/import_hf_books.py`. Ele mantém todos os segmentos do mesmo arquivo na mesma divisão para evitar vazamento entre treino e validação. Não criar allowlist até verificar a obra e sua tradução na fonte oficial. Não usar a licença do conjunto como prova isolada.




### Conector de metadados legislativos

Foi adicionado um piloto metadata-only para páginas oficiais com JSON-LD Schema.org/Legislation. Ele coleta metadados de uma única página por URL explicitamente allowlisted, sem texto integral, e mantém todas as permissões de RAG/embeddings/treino desativadas. Consulte [LEGISLATION_METADATA_CONNECTOR.md](LEGISLATION_METADATA_CONNECTOR.md) e [LEGISLACAO_FEDERAL_SOURCE_REVIEW.md](LEGISLACAO_FEDERAL_SOURCE_REVIEW.md). A execução real do workflow ainda precisa ser confirmada; não considerar a fonte aprovada.

## Verificação atualizada das fontes (13/12/2026)

- **Common Voice:** a documentação oficial informa que, a partir da versão 23.0, os datasets são obtidos pelo Mozilla Data Collective. O catálogo atualmente apresenta *Common Voice Scripted Speech 27.0 - Portuguese* (locale `pt`, tarefa ASR) sob CC0-1.0. O idioma `pt` não deve ser rotulado automaticamente como português brasileiro; mantenha o locale e a versão originais nos metadados. A licença CC0 do conjunto não elimina a obrigação de respeitar os termos do serviço e a regra de não tentar identificar participantes.
- **Corpus Carolina:** a USP confirma que as licenças variam por documento e devem ser lidas nos metadados. A licença CC BY-NC-SA 4.0 do cabeçalho do corpus não substitui a licença de cada texto. Não assumir que todo o corpus é reutilizável para qualquer treinamento.
- **Biblioteca Comum / BC-TEXTO:** a página institucional da UEL descreve 9.191 livros clássicos e científicos em licenças abertas. Isso é uma indicação institucional positiva sobre o acervo, mas não substitui a identificação da licença, da edição, da tradução e dos direitos do documento específico que será ingerido. A auditoria técnica do projeto permanece amostral e não autoriza lote algum.
- **Wikipédia:** os termos da Wikimedia descrevem CC BY-SA 4.0 e GFDL para contribuições textuais, com atribuição e requisitos de compartilhamento aplicáveis. A compatibilidade dessas obrigações com o modelo, os artefatos e a distribuição pretendidos precisa ser analisada antes de ingestão; por ora permanece fora da allowlist.

Fontes primárias atualizadas:
- Common Voice — versões e acesso: https://common-voice.github.io/common-voice-docs/en/datasets/
- Mozilla Data Collective — catálogo (Portuguese 27.0): https://commonvoice.mozilla.org/en/datasets
- Common Voice — direitos e CC0: https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/
- Common Voice — termos legais: https://commonvoice.mozilla.org/en/terms
- Corpus Carolina — termos de uso: https://sites.usp.br/corpuscarolina/creditos/
- Biblioteca Comum — descrição institucional do BC-TEXTO: https://projetos.uel.br/bibliotecacomum/
- Wikimedia — termos de uso/licenciamento: https://foundation.wikimedia.org/wiki/Terms_of_Use

**Limite desta atualização:** foi atualizada a triagem documental, não foram baixados novos corpora nem autorizados dados. Common Voice é candidato separado para ASR; as demais fontes permanecem condicionadas às suas licenças e verificações específicas.


### Revisão do cartão oficial do dataset PT-BR Public-Domain Books (13/12/2026)

A página oficial do Hugging Face apresenta 28.245 linhas, cerca de 355,9 milhões de caracteres e licença declarada CC0-1.0. O cartão descreve o conjunto como livros brasileiros de domínio público para pré-treinamento, mas informa explicitamente que o texto **não passou por higienização de PII** (pode conter URLs, e-mails, telefones e nomes) e que não há filtragem de segurança além de filtros básicos. Portanto, o conjunto não está pronto para treino sem inspeção adicional.

Há uma divergência de proveniência a resolver: o texto do cartão afirma que cada linha tem um campo `url`, `source` ou `doc_id`, mas o esquema exibido pelo visualizador oficial mostra apenas `id`, `filename`, `book_type`, `text`, `n_chars` e `timestamp`. A ingestão atual usa `filename` como chave de ligação e exige revisão documental separada; não presumir que a origem individual está disponível em cada linha.

A versão do dataset é resolvida para um SHA imutável antes de carregar os dados. O manifesto registra o SHA efetivamente usado, pois a documentação do Hugging Face permite fixar `revision` em um commit ou tag para reproduzir a carga, em vez de depender do estado futuro de `main`.

- Cartão oficial e visualizador: https://huggingface.co/datasets/dataseek/ptbr-books-publicos
- Documentação Hugging Face sobre `revision`: https://huggingface.co/docs/datasets/main/loading

A licença CC0 declarada pelo publicador é relevante, mas não elimina o dever de revisar a proveniência e os direitos dos documentos upstream. Nenhuma obra foi aprovada automaticamente por esta atualização.


### BC-TEXTO sample audit

The UEL catalogue is a candidate source, not an approved corpus. See [the dedicated review](BC_TEXTO_SOURCE_REVIEW.md) for the institutional claims, the catalogue snapshot discrepancy, and the 50-record audit. All 50 sampled entries still require manual review; none were cleared for training or embeddings. Keep per-document approval mandatory.


### Corpus Carolina (USP/C4AI) — revisão documental em 13/12/2026

O Corpus Carolina é a candidata prioritária para triagem por documento por ser PT-BR contemporâneo e expor metadados TEI com procedência e licença de origem. O cartão atual identifica a versão v2.0.1 e as taxonomias dat, jud, leg, pub, soc, uni e wik. A licença CC BY 4.0 identificada na página do dataset cobre os cabeçalhos do Corpus Carolina; os textos subjacentes mantêm licenças múltiplas e precisam ser revisados individualmente. O campo TEI de licença tem URL de origem, e o campo availability registra a condição de acesso.

A categoria pub no quadro do cartão tem 26 instâncias (~4,5 MB), mas o nome da categoria não é autorização jurídica. A coleção v1.2 contém exemplos dentro dessa taxonomia com CC BY-NC e CC BY-SA, além de CC0 e declarações de domínio público. Portanto, o filtro HARUNEXA continua limitado a CC0-1.0 e Public-Domain, com revisão humana para cada item; nenhuma obra foi aprovada nesta pesquisa.

- Cartão oficial: https://huggingface.co/datasets/carolina-c4ai/corpus-carolina
- Termos e versões: https://sites.usp.br/corpuscarolina/corpus/
- Coleção v1.2 com licenças por registro: https://corpuscarolina.ime.usp.br/pt-br/corpus/1_2_Ada/collection
- Auditoria e plano: [CAROLINA_SOURCE_REVIEW.md](CAROLINA_SOURCE_REVIEW.md)

O script scripts/audit_carolina_metadata.py analisa somente o campo meta de JSONL local, ignora o texto, não baixa a coleção e nunca autoriza treino ou embeddings. A página oficial recomenda observar as licenças específicas de cada documento. O contato lavihd@usp.br foi identificado como ponto de contato no cartão; nenhum pedido de esclarecimento é considerado enviado.


### Recorte do Diário Oficial da União — candidata formal/jurídico-administrativa (13/12/2026)

O cartão `dataseek/ptbr-dou` declara CC0-1.0 e descreve 20.124 matérias DO1/DO1E do DOU (2025–2026), com texto, ementa, metadados e PDF oficial por registro. A base legal citada pelo publicador deve ser corrigida para **Lei 9.610/1998, art. 8º, IV** (textos de atos oficiais). A Imprensa Nacional mantém página oficial de dados abertos e o INLABS como origem dos PDFs/XML.

O publicador informa que o texto não passou por limpeza de PII e pode conter URLs, e-mails, telefones e nomes; também não há filtragem completa de conteúdo. Por isso o conjunto é somente candidato para um complemento de português formal/jurídico, não corpus geral e não aprovado para treino. Fixar o commit e o hash da versão antes de qualquer leitura. A revisão detalhada está em [DOU_SOURCE_REVIEW.md](DOU_SOURCE_REVIEW.md); a ferramenta `scripts/audit_dou_records.py` não copia texto para o relatório e mantém todas as permissões de treino/embeddings como falsas.

- Dataset: https://huggingface.co/datasets/dataseek/ptbr-dou
- Snapshot auditado: `23d9aef6ab7744ae76ef3af222ec82ec5cc66772`
- Imprensa Nacional — dados abertos: https://www.gov.br/imprensanacional/pt-br/acesso-a-informacao/dados-abertos
- INLABS: https://inlabs.in.gov.br/

**Estado:** 0 registros aprovados pela HARUNEXA. Revisão de conteúdo oficial por registro, privacidade, qualidade e conferência humana ainda obrigatórias.


Auditoria completa do snapshot fixado do DOU executada em GitHub Actions em 14/12/2026: 20.124 registros examinados; 18.718 passaram apenas nos filtros automáticos básicos para revisão humana; 1.406 ficaram retidos por sinalizadores/metadados; 0 aprovados para treino. Não houve IDs de matéria duplicados. Sinalizadores por registro: termos de contexto sensível 1.201; telefone 120; CPF formatado 32; e-mail 0. As categorias se sobrepõem e exigem revisão contextual. Todos os registros permanecem sem permissão de treino/embeddings. Detalhes, snapshot e limites em [DOU_SOURCE_REVIEW.md](DOU_SOURCE_REVIEW.md).


### MEC Livros — Biblioteca Digital do Brasil (13–14/12/2026)

Nova candidata prioritária para literatura brasileira. A página de categorias lista uma seção explícita `Acesso livre → Domínio público` com 1.938 livros; a página institucional "Sobre" informa 1.700, portanto há divergência de contagem entre páginas e o total deve ser conferido na data de extração. A política oficial exige verificação jurídica de domínio público/licença, direitos próprios de traduções, integridade textual, edição identificada, OCR revisado e metadados bibliográficos (autor, datas, idioma, tradutor e fonte).

Exemplo de registro individual consultado: `O caminho da porta`, Machado de Assis, UFSC, 1863, português, campo "Domínio Público: Sim". É apenas candidato; falta confirmar o arquivo, edição e origem antes da extração. A licença CC BY-ND 3.0 exibida no rodapé refere-se ao conteúdo do site institucional e **não** deve ser aplicada aos textos dos livros.

- Sobre: https://meclivros.mec.gov.br/institucional/sobre
- Categorias: https://meclivros.mec.gov.br/categorias
- Política do acervo: https://meclivros.mec.gov.br/institucional/politica-do-acervo
- Exemplo individual: https://meclivros.mec.gov.br/search/view-work?id=300000136
- Revisão HARUNEXA: [MEC_LIVROS_SOURCE_REVIEW.md](MEC_LIVROS_SOURCE_REVIEW.md)

**Estado:** candidato prioritário; 0 livros aprovados pela HARUNEXA; nenhum texto extraído ou usado em treino.


### Project Gutenberg — textos literários em português (13–14/12/2026)

Candidata complementar para obras literárias originais. O catálogo fornece texto simples/UTF-8 e fichas bibliográficas, mas o rótulo de domínio público consultado refere-se aos EUA. A licença manda usuários fora dos EUA verificar a lei local e informa que a transcrição pode incluir modernização ortográfica/edição. Pela regra geral do art. 41 da Lei 9.610/1998 (70 anos a partir de 1º de janeiro seguinte à morte), os textos originais de Machado de Assis (1908), Aluísio Azevedo (1913), Lima Barreto (1922) e José de Alencar (1877) ultrapassaram o prazo no Brasil. Isso não libera automaticamente biografias, prefácios, notas, imagens, traduções, edições recentes ou texto editorial embutido.

Foram localizados para inspeção individual: Memórias póstumas de Brás Cubas (#54829), Quincas Borba (#55682), Dom Casmurro (#55752), O Cortiço (#69187), Triste Fim de Policarpo Quaresma (#67535) e Iracema (#67740). O Cortiço tem divergência entre a data no resumo e a ficha da edição-base; Iracema inclui notícia biográfica e requer separar esse material. Nada foi extraído ou aprovado.

- Licença: https://www.gutenberg.org/policy/license
- Termos: https://www.gutenberg.org/policy/terms_of_use.html
- Revisão HARUNEXA: [PROJECT_GUTENBERG_SOURCE_REVIEW.md](PROJECT_GUTENBERG_SOURCE_REVIEW.md)

**Estado:** 0 eBooks aprovados; qualquer uso depende de confirmar a lei brasileira, a obra/edição exata, os termos da transcrição e a separação de elementos editoriais.

### Atualização de gates de uso comercial e pesos (14/12/2026)

A revisão das condições oficiais da BBM/USP identificou aviso de uso não comercial e restrição à republicação sem autorização expressa nos arquivos da Brasiliana Digital; as normas institucionais também exigem autorização formal para uso comercial de reproduções. A shortlist BBM está, portanto, em HOLD para o uso pretendido pela HARUNEXA até resposta escrita. O campo “Domínio Público” da obra original não resolve as condições aplicáveis ao objeto digital.

O Project Gutenberg também não é uma licença global simples: seus termos distinguem texto subjacente, licença/marca e redistribuição, e exigem que usuários fora dos EUA verifiquem a legislação local. Continua sem nenhum eBook aprovado.

A prioridade operacional passa a ser o recorte DOU/INLABS, porque os textos que forem efetivamente atos oficiais podem enquadrar-se no art. 8º, IV, da Lei 9.610/1998. Isso não libera automaticamente matérias com conteúdo de terceiros nem resolve privacidade, qualidade ou a situação do conjunto de dados. O snapshot auditado continua com 0 registros aprovados; os candidatos automáticos precisam de revisão por registro e amostras humanas. Nenhum dado deve ser importado para treino até a conclusão dessas etapas.


Resultado da auditoria ampliada do DOU (run 49192488248, 14/12/2026): 20.124 registros; 75.633.413 caracteres; zero JSON inválido; zero IDs de matéria duplicados; 7 textos duplicados após normalização. Comprimento do texto mediano 1.570 caracteres. `n_chars` coincide exatamente com o texto. `n_words` difere da contagem por espaços (mediana +57), mas o publicador não documenta o método; essa diferença foi mantida apenas como diagnóstico e não bloqueia registros. Estado do auditor: 18.193 candidatos à revisão humana e 1.931 retidos. Sinalizadores sobrepostos: 1.201 registros com termos de contexto sensível, 554 registros com sequências longas repetidas, 120 com telefone, 32 com CPF formatado e 23 com caracteres de controle. **Aprovação humana: 0 registros**; todas as permissões de treino/embeddings permanecem false. Consulte `data/DOU_SOURCE_REVIEW.md`.


## Nova rota investigada: legislação federal oficial (13–14/12/2026)

O Portal da Legislação/REFLEGIS da Presidência da República, os serviços web do Senado/SIGEN e o LexML oferecem rotas institucionais para localizar atos normativos e metadados. O art. 8º, IV, da Lei 9.610/1998 exclui os próprios atos oficiais da proteção autoral; a Lei 14.129/2021, art. 29, trata da livre utilização de dados públicos disponibilizados, observada a LGPD. Isso não libera automaticamente comentários, compilações, anexos de terceiros, dados pessoais ou qualquer conteúdo presente nos portais.

**Decisão:** candidata prioritária para auditoria controlada de um subcorpus formal/jurídico, mas **não aprovada para treino**. A próxima etapa é amostrar atos identificáveis, comparar a versão com a publicação oficial, verificar privacidade, integridade e termos aplicáveis e documentar cada registro. Não baixar em massa nem criar allowlist nesta fase.

- REFLEGIS: https://www4.planalto.gov.br/legislacao/portal-legis/busca-avancada
- Senado/SIGEN: https://www12.senado.leg.br/dados-abertos/legislativo/legislacao
- LexML: https://projeto.lexml.gov.br/transparencia/dados-abertos
- Revisão completa: [LEGISLACAO_FEDERAL_SOURCE_REVIEW.md](LEGISLACAO_FEDERAL_SOURCE_REVIEW.md)

**Outra constatação de triagem:** o item MEC Livros “O caminho da porta” (registro 300000136) exibe “Domínio Público: Sim”, mas a ficha do antigo portal Domínio Público indica como edição de referência *Teatro de Machado de Assis*, Martins Fontes, 2003. Essa edição moderna precisa de análise própria e não será usada como atalho para aprovar o texto. O registro permanece em HOLD até a identificação da edição digital e a comprovação de direitos de todos os elementos incluídos.

Fontes: https://meclivros.mec.gov.br/search/view-work?id=300000136 e https://dominiopublico.mec.gov.br/pesquisa/DetalheObraDownload.do?co_midia=2&co_obra=17459


A primeira amostra documental selecionada é a [Lei nº 11.340/2006 — revisão de versões e fontes](LEGISLATION_SAMPLE_REVIEW_LEI_11340.md). O registro permanece pendente; nenhuma permissão foi concedida.

- [Auditoria preliminar das alterações da Lei 11.340/2006](LEGISLATION_11340_CHANGELOG_PRELIMINARY.md) — mapa de eventos legislativos/judiciais e dispositivos segundo a ficha oficial do Senado; não é parecer jurídico nem autorização de uso.

- [Manifesto SHA-256 da Lei 11.340/2006](LEGISLATION_11340_HASH_MANIFEST.tsv) — hashes de origem e extrações de conferência, com permissões de uso mantidas desativadas.


## Registro jurídico por dispositivo — Lei nº 11.340/2006

Foi criada uma estrutura de eventos jurídicos por dispositivo, ainda em revisão humana:
- `data/LEGAL_DEVICE_REGISTRY.md` — documentação e política de hashes.
- `data/LEGAL_DEVICE_REGISTRY.schema.json` — esquema do registro.
- `data/lei_11340_device_events.jsonl` — primeira carga estruturada de eventos (19 registros).

Todos os registros permanecem pendentes; treinamento, embeddings e RAG seguem desativados. Os hashes por dispositivo só serão preenchidos após arquivamento dos documentos oficiais integrais e extração reproduzível dos trechos.


## Corpus MachadoGPT — piloto literário (14/12/2026)

- Dataset: https://huggingface.co/datasets/ronenfilho/machado-de-assis-corpus
- Cartão do dataset declara **CC0-1.0** e identifica o conteúdo como obras de Machado de Assis em domínio público, agregadas de 12 e-books do Project Gutenberg e páginas do Wikisource em português.
- O arquivo principal publicado tem cerca de 14,6 MB; o cartão informa 13.886.249 caracteres, 2.392.278 palavras e 1.793 textos.
- SHA-256 do arquivo machado_corpus.jsonl fixado na ingestão: `482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0`.
- O importador `training/import_machado_corpus.py` verifica o hash do dataset e baixa o catálogo Wikisource de um commit fixado do projeto MachadoGPT. Para as páginas diretas, mapeia o título para a página original; para transclusões, registra todas as páginas de scan usadas. Preserva título, URL(s), fonte e identificador de documento.
- Auditoria executada: **1.744 documentos aceitos** (12 Gutenberg e 1.732 Wikisource), **13.757.074 caracteres**, 2.374.758 palavras e 443 grupos de obra. Foram rejeitados 49 registros (47 textos curtos e 2 duplicados). Divisão sem vazamento por obra: 1.583 treino, 89 validação e 72 teste.
- Baseline real de 5.000 passos (2 camadas, largura 64, byte-level): perda de validação final 2,0897; teste com byte cross-entropy 2,0981 e byte perplexity 8,15. A geração qualitativa ainda não é texto conversacional coerente; esse checkpoint é experimental e não deve ser apresentado como assistente pronto.
- **Estado:** candidato de piloto experimental baseado na declaração CC0 do publicador e nas declarações de domínio público das fontes. A auditoria técnica não substitui revisão humana independente dos direitos subjacentes; o registro geral de direitos não foi aprovado nem alterado automaticamente. Não declarar autorização comercial definitiva com base apenas no cartão do dataset.

Referências:
- Cartão e licença declarada: https://huggingface.co/datasets/ronenfilho/machado-de-assis-corpus
- Arquivo e hash fixado: https://huggingface.co/datasets/ronenfilho/machado-de-assis-corpus/blob/main/machado_corpus.jsonl
- Termos/permits do Project Gutenberg: https://www.gutenberg.org/policy/permission.html
- Política de direitos do Wikisource: https://wikisource.org/wiki/Wikisource:Copyright_policy


## Candidata prioritária para expansão multilíngue com filtro pt — PleIAs Common Corpus (14/12/2026)

- Cartão: https://huggingface.co/datasets/PleIAs/common_corpus
- O publicador descreve 69.907 registros em cerca de 4,49 TB, com campos por documento como `identifier`, `collection`, `open type`, `license`, `date`, `title`, `creator`, `language`, `word_count`, `token_count` e `text`.
- O cartão afirma que os materiais são não protegidos por direitos autorais ou licenciados abertamente, com uso comercial e não comercial, e que a maioria dos documentos tem URL original disponível nos metadados. A licença é documentada em nível de documento; portanto, não se deve aplicar uma única licença ao corpus inteiro.
- **Potencial:** buscar apenas linhas de língua portuguesa e, dentro delas, filtrar por `open type=public_domain` ou licenças livres específicas compatíveis com a política HARUNEXA. Preservar licença, identificador, criador, título, coleção, data e URL de origem.
- **Limites conhecidos:** o cartão é multilíngue e não informa o volume exato de português nem confirma que o código de língua seja sempre `pt`/ `por`; o visor público não funciona por limite de 300 MB por consulta. O tamanho de 4,49 TB torna inadequado baixar o conjunto inteiro. O publicador declara ter feito mitigação de PII, mas reconhece que existe risco em parte dos dados administrativos e históricos.
- **Decisão HARUNEXA:** `priority_candidate_pending_audit`. Nenhum dado foi baixado, nenhum idioma/registro foi aprovado e não há allowlist. Antes de importar, fazer uma consulta remota pequena de metadados, confirmar o código de língua real e a proporção pt, enumerar licenças e coleções portuguesas, inspecionar amostras de cada fonte, verificar se há URL de origem por linha e fixar uma revisão imutável. Só então preparar uma allowlist por documento e obter revisão humana.

Referências consultadas:
- Cartão oficial, campos, provenance, licenças e PII: https://huggingface.co/datasets/PleIAs/common_corpus
- Relatório ICLR 2026 associado ao cartão: https://iclr.cc

### Candidata distinta: PleIAs Portuguese-PD

- Cartão: https://huggingface.co/datasets/PleIAs/Portuguese-PD
- O publicador descreve 7.840 títulos, cerca de 672,2 milhões de palavras, de várias bibliotecas digitais e instituições patrimoniais. A versão consultada contém somente publicações anteriores a 1884 como critério conservador de triagem; o conjunto usa texto OCR e é de aproximadamente 3,32 GB.
- **Decisão HARUNEXA:** candidato secundário, não aprovado. A língua portuguesa não garante que o conteúdo seja português brasileiro; o critério de data de publicação, isoladamente, não substitui a verificação da data de morte do autor, tradução, edição e direitos no Brasil. Exigir a proveniência e licença no nível de cada documento antes de qualquer ingestão.

Referências:
- Cartão e método de curadoria: https://huggingface.co/datasets/PleIAs/Portuguese-PD
- Arquivos publicados: https://huggingface.co/datasets/PleIAs/Portuguese-PD/tree/main


## Novas fontes — catálogo científico CC0 e grafo estruturado (15/12/2026)

### OpenAlex — índice metadata-only de pesquisa

A documentação oficial declara todos os metadados OpenAlex sob CC0 e permite reutilização comercial. O índice HARUNEXA guarda somente campos bibliográficos, autoria/afiliações públicas, tópicos, URLs e licenças por localização; não inclui abstract, PDF nem texto integral. PDFs e artigos mantêm os direitos originais, e a licença pode diferir entre cópias/localizações.

- Dados e reutilização CC0: https://help.openalex.org/access/pricing/
- Vocabulário de licenças por localização: https://help.openalex.org/data/licenses/
- Direitos de PDFs/texto integral: https://help.openalex.org/access/fulltext/
- API: https://help.openalex.org/api/

O script `scripts/download_openalex_metadata.py` baixa um recorte limitado de até 100 trabalhos em língua portuguesa com afiliação brasileira para descoberta. O workflow `.github/workflows/openalex-catalog.yml` gera um artefato com JSONL e manifesto/hash. **Estado: metadata-only; não autorizado para RAG do texto do artigo, embeddings, tokenizer fitting, pretraining ou SFT.** A licença dos metadados não substitui a licença da obra.

### Wikidata — conhecimento estruturado CC0

A política oficial informa que os dados estruturados do Wikidata são CC0. Isso permite criar um grafo de entidades/relações (pessoas, lugares, datas, instituições, conceitos) preservando referências, qualificadores e IDs. A licença não se estende automaticamente ao texto dos artigos da Wikipédia/Wikisource ou a outras páginas Wikimedia.

- Licenciamento: https://www.wikidata.org/wiki/Wikidata:Licensing
- Acesso e boas práticas: https://www.wikidata.org/wiki/Wikidata:Data_access/pt-br

**Estado: candidato prioritário para grafo estruturado e RAG factual**, após definir esquema, capturar referências e criar testes de desambiguação. Não fundir conteúdo textual CC BY-SA/GFDL com dados CC0.


### Wikidata — grafo estruturado CC0 (15/12/2026)

A política oficial do Wikidata distingue dados estruturados (CC0) de texto de outros namespaces Wikimedia (CC BY-SA 4.0). O script `scripts/download_wikidata_core_graph.py` procura uma lista curta de conceitos centrais em português e baixa rótulos, descrições, aliases e afirmações estruturadas com qualificadores/referências, guardando QIDs e hashes. Termos sem correspondência exata são enviados para uma fila de revisão, em vez de escolher automaticamente um resultado parecido.

- Licenciamento oficial: https://www.wikidata.org/wiki/Wikidata:Licensing
- Métodos de acesso: https://www.wikidata.org/wiki/Wikidata:Data_access/pt-br

Workflow: `.github/workflows/wikidata-catalog.yml`. O artefato é uma camada de conhecimento estruturado para descoberta e validação de relações; não substitui a revisão da fonte de cada afirmação e não autoriza texto de Wikipédia/Wikisource, PDFs, livros, RAG ou treinamento automaticamente.

## MEC Livros — triagem por obra (15/12/2026)

O MEC Livros informa manter cerca de 1.700 obras de domínio público e publica política de seleção que exige verificação jurídica, identificação de edição, integridade textual, qualidade OCR, autoria, datas de vida, idioma, tradutor e origem da digitalização. Três registros foram individualizados para triagem inicial, mas não estão aprovados para treinamento: `docs/MEC_LIVROS_RIGHTS_TRIAGE_2026-12-15.md`.

- O caminho da porta — Machado de Assis; ficha MEC ID 300000136; publicação original 1863; ficha declara domínio público.
- A Marcelina — Artur Azevedo; ficha MEC ID 300001163; ficha declara domínio público.
- A Nota de Cem Mil-Réis — Artur Azevedo; ficha MEC ID 300001383; ficha declara domínio público.

As biografias oficiais ABL informam que ambos autores faleceram em 1908; pelo prazo geral do art. 41 da Lei 9.610/1998, os direitos patrimoniais das obras originais expiraram em 1º de janeiro de 1979. **HOLD:** a ficha da obra não prova que o arquivo digital específico esteja livre de elementos editoriais protegidos, adaptações, prefácios, notas ou problemas de transcrição. Nenhum PDF foi baixado; nenhuma allowlist foi criada.

Referências oficiais:
- Política MEC Livros: https://meclivros.mec.gov.br/institucional/politica-do-acervo
- Catálogo MEC: https://meclivros.mec.gov.br/institucional/sobre
- Lei 9.610/1998: https://www.planalto.gov.br/ccivil_03/leis/l9610.htm
- ABL Machado: https://www.academia.org.br/academicos/machado-de-assis/biografia
- ABL Artur Azevedo: https://www.academia.org.br/academicos/artur-azevedo/biografia
