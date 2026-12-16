# Diagnóstico do candidato BPE-2048 e próxima evolução — 16/12/2026

## Decisão

O candidato Gutenberg BPE-2048 de 15.000 passos é um artefato experimental válido para pesquisa de modelagem de linguagem, mas **não está aprovado para conversação, publicação ou implantação**. Preservar pesos, tokenizer, métricas e manifesto. Não continuar treinamento a partir dele até fechar um novo desenho de dados e uma avaliação independente.

## Evidências verificadas

Execução: GitHub Actions run [49656358483](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49656358483), branch `train/gutenberg-bpe2048-authorized-2026-12-15`.

- 15.000 passos, CPU, aproximadamente 818 segundos.
- Arquitetura RoPE + RMSNorm + SwiGLU, 4 camadas, 4 cabeças, largura 128, contexto 220.
- 1.311.872 parâmetros; tokenizer fast-byte-BPE, vocabulário 2.048.
- Corpus autorizado do experimento: 10 obras de treino, 1 de validação e 1 de teste; 1.969 janelas de treino, 162 de validação e 159 de teste.
- 3.397.461 caracteres no treino, 290.378 na validação e 278.746 no teste.
- Melhor loss de validação: 3,9050548434.
- Bits por byte: validação 1,963138; teste reservado 2,049576.
- Checkpoint SHA-256: `f641a68aa1bd1ca8c7d6b74b07e90771e8e1deb19057188b5485696b80e53d25`.
- Tokenizer SHA-256: `42cb1a8afbda12079d2006d6d0969b96a1e6a657d87cb404ae81d991728ac5d5`.
- Artefato Actions ID: `16936215642`; digest ZIP SHA-256: `28ecfb7bc2a64d098f259f92e7aebdaea6f55419ce18b5cb0208492909d72209`.

Os resultados de bits por byte mostram ajuste estatístico ao texto reservado. Não medem seguimento de instruções, raciocínio, factualidade ou qualidade conversacional.

## Falha observada na geração

O benchmark `ptbr_capabilities_v2` gerou 30/30 respostas com o template de chat compartilhado e limite de 160 tokens. Todas as 30 respostas estão sem pontuação humana (`manual_score=null`). Na inspeção preliminar das 30 saídas arquivadas, o modelo reproduz fragmentos de diálogo literário arcaico, nomes de personagens e padrões do corpus, em vez de responder às tarefas de português, matemática, instrução, factualidade e qualidade.

A avaliação é um sinal claro de reprovação funcional, mas ainda não é uma avaliação humana independente. Não preencher notas humanas automaticamente.

## Diagnóstico técnico provável (ainda a confirmar)

1. O pré-treinamento é predominantemente texto literário contínuo. O benchmark é instrução conversacional. Sem uma etapa de adaptação supervisionada de boa qualidade, é esperado que o modelo continue a amostrar o estilo e a distribuição do corpus.
2. O modelo tem cerca de 1,31 milhão de parâmetros. É um baseline pequeno, útil para testar arquitetura e pipeline, não uma escala que sustente expectativas de assistente geral.
3. O contexto de 220 tokens limita tarefas e continuidade mais longas; aumentar contexto sozinho não corrige a ausência de aprendizagem de instruções.
4. O tokenizer BPE-2048 reduz a representação em relação ao byte fallback, mas não resolve sozinho a capacidade semântica.
5. O benchmark atual não deve ser reutilizado para treino, seleção de hiperparâmetros ou criação de respostas-alvo.

## Próxima sequência segura

1. Manter o candidato BPE-2048/15k, o tokenizer e todos os checkpoints anteriores imutáveis.
2. Manter o lote V3 de 1.200 diálogos bloqueado e fora de treino/validação independente, conforme a decisão do projeto. Não reexecutar o gerador V3 nem derivar novas amostras por simples variação de templates.
3. Construir um novo lote independente de instruções pt-BR (V4), com autoria original e exemplos substantivamente diferentes: tarefas, raciocínio, domínio, extensão, estrutura, turnos e contextos variados. Registrar origem, autor/família, tarefa, estrutura, IDs e hashes.
4. Agrupar por família de origem/autoria/tarefa/estrutura antes da divisão; impedir que paráfrases, variantes ou exemplos relacionados atravessem treino, validação e teste.
5. Manter o benchmark congelado e separado. Criar uma validação independente, com autoria e famílias distintas das do treino; manter o teste final intocado.
6. Revisar cada resposta quanto a factualidade, raciocínio, naturalidade pt-BR, completude, segurança, instrução e ausência de cópia. A autorização de autoria sintética não substitui a revisão de qualidade. Só registros efetivamente revisados podem receber `review_status=approved`.
7. Executar auditoria de diversidade, duplicatas, PII, cobertura de respostas e truncamento; exigir zero perda de conteúdo.
8. Fazer pré-voo com o gate de direitos, gerar manifesto e hashes, e então executar um SFT experimental em novo caminho de saída, sem sobrescrever a base.
9. Comparar base e SFT com o mesmo benchmark congelado, mesmo formato de prompt e parâmetros. Fazer pontuação humana cega antes de qualquer decisão de promoção.
10. Só depois avaliar um experimento de contexto maior (220 vs. 512) em cópias separadas, com dados, seed, passos e orçamento controlados. Não atribuir ganhos ao contexto sem comparação pareada.

## Critérios de promoção

- Nenhuma amostra do benchmark entra no treino.
- Nenhum grupo/família correlacionado cruza splits.
- Zero truncamentos silenciosos e cobertura exata de todas as respostas-alvo.
- Manifesto e permissões validados pelo gate oficial.
- Comparação base/SFT reproduzível por hashes.
- Avaliação humana independente demonstra melhora em legibilidade, fidelidade, gramática, coerência, raciocínio e continuidade, sem regressões críticas.
- Checkpoint experimental permanece privado até aprovação explícita de qualidade e direitos.

## Não fazer

- Não treinar sobre V3 bloqueado.
- Não usar os antigos BPE-1024/15k ou BPE-2048/15k como se fossem pesos da arquitetura RoPE/RMSNorm atual.
- Não iniciar mais 15k passos no mesmo corpus como substituto para dados de instrução de qualidade.
- Não aumentar contexto, vocabulário ou parâmetros e presumir que isso, isoladamente, tornou o modelo mais inteligente.
- Não habilitar geração pública nem trocar o checkpoint servido.
