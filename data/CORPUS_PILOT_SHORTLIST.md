# HARUNEXA — shortlist do primeiro corpus-piloto

**Data da pesquisa:** 2026-12-13  
**Estado:** shortlist documental; nenhum arquivo foi baixado ou aprovado para treinamento nesta etapa.

## Critério de seleção

- Obra original em português, sem tradutor indicado.
- Registro de edição identificável em repositório institucional.
- Campo de direitos do item explicitamente marcado como domínio público.
- Fonte e evidência de direitos acessíveis por HTTPS.
- Começar com três obras, não com um corpus de dezenas de gigabytes.
- Manter revisão humana individual antes de qualquer ingestão.

A Lei brasileira 9.610/1998, art. 41, estabelece proteção patrimonial por 70 anos contados de 1º de janeiro do ano seguinte ao falecimento do autor. O catálogo da Biblioteca Brasiliana Guita e José Mindlin (USP) identifica Machado de Assis (1839–1908) e marca os registros abaixo como “Domínio Público”. Isso fornece uma base documental forte para a triagem, mas não substitui a revisão final da edição/arquivo e o preenchimento do registro de direitos pela pessoa responsável.

## Obras candidatas

| Obra / edição | Registro institucional | Direitos no registro | Estado HARUNEXA |
|---|---|---|---|
| Dom Casmurro, edição Garnier, 1899 | https://digital.bbm.usp.br/handle/bbm/4828 | Domínio Público | pending_human_review |
| Memórias póstumas de Brás Cubas, Typographia Nacional, 1881 | https://digital.bbm.usp.br/handle/bbm/4826?locale=pt_BR | Domínio público | pending_human_review |
| Quincas Borba, B. L. Garnier, 1891 | https://digital.bbm.usp.br/handle/bbm/5251 | Domínio público | pending_human_review |

Os três registros indicam Machado de Assis como autor e não apresentam tradutor, pois são obras originais em português. Os metadados também identificam a edição e a instituição custodiante. Não usar outras edições, transcrições modernas ou prefácios sem uma revisão própria.

## Fontes legais e institucionais

- Lei 9.610/1998, art. 41: https://www.gov.br/propriedade-intelectual/pt-br/legislacao/direitos-autorais/legislacao-nacional/lei-9610.pdf
- Orientações da Biblioteca Nacional sobre reutilização e atribuição: https://bndigital.bn.gov.br/orientacoes-de-uso-de-arquivos-digitais/
- Dom Casmurro — metadados BBM/USP: https://digital.bbm.usp.br/handle/bbm/4828
- Memórias póstumas — metadados BBM/USP: https://digital.bbm.usp.br/handle/bbm/4826?locale=pt_BR
- Quincas Borba — metadados BBM/USP: https://digital.bbm.usp.br/handle/bbm/5251

## Conferência preliminar dos PDFs

Os links dos arquivos associados foram abertos e as páginas de título foram conferidas visualmente:

| Obra | Arquivo exato | Páginas do PDF | Tamanho informado no catálogo |
|---|---|---:|---:|
| Dom Casmurro | 002038_COMPLETO.pdf | 419 | 9,13 MB |
| Memórias póstumas de Brás Cubas | 002078_COMPLETO.pdf | 405 | 7,53 MB |
| Quincas Borba | 002113_COMPLETO.pdf | 448 | 9,36 MB |

As capas visíveis correspondem aos títulos esperados. No texto indexado do PDF de Dom Casmurro aparece uma antiga frase de reserva de direitos na parte inicial. Ela precisa ser verificada no contexto da página e não foi interpretada como uma conclusão jurídica sobre a situação atual. Os registros digitais também exibem um aviso geral de direitos autorais aplicável a itens salvo indicação em contrário; os campos específicos dos três registros estão marcados como domínio público.

A busca automática por “prefácio” e “introdução” não retornou ocorrências nos três PDFs. Isso não prova que não exista material editorial: páginas escaneadas e falhas de reconhecimento podem não aparecer na busca. Esta conferência não é uma leitura integral página por página e não aprova nenhum arquivo para treinamento.

O script scripts/import_bbm_pilot.py agora exige uma linha humana aprovada para o nome exato do PDF, título, autor, ano, URL do arquivo e URL do registro institucional. O modo padrão é somente simulação. O download exige o parâmetro explícito --download e o arquivo passa por limite de tamanho, verificação de domínio, SHA-256 e tentativa de extração da camada de texto. OCR não é executado automaticamente. Detalhes: data/BBM_PILOT_IMPORT.md.

## Limites e decisão

O status “Domínio Público” exibido no catálogo é evidência por item, não uma autorização genérica para qualquer arquivo que use o mesmo título. Antes de importar:
1. abrir o PDF específico e confirmar que corresponde à edição catalogada;
2. verificar que o arquivo não inclui introdução, notas, ilustrações ou material editorial protegido que será ingerido junto;
3. registrar a fonte e a evidência no arquivo data/rights_registry.tsv;
4. um revisor humano deve confirmar training_permission=yes, decision=approve e preencher identificação apropriada e data;
5. só então executar scripts/validate_rights_registry.py e a preparação de corpus.

A HARUNEXA não deve preencher a aprovação em nome do revisor. Por isso, esta shortlist não cria allowlist, não cria JSONL de treino e não autoriza o download automático. O piloto recomendado é limitado a estas três edições, após a revisão, com extração de texto e inspeção de amostras. Separar treino/validação/teste por obra, nunca por trecho aleatório da mesma obra.

## Atualização de compatibilidade de uso (14/12/2026)

**Decisão atual: HOLD para treinamento comercial e distribuição de checkpoint.** A página oficial “Orientações para o uso” da Brasiliana Digital, anexada ao PDF digitalizado, estabelece uso da obra apenas para fins não comerciais e pede que o conteúdo não seja republicado na internet sem autorização expressa. As normas oficiais da BBM também dizem que uso comercial de reprodução exige formalização de pedido e autorização da Direção.

Isso conflita com o requisito atual da HARUNEXA de comprovar explicitamente uso comercial e distribuição dos pesos derivados. A marcação “Domínio Público” nos registros sustenta a triagem sobre a obra original, mas não resolve sozinha as condições de reprodução/uso do objeto digital e seus arquivos. Portanto, as três edições não podem ser consideradas aprovadas nem baixadas pelo importador para o uso pretendido enquanto a BBM não esclarecer por escrito se autoriza download local, extração textual, pré-treinamento, eventual uso comercial do modelo e distribuição dos pesos.

Fontes oficiais:
- Orientações da Brasiliana Digital reproduzidas nos próprios PDFs.
- Normas e Funcionamento da BBM, seção 4.2: https://bibliotecamindlin.usp.br/pt-br/normas-e-funcionamento/
- Lei 9.610/1998, arts. 8º, 14, 22, 28, 29 e 41: https://www.gov.br/propriedade-intelectual/pt-br/legislacao/direitos-autorais/legislacao-nacional/lei-9610.pdf

Não confundir domínio público da obra original com autorização irrestrita sobre a reprodução digital, imagens, elementos editoriais ou condições contratuais do repositório. A shortlist fica preservada como documentação bibliográfica, mas não é o caminho ativo de ingestão até esclarecimento institucional.
