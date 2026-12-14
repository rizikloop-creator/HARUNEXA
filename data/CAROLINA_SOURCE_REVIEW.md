# HARUNEXA — auditoria documental do Corpus Carolina (USP/C4AI)

**Data de pesquisa:** 2026-12-13  
**Versão de referência:** v2.0.1 (Bea), conforme o cartão atual do Hugging Face  
**Decisão:** **candidata prioritária para triagem por documento; nenhum texto autorizado para treinamento neste registro.**

#
## 0. Divergência de versão e licença do cabeçalho — bloqueio adicional

A página oficial de download da USP, consultada em 13/12/2026, ainda identifica a versão 1.3 Ada como a versão disponibilizada e informa última atualização em 26/11/2024. Já o cartão do Hugging Face identifica 2.0.1 Bea como versão atual. Não foi encontrada, nesta auditoria, uma confirmação institucional que explique essa diferença. **Não fixar uma versão de treinamento nem misturar metadados entre releases até a equipe Carolina confirmar qual artefato é canônico e como obter a versão indicada.**

Há também diferença explícita entre os termos publicados: a página de termos da USP diz que o cabeçalho do corpus está sob CC BY-NC-SA 4.0; o cartão HF atual identifica os cabeçalhos sob CC BY 4.0. Os textos continuam com múltiplas licenças por origem, em ambos os casos. Essa divergência deve ser resolvida por escrito antes de redistribuir, publicar ou incluir cabeçalhos/metadados em artefatos do treinamento. A allowlist HARUNEXA não é ampliada por esta leitura.

O cartão HF descreve o Corpus Carolina como compilado para fins acadêmicos, especificamente análise linguística e computacional. Isso não é interpretado aqui como proibição automática de treino de modelos nem como autorização automática: é outro ponto a esclarecer com a equipe, sobretudo para pré-treinamento de um modelo próprio e eventual distribuição de checkpoints.

Fontes primárias verificadas:
- USP — versão 1.3, termos e licença dos cabeçalhos: https://sites.usp.br/corpuscarolina/corpus/
- Hugging Face — versão 2.0.1, taxonomias, estrutura, licença declarada dos cabeçalhos e finalidade acadêmica: https://huggingface.co/datasets/carolina-c4ai/corpus-carolina

**Decisão operacional reforçada:** nenhum item Carolina passa do estado de candidato enquanto versão, termos do cabeçalho e uso pretendido não estiverem esclarecidos; e cada texto ainda exige revisão independente de sua própria licença e fonte.

# 1. Por que esta fonte foi priorizada

O Corpus Carolina é mantido por equipe da USP/C4AI e reúne português brasileiro contemporâneo, com textos de diferentes tipologias e metadados de procedência. O cartão do dataset identifica as taxonomias dat, jud, leg, pub, soc, uni e wik. Na versão indicada como atual pelo cartão, aparecem 2.108.999 instâncias; a categoria pub tem 26 instâncias e cerca de 4,5 MB. Os arquivos contêm duas informações distintas: text e meta, sendo esta última um cabeçalho XML TEI.

Fontes:
- Página institucional e download: https://sites.usp.br/corpuscarolina/corpus/
- Cartão/dataset: https://huggingface.co/datasets/carolina-c4ai/corpus-carolina
- Artigo de descrição: https://arxiv.org/abs/2303.16098

## 2. A licença geral não libera todos os textos

O cartão apresenta cc-by-4.0 na identificação do dataset, mas a seção de licenciamento esclarece que o corpus reúne documentos de vários repositórios com **licenças múltiplas**. A licença CC BY 4.0 aplica-se aos cabeçalhos do Corpus Carolina; para o texto de cada documento, devem ser observados os direitos e termos da fonte original.

A página oficial de termos confirma que as licenças específicas estão nos metadados de cada documento e que há tanto domínio público quanto licenças com restrições, inclusive comerciais. Portanto:
- não aplicar a licença do cartão indiscriminadamente aos textos;
- não assumir que a taxonomia pub garante domínio público em todos os registros;
- não treinar com o dataset completo;
- não tratar download gratuito ou disponibilidade como autorização para qualquer uso.

A documentação TEI 1.2 descreve um elemento license/licence no cabeçalho do documento, com atributo target obrigatório contendo a URL da licença de origem. O esquema também define availability como a condição de acesso ao documento (free ou restricted). A presença desses campos é útil para auditoria, mas a URL e o fundamento jurídico ainda precisam ser conferidos contra a fonte de origem.

## 3. Evidência concreta de mistura de licenças

