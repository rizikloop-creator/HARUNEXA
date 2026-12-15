# HARUNEXA — triagem de fontes para português brasileiro atual

**Data da triagem:** 14/12/2026  
**Finalidade:** selecionar dados de linguagem e instruções para o modelo próprio sem presumir que acesso público, download gratuito ou licença agregada liberem automaticamente cada documento, cada gravação ou a distribuição de pesos.

> Esta matriz é uma triagem técnica e documental, não um parecer jurídico. Nenhuma fonte externa abaixo foi promovida a `APPROVED` nesta alteração.

## Decisão por fonte

| Fonte | O que oferece | Licença/condições identificadas | Decisão HARUNEXA |
|---|---|---|---|
| Common Voice Scripted Speech 27.0 — Português | Áudio lido e transcrições; o catálogo indica 198.059 clipes, 230,38 h, 43.840 frases e variante pt-BR com 86.209 clipes/624 falantes | CC0-1.0; uso pretendido principalmente ASR; é proibido tentar identificar falantes e re-hospedar/redistribuir o dataset | **CANDIDATO para módulo de percepção/ASR**, não corpus-base geral. Usar só metadados/linhas pt-BR necessárias, excluir IDs de falantes e não publicar os arquivos. A adaptação para pretraining textual requer revisão de escopo e privacidade antes. |
| Corpus Carolina (USP) | Corpus contemporâneo de 1970–2021; edição Ada 1.2 anunciada com 823 milhões de tokens, mais de 2 milhões de textos e mais de 11 GB | Textos vêm de vários repositórios e têm licenças diferentes por documento. O cabeçalho do corpus declara CC BY-NC-SA 4.0; alguns documentos têm licenças mais amplas, outros limitam uso comercial | **HOLD no conjunto inteiro.** Não baixar/importar em bloco. Avaliar documento a documento, licença da fonte original, direitos de compilação/cabeçalho, atribuição, uso comercial e distribuição do checkpoint. Só eventual subconjunto individual pode seguir ao registro humano. |
| Tatoeba / OPUS Tatoeba v2 | Frases e traduções; release listado como 08/07/2026 | OPUS informa CC BY 2.0 FR; exige atribuição; mistura frases originais e traduções | **HOLD.** A licença não está na allowlist conservadora atual (CC0-1.0/Public-Domain). Precisa de política de atribuição, procedência por frase e decisão humana; qualidade de frases traduzidas não equivale a português brasileiro natural. |
| Corpus PT-BR v1 (Hugging Face, bratao) | Agregação grande de C4/FineWeb2 e subconjunto sintético | Card declara ODC-By 1.0 para o conjunto; subset sintético inclui saídas de vários modelos com termos próprios; subset real herda condições das fontes-base e Common Crawl | **HOLD.** Não aceitar a licença do card como liberação suficiente. Separar subset real/sintético e auditar cada fonte e termo upstream; excluir o sintético enquanto não houver prova de direitos compatíveis com treinamento e pesos. Não baixar o pacote completo de ~17,9 GB nesta fase. |
| Dados abertos governamentais | Estatísticas e documentos oficiais, variando por órgão/conjunto | A política federal define dados abertos com licença aberta e permite utilização, modificação e compartilhamento, mas cada conjunto ainda exige verificar sua licença publicada, proveniência, privacidade e restrições específicas | **CANDIDATO por dataset, não por domínio.** Priorizar RAG factual/versionado quando o dado muda. Só texto com licença e procedência explícitas pode ser avaliado para treino. Acesso público sozinho não aprova uso. |
| Conteúdo original escrito por pessoa integrante do projeto | Instruções, diálogos, explicações e respostas produzidos especificamente para HARUNEXA | Pode ser elegível como material próprio se autoria, cessão/permissão, ausência de cópia de terceiros e revisão estiverem documentadas | **CANDIDATO prioritário para SFT**, mas ainda não aprovado. Cada exemplo precisa de autoria/proveniência, licença/declaração aplicável, revisão humana de conteúdo e registro de direitos antes de receber status approved. |

## Fontes primárias consultadas

- Mozilla Data Collective, [Common Voice Scripted Speech 27.0 — Portuguese](https://mozilladatacollective.com/datasets/cmu5wui2w00e8nq07idithpm6): CC0-1.0, lançamento de 17/09/2026, formato MP3, intenção ASR, proibição de identificação de falantes e de re-hospedagem/redistribuição; variantes pt-BR/pt-PT e estatísticas do conjunto.
- USP, [documentação do Corpus Carolina](https://corpuscarolina.ime.usp.br/pt-br/docs): licenças múltiplas detalhadas nos metadados dos documentos e cabeçalho CC BY-NC-SA 4.0.
- USP/C4AI, [página do Carolina](https://sites.usp.br/corpuscarolina/): escopo contemporâneo e dimensão da edição Ada 1.2.
- OPUS, [Tatoeba v2](https://opus.nlpl.eu/datasets/Tatoeba/v2): release 2026-07-08 e CC BY 2.0 FR.
- Tatoeba, [Downloads e licenças](https://tatoeba.org/ca/downloads): arquivos sob CC BY 2.0 FR e parte das frases também sob CC0-1.0.
- Dataset card, [Corpus PT-BR v1](https://huggingface.co/datasets/bratao/corpus-ptbr-v1): ODC-By 1.0 declarado; composição por fontes e observações sobre subset sintético.
- Governo Federal, [O que são Dados Abertos](https://www.gov.br/acessoainformacao/pt-br/lai-para-sic/transparencia-ativa/copy_of_guia-de-transparencia-ativa/textos-complementares/formato-aberto): conceito e requisitos de dados abertos na política federal.
- Creative Commons, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/): o deed ressalta que a licença não resolve automaticamente direitos de privacidade, publicidade ou direitos de terceiros nem certifica a titularidade da obra.

## Regras operacionais para o próximo corpus

1. Não usar dados de Carolina em bloco nem importar conteúdo cuja licença seja NC, SA ou desconhecida sob a política atual.
2. Common Voice não vira corpus textual genérico por ser CC0: sua intenção documentada é ASR. Para percepção, filtrar pt-BR, usar apenas campos necessários, excluir identificadores pessoais e não redistribuir o dataset. Qualquer outro uso exige revisão específica.
3. Não misturar textos contemporâneos, transcrições de fala, literatura histórica, legislação e diálogos sintéticos em um único split. Manter domínio, proveniência e conjunto de avaliação separados.
4. Para material governamental, registrar a página de licença do dataset e também a fonte de cada documento. Não deduzir licença a partir do domínio `gov.br`.
5. Para SFT, começar com exemplos originais escritos e revisados por humanos do projeto. Não usar respostas geradas por outros modelos como se fossem material autoral humano.
6. O allowlist só deve sair de `scripts/validate_rights_registry.py` após revisão independente completa. Não editar os TSV para forçar uma aprovação.
7. Os checkpoints Machado já recuperados continuam bloqueados para novo SFT/distribuição enquanto `rights_review.status` não tiver aprovação humana válida. A integridade do arquivo não resolve os direitos do corpus.

## Critério para marcar uma fonte como liberada

Uma fonte só pode ser promovida quando houver: identificador por documento; hash; URL da fonte primária; titular/autor/tradutor; licença exata e evidência; permissão para treinamento; análise de uso comercial; análise de distribuição dos pesos; obrigações de atribuição; revisão humana identificada e datada; e validação automática do registro. Falta de qualquer campo mantém o item em HOLD.
