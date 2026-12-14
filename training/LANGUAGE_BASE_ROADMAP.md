# HARUNEXA — plano de evolução da base de linguagem

**Atualizado:** 14/12/2026  
**Objetivo:** evoluir o modelo causal próprio com dados rastreáveis, medir a qualidade textual e só depois iniciar treinamento conversacional.

## Estado comprovado

- Smoke test sintético concluído anteriormente: comprova apenas o funcionamento do pipeline de treino.
- Piloto literário Machado de Assis concluído em uma primeira configuração: corpus reconstruído com 1.744 documentos, 13.757.074 caracteres e 2.374.758 palavras; 12 registros Gutenberg e 1.732 registros Wikisource; 443 grupos de obra; separação por obra em 1.583 treino, 89 validação e 72 teste.
- Esse piloto de referência foi treinado por 5.000 passos com Transformer causal de 2 camadas, largura 64, 2 cabeças, contexto 128 e tokenizer UTF-8 byte. Melhor perda de validação: 2,0897; perda média no teste: 2,0981; perplexidade por byte no teste: 8,1503.
- Direitos: a página do dataset declara CC0-1.0 e as fontes subjacentes são apresentadas como domínio público. A revisão humana independente continua pendente; esse piloto não é uma aprovação jurídica para uso comercial nem distribuição de pesos.

## Fase 1 — consolidar e avaliar o modelo literário

1. Preservar o SHA-256 do corpus e do checkpoint, a versão do catálogo Wikisource, os URLs originais, os grupos de obras e os manifestos.
2. Treinar a configuração ampliada em execução separada e registrar a configuração que realmente foi salva no melhor checkpoint, não apenas os parâmetros solicitados à linha de comando.
3. Avaliar o teste somente depois do treino, sem selecionar hiperparâmetros pelo conjunto de teste.
4. Gerar amostras reproduzíveis com prompts de continuação em português, registrar o seed e revisar manualmente coerência, gramática, continuidade, repetição e contaminação/cópia de trechos.
5. Comparar amostras e métricas com a configuração de referência. Não aprovar um aumento de modelo se a validação/teste piorar ou a geração colapsar.

**Critério de saída:** checkpoint, proveniência, métricas em obras não vistas e amostras qualitativas arquivados; limitações explicitadas.

## Fase 2 — melhorar representação e contexto

1. Comparar o tokenizer UTF-8 byte atual com uma implementação BPE rápida e reproduzível em português.
2. Medir taxa de compressão em tokens, tempo de treinamento, tamanho do vocabulário, perda de validação e qualidade da geração. Treinar o tokenizer somente com o split de treino.
3. Aumentar o contexto gradualmente (por exemplo, 256 e depois 512 tokens) e medir custo de memória/tempo; não aumentar vários fatores ao mesmo tempo.
4. Fazer uma matriz de experimentos com seeds e orçamento fixos para distinguir ganhos reais de variação aleatória.
5. Manter o checkpoint byte-level como baseline reproduzível.

**Critério de saída:** tokenizer/contexto alternativos vencem o baseline em métricas e inspeção de amostras, sem vazamento entre splits.

## Fase 3 — escalar o pré-treinamento

- Só após as fases anteriores, aumentar passos/épocas e capacidade do Transformer de forma medida.
- Adicionar scheduler de learning rate, warmup, checkpoint “best” e “last”, clipping, métricas por intervalo e parada segura.
- Registrar tokens efetivamente processados, duração, uso de CPU/GPU, hash do corpus, hash dos arquivos de treino/validação/teste e configuração completa.
- Separar validação e teste por obra; nunca dividir capítulos da mesma obra entre splits.

**Critério de saída:** ganhos consistentes em mais de um seed e sem divergência/overfitting.

## Fase 4 — capacidade conversacional própria

Pré-treinamento literário não ensina automaticamente o modelo a obedecer instruções, dialogar, usar ferramentas ou responder fatos. Essa fase será um treino distinto:

1. Criar um corpus de instruções e respostas em português com conteúdo original ou licença comprovada para o uso pretendido.
2. Registrar proveniência, direitos e política de privacidade por documento.
3. Fazer supervised fine-tuning em pares de instrução/resposta, preservando uma divisão independente para avaliação.
4. Medir seguimento de instruções, respostas úteis, consistência de turnos, recusa segura, factualidade e alucinações.
5. Integrar busca/RAG, memória e ferramentas como módulos separados, com avaliações próprias; não atribuir a esses módulos capacidades que o modelo não demonstrou.

**Critério de saída:** avaliação conversacional consistente e reproduzível. Só então considerar disponibilizar um assistente de uso geral.

## Regra de integridade

- Smoke test, piloto literário, pré-treinamento geral e ajuste conversacional são etapas diferentes.
- Perplexidade baixa ou texto com aparência literária não demonstram raciocínio, conhecimento factual amplo ou seguimento de instruções.
- Não mudar estados de direitos para aprovado sem revisão humana e evidência suficiente.
- Não publicar pesos derivados para uso comercial enquanto as condições de direitos relevantes não estiverem resolvidas.
