# HARUNEXA — revisão de fonte alternativa: legislação federal oficial

**Data da revisão:** 13–14/12/2026  
**Decisão:** candidata prioritária para um subcorpus formal/jurídico em português; **nenhum registro está aprovado para treinamento, embeddings ou RAG nesta revisão**.

## 1. Por que esta rota merece avançar

Além do recorte do Diário Oficial da União (INLABS), há fontes institucionais para localizar e consultar atos normativos federais:

- Portal da Legislação / REFLEGIS da Presidência da República: reúne atos normativos federais de hierarquia superior desde 1889 e informa que parte dos textos integrais está disponível por link.
- Senado Federal / SIGEN: oferece serviços web para pesquisar normas jurídicas e recuperar seus detalhes por URN, código ou tipo/número/ano.
- LexML: disponibiliza serviços de pesquisa e metadados em formatos legíveis por máquina; o portal reúne normas, projetos, jurisprudência, doutrina e documentos correlatos.

Referências oficiais:
- Portal da Legislação / REFLEGIS: https://www4.planalto.gov.br/legislacao/portal-legis/busca-avancada
- Senado — Dados Abertos de Legislação: https://www12.senado.leg.br/dados-abertos/legislativo/legislacao
- Senado — conjuntos e serviços web: https://www12.senado.leg.br/dados-abertos/conjuntos?grupo=legislacao&portal=legislativo
- LexML — Dados Abertos: https://projeto.lexml.gov.br/transparencia/dados-abertos
- LexML — documentação Open Data: https://projeto.lexml.gov.br/open-data

## 2. Base jurídica e limite da conclusão

O art. 8º, IV, da Lei 9.610/1998 exclui da proteção autoral textos de tratados, leis, decretos, regulamentos, decisões judiciais e demais atos oficiais. A Lei 14.129/2021, art. 29, prevê livre utilização pela sociedade dos dados disponibilizados por prestadores de serviços públicos e de informações de transparência ativa, observados os princípios da LGPD.

Essas disposições tornam os próprios atos oficiais uma classe de material promissora. **Não significam que todo o conteúdo encontrado nos portais, bases, compilações ou anexos esteja automaticamente liberado.** Metadados editoriais, comentários doutrinários, notas de terceiros, documentos anexos, dados pessoais, compilações e condições específicas do serviço precisam de análise própria. A licença/termos do endpoint e a aplicabilidade da regra ao registro exato devem ser documentadas antes da ingestão.

Referências:
- Lei 9.610/1998: https://www.planalto.gov.br/ccivil_03/leis/l9610.htm
- Lei 14.129/2021, art. 29: https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14129.htm
- Política de Dados Abertos do Governo Federal: https://www.gov.br/gestao/pt-br/acesso-a-informacao/dados-abertos

## 3. Escopo permitido para a triagem inicial

Priorizar atos normativos oficiais com identificação inequívoca, por exemplo:
- Constituição, emendas constitucionais e leis;
- decretos e decretos-leis;
- medidas provisórias;
- atos normativos federais com texto integral oficial e identificador estável.

Não incluir automaticamente:
- doutrina, comentários, pareceres privados ou material de terceiros;
- notícias, páginas explicativas e textos editoriais dos portais;
- anexos que reproduzam obras protegidas ou conteúdo de terceiros;
- registros com dados pessoais ou sensíveis desnecessários;
- matérias do DOU que não sejam claramente o próprio ato oficial.

A jurisprudência pode ser investigada em uma etapa separada, porque a decisão judicial é uma categoria distinta e pode conter dados pessoais, segredos de justiça ou material de terceiros.

## 4. Proveniência e qualidade obrigatórias por ato

Cada registro candidato deve preservar:
1. tipo, número, ano, órgão emissor e identificador oficial;
2. data de assinatura, publicação, vigência e situação normativa, quando disponíveis;
3. URL oficial e fonte de descoberta (Planalto, Senado, LexML ou INLABS);
4. versão exata do texto (original, retificação ou texto consolidado), sem misturá-las;
5. data de obtenção, hash SHA-256 do arquivo e hash do texto normalizado;
6. relação de alteração/revogação e referência cruzada, quando aplicável;
7. sinalizadores de privacidade, anexos, texto de terceiros, duplicação e corrupção;
8. decisão humana e justificativa de uso pretendido.

Textos consolidados não devem substituir silenciosamente a redação histórica. Para avaliação temporal, cada versão precisa ser tratada como documento separado, ligado ao ato de origem. A normalização não pode apagar artigos, parágrafos, incisos, alíneas, notas de vigência ou datas.

## 5. Plano de auditoria antes de qualquer ingestão

