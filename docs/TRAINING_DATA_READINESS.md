# HARUNEXA — preparação segura dos dados para treinamento

## Estado atual

**Ainda não há um corpus liberado para iniciar o pré-treinamento de um assistente geral em português brasileiro.** O pipeline de preparação está pronto para classificar, normalizar de forma conservadora, detectar contaminações e bloquear dados sem revisão individual.

O corpus Machado de Assis continua sendo tratado como literatura histórica em português (pt), não como português brasileiro contemporâneo (pt-BR). Mesmo um documento literário com direitos aprovados não vira automaticamente um exemplo de instrução ou diálogo.

O manifesto do conjunto declara CC0-1.0, mas conserva PENDING_INDEPENDENT_HUMAN_REVIEW. O registro por documento deve ser revisado antes da ingestão. O catálogo público, por si só, não libera cada obra, edição ou transcrição.

## O que o pipeline faz

Execute:

    python -m training.import_machado_corpus \
      --output data/machado_assis_candidate \
      --report outputs/machado-corpus-source-audit.json

Depois prepare a allowlist com o registro de direitos:

    python -m training.prepare_training_data \
      --data-dir data/machado_assis_candidate \
      --rights-registry data/rights_registry.tsv \
      --output outputs/training-readiness

O pipeline:

1. Mantém os textos originais e produz cópias derivadas separadas.
2. Normaliza somente BOM inicial, quebras de linha, espaços não separáveis e Unicode NFC.
3. Não corrige grafia antiga, não remove sinais de citação e não reescreve conteúdo.
4. Coloca controles C1 (U+0080–U+009F), caracteres de substituição, tags/entidades HTML, documentos curtos, tokens alfanuméricos suspeitos e repetição excessiva em revisão.
5. Verifica vazamento de obras e duplicatas entre treino, validação e teste.
6. Classifica o corpus Machado/Gutenberg/Wikisource como historical_literary, com idioma pt sem assumir variante regional.
7. Só permite um registro se a qualidade estiver limpa, o perfil for compatível e existir uma aprovação individual completa de direitos.
8. Produz JSONL elegíveis separados e uma fila de revisão sem copiar o texto integral.

## Registro de direitos por documento

O arquivo de aprovação deve usar o cabeçalho de 18 colunas definido em data/RIGHTS_REVIEW.md. Para este importador, o campo filename deve conter exatamente o document_id do JSONL. O work_title e source_url precisam corresponder ao registro de origem.

A política conservadora exige direitos da obra e da tradução/edição verificados, licença permitida, evidência HTTPS, autorização explícita de treinamento, uso comercial e distribuição do checkpoint, obrigações de atribuição, decisão humana approve, data, revisor e nota fundamentada. Se qualquer campo faltar ou divergir, o pipeline falha fechado.

Não preencher o registro automaticamente com base no cartão CC0 do dataset. Não inventar autores, tradutores, datas ou permissões. Não alterar a planilha de revisão C1 para aprovar direitos: correspondência visual de pontuação é diferente de aprovação de direitos autorais.

## C1 e texto histórico

Os caracteres C1 encontrados no corpus podem representar sinais de pontuação, mas os offsets precisam de prova visual e aprovação humana. O script não transforma U+0093/U+0094 em guillemets automaticamente. Casos sem fac-símile suficiente, com contexto ambíguo ou sem sign-off permanecem fora dos dados elegíveis. O original e seu hash devem ser preservados.

A ortografia histórica não é erro de limpeza. Não modernizar obras literárias silenciosamente. Manter a coleção literária isolada.

## Separação entre pré-treinamento e SFT

- **Pré-treinamento literário:** material literário histórico, com os direitos verificados, pode ser considerado apenas para um modelo/experimento de domínio literário.
- **Pré-treinamento do assistente:** exige um corpus amplo e equilibrado em português brasileiro contemporâneo, com proveniência e permissões aprovadas, não apenas livros históricos.
- **SFT privado:** o piloto original tem 9 conversas de treino e 2 de validação, com autorização apenas para uso interno privado. É um piloto pequeno, não um conjunto suficiente para treinamento de produção; não autoriza uso comercial nem distribuição do checkpoint.
- **Teste:** deve conter exemplos novos e independentes, nunca usados para treinar ou selecionar hiperparâmetros.

## Critérios mínimos do gate atual

O relatório marca training_ready_for_ptbr_assistant=true somente quando há pelo menos 100 documentos elegíveis de treino, 20 de validação e 20 de teste, sem vazamento entre obras, com qualidade limpa, classificação pt-BR aprovada e direitos individuais aprovados. Esses valores são mínimos técnicos de triagem, não garantia de qualidade ou escala suficiente para um modelo competitivo.

O workflow HARUNEXA training data readiness audit não inicia treinamento. Ele reimporta a fonte fixada, roda os testes, gera fila de revisão e publica apenas relatórios sem texto integral. Quando o gate passar, o treinamento deverá ser uma etapa separada, com configuração e validação próprias.

## Situação registrada

- Machado: classificado como literatura histórica em português; não serve como corpus do assistente por si só.
- Direitos Machado: pendentes de revisão individual.
- C1: não corrigido automaticamente; fila exige conferência visual e sign-off.
- Dados sintéticos privados: 9 treino / 2 validação; piloto concluído, mas insuficiente.
- Novo pré-treinamento: bloqueado até que exista um conjunto de dados compatível e aprovado.
