# HARUNEXA — achados da auditoria linguística do corpus Machado

**Data:** 14/12/2026  
**Workflow:** [auditoria reproduzível](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49374849864)  
**Decisão:** revisão documental dirigida; nenhum texto foi corrigido, removido ou retreinado nesta etapa.

## Resultado geral

A auditoria foi executada sobre os mesmos arquivos preparados para o piloto literário:

- 1.744 documentos: 1.583 treino, 89 validação e 72 teste.
- 402 documentos receberam pelo menos um sinal heurístico de revisão.
- Zero vazamento de IDs de documentos entre divisões.
- Zero duplicatas exatas normalizadas entre treino, validação e teste.
- Metadados de idioma de todos os registros: `pt`, não `pt-BR`.
- O relatório não exporta o texto integral; guarda IDs, títulos, URLs, métricas e flags para revisão.

## Sinais identificados

| Sinal | Treino | Validação | Teste |
|---|---:|---:|---:|
| Documentos abaixo de 1.000 caracteres | 284 | 9 | 7 |
| Documentos com controles C1 fora de espaços/quebras comuns | 62 | 2 | 0 |
| Tokens misturando letras e números | 30 | 4 | 2 |
| Frases heurísticas com mais de 45 palavras, acima do limite proporcional | 14 | 0 | 1 |
| Alta repetição de sequências de quatro palavras | 6 | 0 | 0 |
| Entidades HTML detectadas | 1 | 0 | 0 |

As categorias podem se sobrepor. O limite de 1.000 caracteres é apenas um filtro de inspeção: o importador aceita textos com pelo menos 200 caracteres, portanto um documento curto não é automaticamente inválido.

## Achado prioritário: pontuação corrompida

A contagem exata, excluindo tabulações e quebras de linha normais, encontrou:

- Treino: U+0092 (4), U+0093 (35), U+0094 (61), U+0096 (1), U+0097 (1).
- Validação: U+0092 (2).
- Teste: nenhum desses controles.
- Total: 104 ocorrências em 64 documentos.

Esses pontos de código são compatíveis com uma conversão incorreta de pontuação Windows-1252:
- U+0092 costuma corresponder a U+2019 (apóstrofo/aspas simples de fechamento).
- U+0093 costuma corresponder a U+201C (aspas duplas de abertura).
- U+0094 costuma corresponder a U+201D (aspas duplas de fechamento).
- U+0096 costuma corresponder a U+2013 (meia-risca).
- U+0097 costuma corresponder a U+2014 (travessão).

A correspondência de codificação está documentada em tabela pública de Unicode/Windows-1252: https://static-scripts.sil.org/cms/sites/nrsi/download/unicodeword/unicodeissuesinword97-2000.pdf#page=8

Há confirmação direta de que pelo menos um problema já aparece na transcrição publicada: em [Quincas Borba/CXXXVIII no Wikisource](https://pt.wikisource.org/wiki/Quincas_Borba/CXXXVIII), a transcrição apresenta caracteres de aspas corrompidos em passagens do capítulo. Isso torna provável que parte dos controles tenha origem na transcrição-fonte, e não no importador HARUNEXA.

**Limite da conclusão:** a correspondência Windows-1252 é forte, mas não autoriza substituir automaticamente todos os caracteres. Cada registro deve ser comparado com sua edição/página de origem. Pode haver ocorrências excepcionais ou contextos em que a inferência não seja correta.

## Ressalva adicional de direitos

A página consultada do Wikisource declara que o texto disponibilizado está sob **CC BY-SA 4.0**, enquanto o manifesto do dataset importado registra **CC0-1.0 declarado pelo publicador**. A obra subjacente pode estar em domínio público e a página também faz essa afirmação, mas a licença aplicada à transcrição/edição disponibilizada é uma evidência distinta que precisa ser reconciliada documento a documento. O importador atualmente registra como evidência de licença apenas o cartão do dataset, não a licença individual de cada página Wikisource.

**Decisão:** manter `PENDING_INDEPENDENT_HUMAN_REVIEW`; não declarar CC0 aprovado, não distribuir pesos e não avançar com uso comercial. Atualizar a política de proveniência para guardar a licença visível na fonte primária e a licença declarada pelo agregador separadamente.

Referência observada: https://pt.wikisource.org/wiki/Quincas_Borba/CXXXVIII (a página mostra a licença CC BY-SA 4.0 no rodapé, além da afirmação de domínio público para a obra subjacente).

## Decisões técnicas

1. Não alterar o corpus original nem os checkpoints existentes.
2. Criar um derivado experimental separado para revisão, preservando original, hash, posição e regra de transformação.
3. Aplicar mapeamento de pontuação apenas a ocorrências comprovadas por comparação com a fonte; manter casos não verificados em HOLD.
4. Fazer revisão humana das 64 ocorrências de controles C1 e amostras dos demais sinais.
5. Depois da revisão, comparar o derivado aprovado com a versão original no mesmo benchmark de geração e perda por byte.
6. Não confundir a correção de pontuação histórica com modernização ortográfica: grafia e vocabulário originais devem ser preservados.

## O que a auditoria não demonstra

- Não mede correção gramatical, naturalidade ou qualidade semântica.
- Não certifica que o corpus representa português brasileiro contemporâneo.
- Não aprova direitos, licenças nem distribuição dos checkpoints.
- Não prova que os 402 documentos sinalizados estejam errados.
- Não autoriza treinamento com registros ainda em revisão.

O resultado é uma triagem reproduzível e uma lista objetiva de revisão, não uma certificação automática do corpus.
