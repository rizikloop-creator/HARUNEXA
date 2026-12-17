# V4 pt-BR SFT — contrato de famílias, diversidade e divisão independente

Este contrato prepara um conjunto novo, sem reutilizar o lote V3 bloqueado. O validador estrutural não escreve exemplos nem concede aprovação de direitos ou qualidade.

## Metadados obrigatórios por conversa

Cada registro JSONL deve conter:
- `id`: identificador único.
- `group_id`: unidade indivisível da conversa.
- `messages`: turnos completos de usuário e assistente.
- `families`: IDs estáveis e não vazios para `origin`, `authorship`, `task` e `structure`.
- `prompt_family_ids`: um ID estável por turno de usuário, na mesma ordem das mensagens. Paráfrases ou variações de uma mesma pergunta substantiva devem compartilhar o mesmo ID.

Exemplo estrutural (valores ilustrativos, não dados aprovados):

```json
{
  "id": "v4-example-0001",
  "group_id": "conversation-family-001",
  "messages": [
    {"role": "user", "content": "Pergunta original..."},
    {"role": "assistant", "content": "Resposta original..."}
  ],
  "families": {
    "origin": "original-authoring-batch-a",
    "authorship": "author-family-a",
    "task": "explain-compare",
    "structure": "multi-turn-with-correction"
  },
  "prompt_family_ids": ["prompt-family-0001"]
}
```

Os IDs de família devem refletir relações reais. Não atribua IDs diferentes a paráfrases ou variantes da mesma origem, autoria, tarefa, estrutura ou prompt substantivo. O vetor `prompt_family_ids` deve ter exatamente um elemento por par usuário/assistente.

## Regra de divisão

1. Classificar origem, autoria, tarefa, estrutura e famílias de prompt antes de dividir.
2. Atribuir cada família inteira a um único split.
3. Garantir que nenhum ID, grupo, conversa exata, família de prompt, par pergunta/resposta exato ou outra família atravesse treino, validação e teste.
4. Manter o teste final reservado, sem seleção de hiperparâmetros.
5. Nunca reutilizar `ptbr-v3-*` ou o lote V3.

## Portão de repetição

- O validador conta pares pergunta/resposta exatos e famílias de prompt por split.
- Por padrão, rejeita qualquer par pergunta/resposta ou família de prompt que apareça mais de 5 vezes no mesmo split.
- Registra número de turnos, pares únicos, ocorrências duplicadas e distribuição de tamanho das respostas por categoria.
- Não elimina nem altera exemplos silenciosamente; exige curadoria antes de qualquer treino.

A auditoria V3 de 17/12/2026 encontrou 3.600 turnos, 1.401 prompts únicos, 1.691 pares pergunta/resposta únicos e 1.909 ocorrências duplicadas. Isso representa 53% de repetições exatas de Q/A. O V3 continua bloqueado e esses exemplos não podem alimentar o novo V4.

## Validação estrutural e de qualidade repetitiva

```bash
python -m training.validate_sft_families \
  --train data/conversations/v4/train.jsonl \
  --validation data/conversations/v4/validation.jsonl \
  --test data/conversations/v4/test.jsonl \
  --max-exact-qa-frequency 5 \
  --max-prompt-family-frequency 5 \
  --output outputs/v4-family-isolation.json
```

O validador gera hashes SHA-256, contagens por família, duplicação Q/A e de famílias de prompt, e estatísticas de comprimento. Qualquer vazamento, duplicata em excesso ou metadado ausente interrompe o processo.

## Registro formal das fontes candidatas

O inventário versionado está em `data/rights_reviews/v4_candidate_sources.json`. Todas as fontes começam com `training_eligible=false` e `commercial_training_eligible=false`; o inventário não alimenta o loader de treino.

O Project Gutenberg avisa que o status de domínio público nos EUA não garante o status fora dos EUA e pede que não se faça download automatizado em massa pelo site principal; para lotes, deve-se usar um mirror oficial e seguir as regras do projeto. Portanto, para cada obra candidata, registrar URL de catálogo, mirror utilizado, edição, credits, arquivo exato, SHA-256 e atribuição. Baixar somente texto simples; excluir imagens e elementos editoriais sem direitos identificados.