A página de coleção v1.2 mostra exemplos dentro da própria seção chamada “Obras em domínio público” com termos diferentes:
- registros identificados como CC0: Public Domain ou “Autorizado para domínio público”;
- registros CC BY e CC BY 4.0;
- registros CC BY-SA;
- registros CC BY-NC e CC BY-NC-SA.

Isso demonstra por que o nome de uma categoria não pode funcionar como filtro jurídico. Os exemplos são da versão 1.2; não os tratar como inventário da v2.0.1. A triagem da versão atual deve ler o metadado de cada registro efetivamente baixado.

Fontes:
- Coleção e licenças por item v1.2: https://corpuscarolina.ime.usp.br/pt-br/corpus/1_2_Ada/collection
- Definição do campo de licença no esquema TEI: https://corpuscarolina.ime.usp.br/en/corpus/1_2_Ada/schema
- Termos de uso oficiais: https://sites.usp.br/corpuscarolina/corpus/

## 4. Política de seleção HARUNEXA

O validador de direitos existente mantém uma allowlist conservadora: CC0-1.0 e Public-Domain. Esta auditoria não amplia essa lista.

Um documento Carolina só pode avançar para revisão humana quando o arquivo exato tiver:
1. título, autoria e URL da fonte original;
2. um único registro de disponibilidade compreensível e declarado free;
3. uma licença de origem expressa no metadado do próprio documento;
4. evidência primária acessível que confirme a licença e cubra a obra/edição exata;
5. autoria, tradução, edição e eventuais materiais incorporados conferidos;
6. revisão de dados pessoais, segredos, conteúdo sensível e qualidade textual;
7. autorização explícita para o uso pretendido, registrada por pessoa responsável.

**CC BY, CC BY-SA, CC BY-NC, CC BY-ND, ODC-By, GFDL e termos especiais permanecem fora da allowlist atual.** Isso não declara que essas licenças sejam sempre incompatíveis com treinamento; significa que HARUNEXA ainda não possui uma decisão documentada de compatibilidade e tratamento das obrigações. Não as converter automaticamente em CC0 ou domínio público.

A ferramenta scripts/audit_carolina_metadata.py faz somente triagem dos metadados TEI. Ignora o campo text, não baixa documentos, não cria allowlist e mantém training_allowed=false e embedding_allowed=false em todas as linhas. Mesmo os itens classificados como candidatos dependem de revisão humana e do validador de direitos existente.

## 5. Tamanho e qualidade: escolha de piloto

A categoria pub da versão descrita no cartão é pequena (26 instâncias; aproximadamente 4,5 MB), adequada para uma primeira inspeção limitada e para testar a trilha de proveniência, mas **não é um corpus suficiente para alegar que a HARUNEXA se tornou um assistente geral competente**.

A categoria uni é maior (26.409 instâncias; aproximadamente 162 MB no quadro do cartão), mas não pode ser aprovada em bloco: cada item precisa passar pela mesma verificação de licença e fonte. leg e jud também são candidatos de domínio específico; só podem ser filtrados após confirmação do tipo de documento e da regra de direitos aplicável. Não misturar leis/decisões oficiais com notícias, comentários ou textos de terceiros apenas porque estão sob uma taxonomia jurídica.

O Corpus Carolina não fornece divisões train/validation/test prontas no cartão consultado. Quando um conjunto for aprovado, HARUNEXA deve separar por documento/origem, nunca por trechos aleatórios do mesmo documento, e manter o benchmark pt-BR fora do treino.

## 6. Fontes comparadas e decisão

| Fonte | Evidência encontrada | Decisão HARUNEXA |
|---|---|---|
| Corpus Carolina (USP/C4AI) | PT-BR contemporâneo, metadados por documento, licença e procedência no TEI; múltiplas licenças | **Prioridade para auditoria**, sem ingestão até revisão por documento |
| Biblioteca Comum / BC-TEXTO (UEL) | Instituição declara seleção de obras em domínio público/Creative Commons; catálogo lista título, autor e arquivo, mas não expõe licença individual na tabela consultada | Manter como candidata; não baixar pacote de 57 GB nem importar em lote |
| Corpus PT-BR v1 (bratao/Madras1) | Cartão declara ODC-By e mistura C4/FineWeb2 com 1,58M documentos sintéticos; o próprio cartão aponta dependência de termos dos modelos geradores no subset sintético | **HOLD** até auditoria de origem/licença de cada subset e resolução das condições dos dados sintéticos |

