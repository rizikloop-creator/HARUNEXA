# HARUNEXA — catálogo inicial de fontes de dados

Este arquivo é uma triagem técnica, não uma autorização jurídica. Nenhuma fonte abaixo foi baixada ou incorporada ao corpus da HARUNEXA. Antes de ingestão, registrar versão, URL, licença exata, termos, data de acesso e proveniência por documento/registro.

## Candidatos e decisão inicial

| Fonte | Uso potencial | Licença / condição encontrada | Decisão |
|---|---|---|---|
| Mozilla Common Voice, português | Transcrições para desenvolver e avaliar ASR; não é a primeira escolha para pré-treino geral de texto | A documentação informa que os datasets de idioma são CC0, salvo datasets de domínio específico com outra licença. Desde a versão 23, download pelo Mozilla Data Collective. Não tentar identificar falantes. | **Candidato para módulo de áudio**, após conferir a licença da versão exata e remover metadados demográficos desnecessários. |
| Corpus Carolina (USP) | Português brasileiro contemporâneo, com procedência e metadados | Licenças variadas por documento. Os metadados indicam a licença de cada item; o cabeçalho do corpus está sob CC BY-NC-SA 4.0. | **Candidato condicionado**: só importar documentos cuja licença individual tenha sido validada e cujo uso pretendido seja permitido. Nunca marcar o corpus inteiro com uma licença única. |
| Wikipédia em português | Conhecimento enciclopédico e avaliação/RAG | Texto de contribuições sob CC BY-SA 4.0 e GFDL conforme os termos da Wikimedia; atribuição e compartilhamento pela mesma licença precisam ser respeitados. | **Não ingerir ainda**: revisar obrigações e implicações para o uso pretendido, mantendo histórico e atribuição por artigo. |
| ClassiCC-PT | Grande corpus web português para pesquisa de pré-treino | A página pública descreve um corpus enorme de Common Crawl, mas a página consultada não apresenta uma licença clara para o conteúdo subjacente. | **Bloqueado até confirmação documental dos direitos**. O tamanho também é inadequado para o primeiro baseline. |
| GigaVerbo-v2 | Grande corpus português com anotações de qualidade/toxicidade | O cartão consultado mostra licença “other”, sem termos claros suficientes para aprovar o uso. | **Bloqueado até localizar e revisar a licença completa**. Não baixar nem treinar por enquanto. |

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
