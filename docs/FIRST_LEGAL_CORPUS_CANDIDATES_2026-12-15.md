# Primeiro lote jurídico oficial — candidatos para revisão

**Data da pesquisa:** 15/12/2026  
**Estado:** candidatos documentados; nenhum ainda aprovado no rights_registry.tsv.

## Base autoral

O art. 8º, IV, da Lei nº 9.610/1998 dispõe que textos de tratados, leis, decretos, regulamentos, decisões judiciais e demais atos oficiais não são objeto de proteção por direitos autorais. Texto oficial: https://www2.camara.leg.br/legin/fed/lei/1998/lei-9610-19-fevereiro-1998-365399-normaatualizada-pl.html

Isso fundamenta classificar o texto normativo oficial, sem elementos editoriais de terceiros, como candidato Public-Domain. Não torna automaticamente livre toda compilação, base de dados, comentário, doutrina, tradução, anotação privada ou arquivo de terceiros. O conteúdo importado deve ser somente o ato oficial e suas alterações normativas identificadas.

## Candidatos prioritários

| Documento | Fonte oficial | Uso inicial sugerido |
|---|---|---|
| Constituição da República Federativa do Brasil — texto compilado | https://planalto.gov.br/ccivil_03/constituicao/constituicaocompilado.htm | RAG jurídico, consulta por artigo e versão |
| Lei nº 12.527/2011 — Lei de Acesso à Informação | https://planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12527.htm | RAG jurídico, transparência e acesso à informação |
| Lei nº 13.709/2018 — LGPD, texto compilado | https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm | RAG jurídico, proteção de dados e privacidade |

A pesquisa localizou as fontes oficiais no Planalto. A Constituição consolidada apresenta alterações constitucionais recentes em 2026. A versão consolidada da LGPD também mostra alteração legislativa de 2026 (Lei nº 15.352/2026), portanto a data e a versão do snapshot precisam ficar registradas no manifesto. Para a LAI, o Senado e a Câmara também fornecem registros oficiais da lei, publicação original e versão atualizada; a fonte primária do treino/RAG deve continuar sendo o texto oficial identificado no Planalto.

## Decisão de uso

**Primeira aplicação: RAG jurídico com citação, não pretraining geral.**

Esses três atos são úteis para validar:
- captura de texto oficial, versão e data;
- segmentação por artigo/inciso/parágrafo;
- proveniência, URL e hash por documento e por trecho;
- recuperação e citação de dispositivos;
- atualização incremental quando uma lei for alterada.

Eles não são um corpus amplo de português nem demonstram capacidade conversacional. O modelo deve citar o ato e a versão recuperada; nunca misturar o texto legal com interpretação jurisprudencial ou doutrina.

## Revisão obrigatória antes de liberar

Para cada um dos três documentos:
1. Capturar o texto exato da fonte oficial HTTPS e registrar data/hora de coleta e URL canônica.
2. Confirmar que o arquivo contém apenas texto do ato oficial e alterações legislativas, sem comentários, notas editoriais ou conteúdo de terceiros.
3. Verificar versão, vigência, revogações e alterações posteriores; preservar o texto integral versionado e nunca sobrescrever snapshot antigo.
4. Fazer triagem de dados pessoais inseridos em anexos ou trechos incorporados; excluir anexos não normativos e registros alheios ao ato.
5. Registrar a fundamentação do art. 8º, IV, da Lei 9.610/1998 no registro de cada documento, com license=Public-Domain, work_rights_status=verified_public_domain e translation_rights_status=not_applicable somente depois da revisão humana.
6. Confirmar explicitamente permissões do uso pretendido no registro. Não converter este documento de candidatos em allowlist nem preencher revisor/data/decisão antecipadamente.

O gate existente exige decisão humana individual, permissão de treinamento, uso comercial e distribuição de checkpoints, URL de evidência e nota fundamentada. A fundamentação legal é forte para o texto normativo oficial, mas o validador não verifica a conclusão jurídica por conta própria.

## Exclusões

- Lei nº 11.340/2006: permanece fora do conjunto até revisão humana e autorização expressa própria, conforme a decisão já registrada no projeto.
- Jurisprudência STF: não incluída neste primeiro lote. Exige fonte oficial, captura de versão, revisão de privacidade e uma auditoria separada.
- Doutrina, artigos, livros, pareceres e comentários editoriais: não estão cobertos pelo art. 8º, IV, apenas por tratarem de leis.

## Fontes de verificação

- Lei 9.610/1998, art. 8º, IV (Câmara dos Deputados): https://www2.camara.leg.br/legin/fed/lei/1998/lei-9610-19-fevereiro-1998-365399-normaatualizada-pl.html
- Constituição compilada (Planalto): https://planalto.gov.br/ccivil_03/constituicao/constituicaocompilado.htm
- Lei 12.527/2011 (Planalto): https://planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12527.htm
- Lei 13.709/2018 compilada (Planalto): https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm
- Registro da LAI e referência à publicação original (Senado): https://legis.senado.gov.br/norma/584383