Referências:
- BC-TEXTO: https://projetos.uel.br/bibliotecacomum/bc-texto/
- Corpus PT-BR v1: https://huggingface.co/datasets/bratao/corpus-ptbr-v1
- Licença CC BY 4.0 (permissões e atribuição): https://creativecommons.org/licenses/by/4.0/deed.pt-br

## 7. Ponto de confirmação pendente com a equipe Carolina

Antes de importar qualquer registro, solicitar esclarecimento por escrito à equipe responsável (lavihd@usp.br) sobre:
- uso de documentos com licença CC0/domínio público para pré-treinamento de modelo de linguagem próprio;
- se existe condição institucional adicional além da licença indicada em cada documento;
- como citar a coleção e preservar atribuição/proveniência nos artefatos e nos pesos;
- se a distribuição pública de checkpoints treinados com subconjuntos selecionados tem alguma condição adicional;
- qual versão e método de carregamento recomendam para obter somente taxonomias/itens sem baixar a coleção completa.

Nenhum contato é considerado realizado por este documento.

## 8. Resultado e próximo passo

**Resultado atual: zero documentos Carolina aprovados para treino.** A fonte tem a melhor estrutura de proveniência encontrada até aqui, mas a licença por documento continua obrigatória.

Próxima sequência técnica:
1. baixar apenas metadados ou a pequena taxonomia necessária, fixando a revisão da versão;
2. executar scripts/audit_carolina_metadata.py;
3. inspecionar somente candidatos candidate_for_human_rights_review;
4. conferir a fonte original e completar o registro TSV humano;
5. validar o registro com scripts/validate_rights_registry.py;
6. somente depois importar, deduplicar, revisar qualidade/privacidade e separar documentos por split.

O relatório de triagem é evidência auxiliar, não decisão jurídica. Não usar a métrica de qualidade textual para substituir a revisão de direitos.

## 9. Conferência cruzada adicional — páginas oficiais e histórico de versões (13/12/2026)

Foi feita uma conferência entre a página atual da USP, a documentação do dataset no Hugging Face e o README da revisão v1.3:

- A página de download da USP lista v1.3 Ada como versão mais recente disponibilizada e aponta atualização em 26/11/2024.
- O cartão atual do Hugging Face identifica v2.0.1 Bea, com 2.108.999 instâncias, 15 GB na tabela de taxonomias e 3,11 GB como tamanho total dos arquivos do repositório. O mesmo cartão declara que os textos vieram de repositórios com licenças múltiplas e que a finalidade original do corpus é pesquisa acadêmica/linguística e computacional.
- O README versionado da v1.3 identifica CC BY-NC-SA 4.0 para o cabeçalho, enquanto o cartão atual da branch principal informa CC BY 4.0 para os cabeçalhos. Isso reforça que não se deve misturar releases nem presumir que a licença de metadados da versão atual vale para releases anteriores.
- A USP declara expressamente que os direitos dos documentos são individuais e constam dos metadados; a página da coleção também mostra licenças restritivas entre itens que aparecem em categorias de obras públicas.

Fontes oficiais consultadas:
- USP — página de download: https://sites.usp.br/corpuscarolina/corpus/
- Hugging Face — cartão atual: https://huggingface.co/datasets/carolina-c4ai/corpus-carolina
- Hugging Face — README v1.3: https://huggingface.co/datasets/carolina-c4ai/corpus-carolina/blob/v1.3/README.md
- Hugging Face — coleção v1.2: https://corpuscarolina.ime.usp.br/pt-br/corpus/1_2_Ada/collection

### Resultado desta conferência

1. **Não selecionar uma versão para ingestão ainda.** A diferença entre o que a USP publica e o cartão atual do Hugging Face precisa de confirmação do mantenedor.
2. **Não usar a licença do dataset nem a licença dos cabeçalhos como licença dos textos.** O conteúdo de cada documento mantém a licença da fonte de origem.
3. **Não presumir que a taxonomia `pub` equivale a domínio público.** O nome da categoria não substitui a licença e a verificação da obra/edição/tradução.
4. **Nenhum registro foi baixado, extraído, indexado, usado em embeddings ou treino.** Esta é uma revisão documental de páginas e metadados publicados, não uma auditoria linha a linha do conteúdo do dataset.
5. Para avançar, solicitar à equipe Carolina confirmação escrita da versão recomendada para uso e do escopo da licença dos cabeçalhos; em paralelo, só considerar itens cuja licença individual seja CC0-1.0 ou domínio público comprovado na fonte primária, sujeito à revisão humana e à compatibilidade com o uso pretendido.

**Status permanece: 0 documentos aprovados; treino e embeddings bloqueados.**
