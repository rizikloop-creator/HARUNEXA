# HARUNEXA — gate de liberação do corpus para treinamento

**Verificado em:** 2026-12-14  
**Estado:** BLOQUEADO — nenhum documento aprovado para treinamento.

Este documento registra o ponto de controle antes da primeira preparação de corpus real. Não altera snapshots, PDFs, filas, fichas de revisão ou registros originais.

## Estado confirmado no repositório

- Biblioteca Comum: 585 nomes de arquivos na fila individual; 188 grupos de autores; 9 grupos com associação título/arquivo ambígua.
- Os 20 HTTP 404 pertencem a um snapshot separado e comprovam somente falha no caminho testado. Não misturar com a auditoria amostral de 50 registros.
- Biblioteca Comum: os 585 itens permanecem sem revisão individual de direitos; treinamento, embeddings e RAG permanecem desautorizados.
- Brasiliana/BBM: Dom Casmurro (002038_COMPLETO.pdf), Memórias póstumas (002078_COMPLETO.pdf) e Quincas Borba (002113_COMPLETO.pdf) permanecem em HOLD por falta de esclarecimento das condições aplicáveis ao uso comercial e à distribuição de checkpoints.
- O repositório contém apenas `data/rights_registry.template.tsv`; não há registro de direitos preenchido e aprovado nem allowlist exportada.
- O workflow `HARUNEXA checks` passou em 2026-12-14 (run 49307387218) e publicou o artefato `harunexa-bc-texto-document-review-queue`. Esse sucesso valida testes e geração da fila; não aprova direitos nem libera conteúdo.

## Gate obrigatório por documento

Um documento só pode ser considerado para treinamento quando uma pessoa revisora registrar, para o arquivo exato:

1. identidade da obra, edição, autoria, ano e tradutor (ou ausência de tradução);
2. origem e URL HTTPS do arquivo e da evidência primária de direitos;
3. situação verificada dos direitos da obra e da tradução;
4. licença admitida pelo validador atual (`CC0-1.0` ou `Public-Domain`);
5. permissão explícita para treinamento, uso comercial e distribuição dos pesos;
6. obrigações de atribuição e como serão cumpridas;
7. decisão `approve`, data, revisor e justificativa fundamentada.

Qualquer campo ausente, conflitante ou ambíguo mantém o documento fora da allowlist. Não ampliar a lista de licenças sem decisão de compatibilidade documentada e testes.

## Sequência de liberação após revisão humana

1. Preencher manualmente `data/rights_registry.tsv` a partir de evidências verificadas — nunca copiar a aprovação de outro arquivo/edição.
2. Validar e exportar a allowlist:

   ```bash
   python scripts/validate_rights_registry.py --registry data/rights_registry.tsv --export-allowlist data/allowlist.tsv
   ```

3. Importar apenas pelo importador correspondente, que confere o arquivo exato e preserva manifesto/hash. Para o piloto BBM, manter o modo dry-run até a revisão e não usar `--download` antes da aprovação válida.
4. Inspecionar o texto extraído, páginas sem texto, caracteres anômalos, duplicações, elementos de terceiros e amostras visuais. A aprovação de direitos não certifica a qualidade da extração.
5. Preparar treino/validação/teste por documento/obra, nunca dividir trechos da mesma obra entre conjuntos. Preservar proveniência, identificador documental, hashes, licença e evidência no manifesto.
6. Rodar auditoria de qualidade, revisar os três arquivos de saída e congelar os hashes antes de qualquer treinamento.
7. Só então executar o treinador experimental e avaliar em dados de teste que não foram usados para ajustar tokenizer ou hiperparâmetros.

## Comandos existentes — não executar antes do gate

O pipeline genérico `scripts/prepare_dataset.py` valida formato, tamanho, duplicação e divisões, mas **não substitui a validação de direitos**. Não apontar esse script nem `training/train.py` para arquivos brutos, PDFs, snapshots ou dados sem proveniência aprovada.

Após uma importação aprovada produzir dados e manifestos auditáveis, a preparação técnica pode usar:

```bash
python scripts/prepare_dataset.py --input data/raw/approved_corpus.jsonl --output data/processed --min-chars 40
python -m unittest discover -s tests -v
```

Ajustar o caminho de entrada ao artefato real do importador; não criar um arquivo vazio ou sintético para simular corpus. Confirmar que treino e validação têm dados suficientes e que a separação por documento foi preservada antes de chamar `training/train.py`.

## Resultado desta verificação

**Corpus liberado: 0 documentos.**  
**JSONL de treinamento aprovado: não existe.**  
**Treinamento autorizado nesta etapa: não.**

A próxima ação é revisão documental humana e resolução de direitos por arquivo. Não baixar o arquivo de 57 GB, não fazer download em massa, não alterar os snapshots e não converter status pendente/HOLD em aprovação automática.

## Atualização — primeiro smoke training (14/12/2026)

O workflow [HARUNEXA synthetic smoke training](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49309925811) concluiu com sucesso. Foi treinado do zero um modelo experimental de 152.256 parâmetros em 100 passos CPU, usando somente um corpus sintético original interno (15 documentos de treino, 5 de validação e 3 de teste), separado por documento. O benchmark reservado avaliou 2.050 alvos: entropia cruzada média de 3,2809 bytes e perplexidade de 26,60 bytes. O checkpoint e os relatórios estão no artefato `harunexa-synthetic-smoke-training`.

**Esta execução não altera o gate do corpus externo:** documentos BC-TEXTO, DOU, Corpus Carolina, Project Gutenberg, MEC e BBM continuam sem aprovação para treinamento. O smoke corpus só prova a execução técnica do pipeline e não deve ser misturado ao corpus de produção nem usado para alegar capacidade conversacional.