1. Selecionar um lote pequeno e estratificado de atos oficiais (por tipo, período e órgão), sem baixar o corpus inteiro.
2. Comparar cada texto com sua publicação oficial no DOU ou com a fonte institucional responsável.
3. Verificar se o documento é efetivamente um ato oficial e se o arquivo contém apenas o ato e elementos oficiais necessários.
4. Detectar dados pessoais, CPFs, telefones, e-mails, endereços residenciais e conteúdo sensível; manter sinalizadores para revisão contextual, sem publicar o corpo do documento nos relatórios.
5. Medir texto vazio, caracteres quebrados, duplicatas, versões conflitantes, truncamento e consistência estrutural.
6. Fazer revisão humana das amostras, registrar exceções e manter treino/validação/teste separados por ato e família documental.
7. Somente após a revisão jurídica/operacional específica, registrar os documentos aprovados e as permissões no fluxo de direitos da HARUNEXA.

O subcorpus jurídico deve ser limitado e avaliado separadamente. Ele não substitui literatura, linguagem cotidiana, diálogos ou português brasileiro informal.

## 6. Relação com o piloto DOU já auditado

O snapshot `dataseek/ptbr-dou` fixado no commit `23d9aef6ab7744ae76ef3af222ec82ec5cc66772` foi auditado em 20.124 registros. A auditoria ampliada encontrou 0 erros de JSON, 0 IDs de matéria duplicados e 7 textos duplicados após normalização; 18.193 registros ficaram apenas como candidatos à revisão humana e 1.931 foram retidos. **Aprovação humana: 0.** Todas as linhas continuam com `training_allowed=false` e `embedding_allowed=false`.

O resultado demonstra que a fonte é tecnicamente processável, não que os registros estejam liberados. A nova rota Planalto/Senado/LexML deve buscar atos identificáveis e comparáveis com a fonte oficial, sem herdar uma autorização genérica do DOU ou de um portal.

Consulte também [DOU_SOURCE_REVIEW.md](DOU_SOURCE_REVIEW.md) e [dou_audit.md](../docs/dou_audit.md).

## 7. Decisão operacional

**Status: CANDIDATA PARA AUDITORIA CONTROLADA; NÃO APROVADA PARA TREINO.** Não baixar em massa, não criar allowlist, não gerar embeddings e não iniciar treinamento com base apenas na disponibilidade dos portais ou no art. 8º, IV.

Próximo passo: construir uma amostra documental pequena de atos normativos oficiais, comparar os textos entre REFLEGIS/Planalto e DOU, registrar versão e proveniência e executar revisão de privacidade e integridade. Só registros que passem por todos os gates poderão avançar.


## 8. Conector de metadados — implementação inicial (13/12/2026)

Foi adicionado um extrator de metadados JSON-LD, sem texto integral:
- `scripts/harvest_legislation_metadata.py`
- `tests/test_harvest_legislation_metadata.py`
- `data/legislation_metadata_urls.txt` (uma única página de norma para piloto)
- `.github/workflows/legislation-metadata.yml` (execução manual; testes + coleta + artefato)
- `data/LEGISLATION_METADATA_CONNECTOR.md` (procedimento e limites)

A página institucional do projeto LexML informa que o Senado publica metadados das normas federais em JSON-LD Schema.org/Legislation e orienta localizar o bloco `application/ld+json` no código-fonte da página. A página identificada para o piloto é a Lei nº 11.340/2006, URN `urn:lex:br:federal:lei:2006-08-07;11340`. O registro público mostra a publicação original no DOU e links separados para texto atualizado no Planalto, publicação original na Câmara e publicação original no Senado. Isso permite comparar versões sem tratar a página de descoberta como texto oficial definitivo.

**Limite atual:** o extrator e os testes foram gravados no repositório, mas a coleta ao vivo e a execução dos testes em GitHub Actions ainda não foram confirmadas. O workflow está preparado para execução manual; não declarar sucesso até haver um run concluído e o artefato ser inspecionado.

O SIGEN tem serviços oficiais documentados para pesquisa e detalhamento por URN/código/tipo-número-ano. O Swagger do serviço de pesquisa foi localizado, mas seu esquema OpenAPI não ficou legível nesta auditoria; por isso, o conector ainda não faz chamadas SIGEN. O SRU do LexML também permanece desligado até que o endpoint e a resposta XML sejam verificados de ponta a ponta. Não usar HTTP 200 isoladamente como prova de resposta válida.

Todos os metadados gerados ficam com `training_allowed=false`, `embedding_allowed=false` e `rag_allowed=false`. Nenhum texto legal é obtido por esse script.


A primeira amostra documental selecionada é a [Lei nº 11.340/2006 — revisão de versões e fontes](LEGISLATION_SAMPLE_REVIEW_LEI_11340.md). O registro permanece pendente; nenhuma permissão foi concedida.