O OPUS declara CC-BY 4.0 para CAPES v1, mas também informa que não detém os direitos dos textos subjacentes. O pacote permanece bloqueado até verificar o escopo dessa licença, os direitos das fontes CAPES, PII, atribuição e o arquivo exato.

## Fontes para expansão do pré-treino — candidatas, ainda não liberadas

O checkpoint Gutenberg de 15.000 passos usou 12 obras em português, com 10 no treino, 1 na validação e 1 no teste; a maior parte do material é de Machado de Assis. O modelo-base tem aproximadamente 1,31 milhão de parâmetros. É uma base pequena e estilisticamente estreita.

Candidatos de domínio público para ampliar autoria e vocabulário (cada obra ainda precisa de arquivo exato, hash, texto limpo, revisão de créditos/imagens e registro de direitos):
- Project Gutenberg 69187 — *O Cortiço*, Aluísio Azevedo (1857–1913).
- Project Gutenberg 67724 e 67725 — *O Guarani*, volumes 1 e 2, José de Alencar (1829–1877); tratar os dois volumes como uma única obra/família.
- Project Gutenberg 67740 — *Iracema*, José de Alencar (1829–1877).
- Project Gutenberg 67594 — *A Intrusa*, Júlia Lopes de Almeida (1862–1934).
- Project Gutenberg 69239 — *Era uma vez...*, Júlia Lopes de Almeida (1862–1934).
- Project Gutenberg 74475 — *A Escrava Isaura*, Bernardo Guimarães (1825–1884).

Base de verificação: art. 41 da Lei 9.610/1998 prevê 70 anos contados de 1º de janeiro do ano seguinte ao falecimento; em obras indivisíveis de coautoria, o art. 42 considera a morte do último coautor sobrevivente. Project Gutenberg informa status nos EUA, não substitui a análise brasileira. Não incluir traduções ou ilustrações sem direitos próprios verificados. Preservar autoria, título e atribuição.

Candidatos de maior escala:
- OPUS CAPES v1 declara CC BY 4.0 e contém cerca de 39,1 milhões de tokens em português (83,8 MB XML bruto), mas OPUS declara não ser dono dos textos e tem política de retirada. É necessário validar a versão/pacote exato, a licença que cobre os documentos, terceiros, PII, deduplicação, hashes e atribuição antes de qualquer importação.
- Carolina tem 823 milhões de tokens e mais de 2 milhões de textos, mas licenças múltiplas por documento e cabeçalho CC BY-NC-SA 4.0. Somente registros individuais CC0/CC BY podem entrar na revisão.
- SciELO usa CC BY como padrão desde 2015; periódicos/documentos mais antigos podem conservar outras licenças. Conferir cada artigo.
- eduCAPES admite materiais CC BY-NC-SA ou menos restritivos e domínio público; excluir itens NC para qualquer plano de uso comercial.

Nenhuma dessas fontes está aprovada apenas por constar nesta lista. A fonte só entra em `corpus/fontes.json` depois da validação documental por item/pacote e registro oficial dos direitos.

## Gate antes de SFT

- Revisão humana real de cada resposta, com revisor e justificativa.
- Autorização de treinamento e registro de direitos no formato aceito pelo gate oficial.
- Auditoria de duplicatas exatas e semânticas, vazamento entre famílias, PII e segredos.
- Pré-voo de cobertura integral de respostas, janelas e truncamento zero.
- Divisão independente treino/validação/teste, agrupada por famílias de prompt, origem, autoria, tarefa e estrutura.
- SFT em novo checkpoint, sem sobrescrever o checkpoint-base.
- Benchmark reservado congelado e avaliação humana cega após o treino.

Passar neste validador significa apenas que a separação estrutural e a repetição exata foram controladas. Não significa que o conjunto esteja juridicamente autorizado, linguisticamente correto ou pronto para treinamento.
