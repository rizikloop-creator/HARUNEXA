# Seleção do primeiro corpus externo — 15/12/2026

## Decisão

**Nenhuma fonte desta lista está automaticamente aprovada.** O primeiro lote externo deve conter apenas 3–10 documentos com registro humano individual completo, fonte oficial rastreável, licença/estado jurídico comprovado e permissões explícitas para treinamento, uso comercial e distribuição de pesos. O validador atual aceita somente `CC0-1.0` ou `Public-Domain`; não ampliar essa lista sem revisão jurídica específica da licença e do modelo de distribuição.

## Fontes oficiais examinadas

### 1. MEC — Domínio Público / MEC Livros

- Portal Domínio Público: https://portal.mec.gov.br/dominio-publico
- Política do acervo MEC Livros: https://meclivros.mec.gov.br/institucional/politica-do-acervo

A política do MEC contempla obras em domínio público, inclusive traduções cujo prazo patrimonial também expirou, e obras com licenciamento aberto expressamente comprovado. Isso torna o catálogo um bom local de busca inicial, mas cada obra/edição/tradução ainda precisa ser identificada e revisada. A presença no acervo ou o acesso gratuito não substitui prova documental de direitos para o uso pretendido.

**Uso neste projeto:** candidata para triagem individual. Não importar apenas com base no catálogo.

### 2. Fundação Biblioteca Nacional — BNDigital

- Perguntas e respostas sobre direitos: https://bndigital.bn.gov.br/perguntas-e-respostas/
- Orientações de uso: https://bndigital.bn.gov.br/orientacoes-de-uso-de-arquivos-digitais/
- Políticas de digitalização: https://bndigital.bn.gov.br/sobre-a-bndigital/politicas-de-digitalizacao/

A BNDigital informa que obras em domínio público podem ser reutilizadas com autoria/fonte citadas. Porém, materiais de coleções de instituições parceiras da Rede da Memória Virtual Brasileira exigem consentimento prévio da instituição detentora. A própria orientação distingue uso pessoal/de pesquisa de solicitações para uso comercial ou formatos diferentes.

**Uso neste projeto:** não é o primeiro lote automático. Só considerar item cuja ficha específica e instituição detentora permitam claramente o uso proposto, inclusive treino comercial e distribuição de pesos; caso contrário, manter HOLD.

### 3. SciELO Brasil

- Declaração de acesso aberto: https://www.scielo.org/pt-br/sobre-o-scielo/declaracao-de-acesso-aberto/
- Critérios SciELO Brasil: https://wp.scielo.org/wp-content/uploads/20200500-Criterios-SciELO-Brasil.pdf

A SciELO informa que o padrão CC-BY foi adotado para artigos desde 2015, enquanto periódicos anteriores podem manter licenças originais. CC-BY não é a mesma licença que CC0 e exige atribuição. O validador atual da HARUNEXA deliberadamente não aceita CC-BY.

**Uso neste projeto:** apenas fonte candidata futura. Não incluir no lote atual. Qualquer alteração da lista de licenças aceitas deve ter parecer jurídico específico, política de atribuição e avaliação das obrigações relacionadas a pesos.

## Critério de liberação por documento

Para cada arquivo, preencher os 18 campos de `data/rights_registry.template.tsv`, confirmando:
1. título, autor, edição e tradução exatos;
2. origem e URL de evidência da situação jurídica/licença;
3. autorização para treinamento;
4. autorização para uso comercial;
5. autorização para distribuição de pesos;
6. atribuições obrigatórias e observações de direitos;
7. revisão humana datada e identificada.

Depois, executar somente:
```bash
python scripts/validate_rights_registry.py \
  --registry data/rights_registry.tsv \
  --export-allowlist data/allowlist.tsv
```

O importador `scripts/import_hf_books.py` resolve um commit imutável da fonte, valida novamente o registro e cria manifesto com hashes. O treinador exige `--manifest` e bloqueia registros que não correspondam à aprovação por documento.

## Lote atual e bloqueios

- BC-TEXTO/UEL: revisão manual por arquivo ainda pendente; não usar snapshot nem detecção automática como aprovação.
- BBM/Machado: fichas de revisão individual existem; direitos da edição e da transcrição continuam em HOLD.
- DOU: candidata a análise separada, mas privacidade, PII e revisão de conteúdo ainda impedem liberação.
- Diálogos próprios: 11 diálogos foram autorizados apenas para SFT interno privado (9 treino/2 validação); isso não é corpus externo nem autorização para comércio/distribuição.

## Próxima ação

Priorizar 3–10 obras do MEC/BBM cujo documento e edição possam ser comprovados em fonte primária. Preencher apenas os fatos verificáveis e deixar qualquer permissão ausente como HOLD. Não fabricar decisão de direitos nem preencher `approve` automaticamente.
