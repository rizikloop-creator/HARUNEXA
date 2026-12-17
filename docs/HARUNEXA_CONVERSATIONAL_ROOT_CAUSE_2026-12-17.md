# HARUNEXA — diagnóstico consolidado de qualidade conversacional
Data: 17/12/2026

## Decisão
**Nenhum checkpoint V3, V4, V5 ou V6 está aprovado para geração conversacional ou promoção.** As execuções já realizadas são evidência histórica; não repetir os mesmos treinos, divisões, prompts ou checkpoints. A geração pública permanece desativada.

## Linha de base preservada — não repetir
| Candidato | Execução | Resultado | Decisão |
|---|---|---|---|
| BPE-2048 pré-treino | 15.000 passos, checkpoint-base SHA-256 `165829c625946c446e42ad46f2fa9fa5c75ba7d8e49d3aea772dc2e88c802bae` | 30 tarefas geraram fragmentos literários, sem adequação conversacional | Base experimental; não é assistente |
| SFT V3 | 600 passos | Colapso em respostas curtas/repetitivas; não aprovado | Não repetir |
| SFT V4 | 1.000 passos, limite de respostas exatas repetidas | Treino terminou; qualidade conversacional falhou | Não repetir |
| SFT V5 | 800 passos, ponderação global de prefixos | 16 respostas distintas/30; média de 9 caracteres; participação de aberturas “Não” caiu apenas de 38,1% para 36,7% | Reprovado; não repetir |
| SFT V6 | 800 passos, balanceamento por categoria e prefixos | 12 respostas distintas/30; média 12,1 caracteres; mediana 4; 19 respostas exatamente “Não.” | Reprovado; não repetir |

Os três candidatos V4–V6 usaram o mesmo lote V3 e o mesmo checkpoint-base. Mais passos ou outro ajuste de prefixo no lote V3 não são a correção apropriada.

## Auditoria de dados V3
Arquivo auditado: `data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl`.

- Blob SHA-1 do Git: `750d5473696ba96d7d693ddd1bcbdeff9dcabb50`.
- 1.200 conversas e 3.600 turnos de assistente.
- 1.401 prompts normalizados únicos.
- 1.691 pares pergunta/resposta exatos únicos.
- 1.909 ocorrências de pares Q/A repetidos (aprox. 53% dos turnos).
- 920 respostas exatas únicas; 344 respostas tinham até 10 caracteres.
- Algumas perguntas de acompanhamento e respostas idênticas apareciam 100 vezes em uma categoria.
- Os 1.200 `group_id` eram distintos, mas isso não impedia o mesmo padrão de pergunta de atravessar divisões.
- As conversas completas eram diferentes; o problema central era a repetição de famílias Q/A e prompts entre conversas, não apenas duplicação integral de arquivos.

O V3 permanece bloqueado para reutilização no V4. O usuário confirmou revisão humana para aquele lote, mas isso não remove o bloqueio de reutilização nem aprova automaticamente outros conjuntos.

## O que foi verificado no código
- `prepare_examples` cria janelas completas, confirma que todos os IDs de resposta são reconstruídos sem perda/reordenação e adiciona EOS apenas na janela final.
- A máscara de loss ignora prefixo de prompt e calcula loss sobre os tokens de resposta; o padding dos rótulos usa `IGNORE_INDEX`.
- O formatador de chat é compartilhado entre SFT e serving. O formato é texto simples com rótulos de papel e prefixo aberto `HARUNEXA:`.
- O token EOS é 0 e a geração termina ao emitir EOS. Não foi demonstrado um defeito de EOS que explique sozinho as respostas curtas.
- O tokenizer byte-BPE usa fallback por bytes e decodificação UTF-8 estrita.
- Os testes existentes cobrem causalidade, RoPE, RMSNorm, KV-cache e comparação de geração com/sem cache.
- Nenhum bug confirmado de deslocamento/máscara de loss ou de UTF-8 foi encontrado que explique sozinho o colapso. Não alterar esses componentes sem um contraexemplo reproduzível.

## Limitações de capacidade e do pré-treino
O checkpoint-base tem aproximadamente 1.311.872 parâmetros, 4 camadas, 4 cabeças, largura 128, vocabulário 2.048 e contexto 220. É um protótipo neural pequeno, não um modelo conversacional de escala geral.

O lote Gutenberg que originou a base continha 12 obras: 10 no treino, 1 na validação e 1 no teste; o corpus estava concentrado em literatura clássica brasileira, especialmente Machado de Assis e Lima Barreto. O workflow usou batch 2 e bloco 220: 15.000 passos equivalem a, no máximo, aproximadamente 6,6 milhões de posições de token processadas. O corpus estreito e o tamanho do modelo tornam inadequado esperar capacidade geral, mesmo que a loss diminua.

A hipótese mais bem sustentada é a combinação de:
1. capacidade muito baixa para tarefas gerais;
2. pré-treino com cobertura temática e estilística insuficiente;
3. lote conversacional V3 com concentração excessiva em algumas famílias de prompts/respostas;
4. número pequeno de exemplos originais e diversidade substantiva insuficiente.

Isso não é corrigido simplesmente aumentando passos nem apenas mudando os pesos de prefixo.

## Fontes e direitos — estado atual
- O lote Gutenberg de 12 obras tem registro individual para aquela execução; isso não libera automaticamente novos títulos.
- As novas obras Gutenberg do arquivo `data/rights_reviews/v4_candidate_sources.json` são candidatas, não aprovadas. Cada item ainda exige arquivo e edição exatos, hash, atribuição e revisão de prefácios, imagens e créditos.
- OPUS CAPES declara CC-BY 4.0 para o pacote, mas informa não ser dono dos textos subjacentes. Permanece bloqueado até confirmação do escopo da licença, origem dos documentos, PII e atribuição.
- As 232 conversas BACH estão em quarentena: o manifesto atual marca `legal_reviewed=false`; os 30 candidatos extras permanecem `pending_human`. Nenhum deles pode entrar no treino ainda.
- Não usar respostas de outros modelos nem conteúdo gerado por ChatGPT/OpenAI para compor o SFT.

## Próximo experimento permitido
1. Construir um corpus de pré-treino maior e variado usando somente itens aprovados individualmente, com hashes, proveniência e atribuição.
2. Preparar um V4 conversacional novo, original e revisado por humanos, sem usar V3 ou importar automaticamente BACH.
3. Classificar origem, autoria, tarefa, estrutura e cada família de prompt antes da divisão.
4. Executar `training.validate_sft_families`: nenhuma família deve atravessar treino/validação/teste; cada família de prompt e cada par Q/A exato tem limite de frequência 5 por split por padrão.
5. Manter um teste final reservado e congelado.
6. Só então dimensionar a arquitetura e treinar um candidato novo em checkpoint separado.
7. Avaliar base e candidato em benchmark não usado no treino; fazer revisão humana cega e independente.
8. Implantar apenas se passar todos os gates, com hash imutável, health check, geração privada e rollback comprovado.

## Estado operacional
- PR #27 contém o contrato e validador V4 atualizado; CI passou em 17/12/2026.
- PRs de treinamento V3–V6 continuam experimentais e não aprovadas; não mergear nem promover pesos reprovados.
- Render continua na configuração anterior com geração pública desativada. Nenhum candidato SFT foi implantado.
- Nenhum novo treinamento foi iniciado após V6.
