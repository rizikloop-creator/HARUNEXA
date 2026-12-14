# HARUNEXA — pacote de revisão humana das edições BBM/USP

**Estado geral: PENDENTE. Nenhuma edição está aprovada, baixada pelo importador ou autorizada para treinamento.**

Este pacote organiza a revisão documental das três edições candidatas de Machado de Assis. É uma ferramenta de registro; não é parecer jurídico e não concede autorização. O catálogo da BBM/USP é evidência bibliográfica inicial, não prova suficiente sobre todos os componentes presentes no arquivo digital.

## 1. Regra de fluxo

1. Consultar a ficha institucional e abrir o PDF no visualizador oficial da BBM/USP para inspeção visual da edição exata.
2. Preencher a ficha individual correspondente, registrando página do PDF, página impressa, evidência observada e dúvidas. Não inventar dados ausentes.
3. Conferir separadamente o texto de Machado e qualquer conteúdo potencialmente acrescentado por terceiros: prefácio, apresentação, introdução, notas, comentários, índices editoriais, ilustrações, legendas, biografias, transcrições, traduções e material de capa.
4. Se houver qualquer elemento de autoria, titularidade, licença ou escopo incerto, deixar a edição como **HOLD / não aprovada** e registrar a dúvida.
5. Só depois da revisão humana integral e de uma decisão documentada, a pessoa revisora poderá preencher a linha correspondente de data/rights_registry.tsv. Não preencher training_permission=yes nem decision=approve por conveniência ou por causa do campo do catálogo.
6. O importador BBM só pode ser executado com --download quando o registro passar no validador e corresponder exatamente ao PDF, título, autor, ano e URL aprovados.

**Não usar a shortlist nem o campo “Domínio Público” do catálogo como autorização automática.** O script de auditoria local só funciona com um PDF que já esteja localmente disponível e não substitui a inspeção visual da edição.

## 2. Base documental consultada

A ficha institucional dos três itens identifica Machado de Assis (1839–1908), fornece editor, data, suporte físico, idioma e campo de direitos “Domínio público”:

- [Dom Casmurro — BBM/USP, registro bbm/4828](https://digital.bbm.usp.br/handle/bbm/4828)
- [Memorias posthumas de Braz Cubas — BBM/USP, registro bbm/4826](https://digital.bbm.usp.br/handle/bbm/4826?locale=pt_BR)
- [Quincas Borba — BBM/USP, registro bbm/5251](https://digital.bbm.usp.br/handle/bbm/5251)

Referência legal para a análise da obra original: [Lei 9.610/1998, art. 41 — Planalto](https://www.planalto.gov.br/ccivil_03/leis/l9610.htm). O artigo prevê 70 anos contados de 1º de janeiro do ano subsequente ao falecimento do autor. A ficha da BBM registra 1908 como ano de falecimento de Machado de Assis. A aplicação desse prazo à obra original não libera automaticamente contribuições independentes ou elementos de terceiros presentes numa edição digitalizada.

Data desta consulta dos registros: 13 de dezembro de 2026. Conferir novamente os registros na data da decisão.

## 3. Questão de paginação que precisa ser resolvida

| Edição | Paginação descrita no catálogo | Contagem informada para o PDF | Situação |
|---|---:|---:|---|
| Dom Casmurro (1899) | 404 p. | 419 páginas PDF | Mapear as páginas adicionais |
| Memórias póstumas de Brás Cubas (1881) | 389 p. + índice + 1 p. de errata | 405 páginas PDF | Mapear preliminares, índice, errata e páginas adicionais |
| Quincas Borba (1891) | 433 p. | 448 páginas PDF | Mapear as páginas adicionais |

A diferença entre paginação impressa descrita e quantidade de páginas PDF **não prova**, isoladamente, erro ou conteúdo protegido. Pode envolver capa, folhas de guarda, páginas em branco, preliminares, encadernação ou outros componentes. A pessoa revisora deve fazer o mapa entre página do PDF e numeração impressa e registrar a explicação observada. Se a explicação não puder ser confirmada, manter a edição em HOLD.

## 4. Checklist obrigatório para cada edição

### Identidade e integridade do exemplar
- [ ] A capa/encadernação corresponde ao título e ao exemplar descrito.
- [ ] A folha de rosto confirma título, autor, editor, local e ano.
- [ ] A identificação editorial e o colofão/impressão, quando existentes, foram conferidos.
- [ ] A sequência do PDF foi conferida do início ao fim; páginas ausentes, repetidas, fora de ordem ou ilegíveis foram registradas.
- [ ] A paginação impressa foi mapeada contra a página PDF.
- [ ] Não houve troca pelo registro de outro exemplar ou por outra edição de mesmo título.

### Conteúdo e contribuições de terceiros
- [ ] Prefácio, apresentação, introdução e notas iniciais foram identificados e atribuídos.
- [ ] Notas de rodapé, comentários, notas explicativas e aparato crítico foram identificados e atribuídos.
- [ ] Índice, glossário, cronologia, bibliografia e biografia foram identificados e atribuídos.
- [ ] Ilustrações, retratos, mapas, fac-símiles, legendas e elementos gráficos foram identificados e atribuídos.
- [ ] Capa, sobrecapa, lombada, anúncios, ex-libris, dedicatórias e manuscritos foram avaliados separadamente.
- [ ] A frase antiga de reserva de direitos observada nas páginas iniciais de Dom Casmurro foi localizada em contexto e registrada sem presumir seu efeito jurídico atual.
- [ ] Qualquer contribuição que não seja claramente parte do texto original de Machado foi excluída do escopo ou teve sua situação de direitos comprovada.

### Fidelidade da extração (somente após o gate de direitos e disponibilidade autorizada do PDF)
- [ ] A camada textual foi verificada; páginas sem texto foram classificadas como página em branco, escaneamento ou falha não resolvida.
- [ ] Amostras do início, meio e fim foram comparadas visualmente com as páginas do PDF.
- [ ] Acentuação, ortografia histórica, pontuação, parágrafos, travessões, notas e quebras de capítulo foram avaliados.
- [ ] O relatório audit_pdf_samples.py foi guardado como evidência técnica, sem ser tratado como aprovação.
- [ ] Trechos de texto extraído não foram incorporados ao corpus antes da decisão.

### Decisão documentada
- [ ] O revisor registrou nome/identificação profissional ou responsável interno conforme a política do projeto.
- [ ] As fontes e páginas que sustentam a decisão foram registradas.
- [ ] A autorização cobre explicitamente preparação de texto e treinamento, se ambos forem pretendidos.
- [ ] Toda dúvida restante foi resolvida ou a decisão ficou como HOLD/REJECT.
- [ ] A linha de data/rights_registry.tsv foi preenchida manualmente somente após a decisão.

## 5. Como registrar cada ocorrência

| Campo | O que registrar |
|---|---|
| PDF | Número da página no visualizador, começando em 1 |
| Página impressa | Número impresso ou “sem numeração” |
| Tipo | Ex.: prefácio, nota, ilustração, reserva de direitos, página em branco |
| Texto/descrição | Resumo factual curto, sem copiar longos trechos |
| Atribuição | Nome indicado, “não identificado” ou “não se aplica” |
| Evidência | URL oficial e referência de página/folha |
| Situação | clear, excluded, evidence_needed, hold |
| Observação | O que ainda precisa ser esclarecido |

Não armazenar dados pessoais de antigos proprietários ou anotações privadas desnecessárias. Se o arquivo mostrar ex-libris, dedicatória ou manuscrito, registrar apenas o fato necessário à proveniência e à decisão de escopo.

## 6. Estados permitidos nesta etapa

- pending_human_review: ainda não revisado.
- in_review: inspeção humana em andamento.
- hold_unresolved_rights: existe dúvida que impede aprovação.
- rejected: edição ou componente não aprovado para o uso pretendido.
- reviewed_pending_registry: revisão humana encerrada, aguardando registro/validação administrativa.

Apenas a pessoa revisora pode decidir se existe base para preencher o registro oficial de direitos. Não há botão, rotina ou script que transforme automaticamente estes estados em aprovação.

## 7. Depois da aprovação humana

Somente para um PDF individual efetivamente aprovado e com a linha completa correspondente em data/rights_registry.tsv:

1. Validar o registro e a correspondência exata do PDF.
2. Fazer download pelo importador restrito.
3. Calcular hash e preservar o original.
4. Extrair texto sem OCR automático.
5. Avaliar cobertura, páginas vazias, duplicações, caracteres anômalos e fidelidade por amostras humanas.
6. Separar conteúdo aprovado para preparação de texto; não misturar componentes excluídos ou não resolvidos.
7. Preparar documentos com proveniência e metadados para uma memória RAG isolada.
8. Avaliar recuperação e citações antes de conectar ao cérebro central HARUNEXA.

A aprovação para usar uma obra na memória RAG e a autorização para treinamento do modelo devem ser registradas como escopos explícitos. Não presumir que uma autorização implica a outra.

## 8. Fichas individuais

- [Ficha: Dom Casmurro (1899)](BBM_REVIEW_DOM_CASMURRO.md)
- [Ficha: Memórias póstumas de Brás Cubas (1881)](BBM_REVIEW_MEMORIAS_POSTUMAS.md)
- [Ficha: Quincas Borba (1891)](BBM_REVIEW_QUINCAS_BORBA.md)

**Estado do pacote:** preparado; revisão visual integral ainda não executada; nenhum registro aprovado; nenhum PDF importado.
