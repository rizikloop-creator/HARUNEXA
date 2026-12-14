# HARUNEXA — plano de evolução da base de linguagem

**Atualizado:** 14/12/2026  
**Objetivo:** melhorar a qualidade linguística comprovada do modelo causal próprio antes de ampliar vocabulário, contexto ou orçamento de treinamento.

## Estado comprovado

- O piloto literário usa 1.744 documentos, 13.757.074 caracteres e 2.374.758 palavras de Machado de Assis; 443 grupos de obra; divisão por obra em 1.583 treino, 89 validação e 72 teste.
- O experimento BPE-1024, 15.000 passos, contexto 256, 4 camadas, largura 128: bits por byte 1,8907; perplexidade por token 26,0865; checkpoint SHA-256 `a7633f4e78db071cf0531d785339ddab3cd7005f2b3f6ad3b4ae7c3dfcd9d356`.
- O experimento BPE-2048, 15.000 passos, contexto 220, mesma arquitetura e corpus: bits por byte 1,8507; perplexidade por token 41,5291; checkpoint SHA-256 `3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35`.
- A perplexidade por token não deve eleger o vencedor entre tokenizadores diferentes. BPE-2048 teve vantagem modesta de aproximadamente 2,1% em bits por byte, mas isso não provou melhor escrita.
- As amostras de geração já examinadas nos dois checkpoints ainda apresentam palavras deformadas, pseudo-palavras e continuidades incoerentes. A avaliação qualitativa humana formal continua pendente; o conjunto inicial tinha apenas três amostras.
- O importador do corpus normaliza quebras de linha e remove espaços periféricos, mas preserva a ortografia histórica e o conteúdo original. O conjunto é literatura de Machado de Assis, não um corpus representativo de conversação contemporânea em português brasileiro.
- Direitos do dataset: o publicador declara CC0-1.0 e identifica as obras como domínio público, mas a revisão humana independente permanece pendente. Não há autorização comercial ou de distribuição de pesos comprovada por este piloto.

## Fase imediata — medir qualidade linguística antes de novo treinamento

O próximo teste é exclusivamente de avaliação e geração; não retreina nem altera os dois checkpoints.

1. Reutilizar os checkpoints existentes BPE-1024 e BPE-2048.
2. Selecionar 20 prompts de 20 obras distintas do conjunto de teste reservado; usar os mesmos prompts e seeds nos dois candidatos.
3. Comparar três condições de amostragem: conservadora (temperatura 0,65; top-k 20), referência (0,8; top-k 50) e exploratória (0,95; top-k 80).
4. Ajustar o máximo de tokens de saída para aproximar o orçamento em bytes entre os tokenizadores. Isso é uma aproximação, não equivalência exata.
5. Gerar pacotes pareados com ordem A/B aleatória e chave de identificação separada.
6. Revisar, sem corrigir os textos, ortografia, gramática, coerência local, coesão, naturalidade, repetição/degeneração e fidelidade ao prompt. Registrar preferência A/B/empate e erros críticos.

**Critério de saída:** revisão humana preenchida para as 20 duplas em cada condição. Estatísticas automáticas servem apenas como sinais auxiliares; não aprovam português natural.

## Como decidir após a revisão

- Se a configuração conservadora reduzir erros de repetição sem destruir coerência, ajustar a amostragem do gerador; isso melhora a apresentação, não os conhecimentos internos do modelo.
- Se nenhuma condição produzir texto aceitável, não mascarar o problema com parâmetros de geração. Auditar a qualidade linguística do corpus e as limitações de capacidade/contexto do modelo.
- Separar explicitamente erros de ortografia histórica, erros linguísticos, artefatos de extração e falhas próprias do modelo. Não modernizar automaticamente textos históricos, pois isso pode alterar a fonte.
- Não iniciar outro treino de 15k/30k passos nem ampliar vocabulário até existir uma hipótese linguística verificável e um benchmark capaz de medir seu efeito.

## Fase seguinte — adequar os dados ao português brasileiro pretendido

A continuação literária de Machado é útil para estudar modelagem de linguagem histórica, mas não basta para formar um assistente geral em português brasileiro atual.

1. Construir uma lista de fontes contemporâneas de português brasileiro e verificar licença, titularidade, termos de uso, privacidade e proveniência documento a documento.
2. Não misturar automaticamente dados literários históricos, legislação, conteúdo web e diálogos. Cada domínio precisa de política e avaliação próprias.
3. Só incluir materiais aprovados para o uso pretendido; manter os itens pendentes em HOLD.
4. Criar divisões independentes por documento/obra e um benchmark humano de português brasileiro atual, com textos e tarefas reservados.
5. Auditar ortografia, gramática, pontuação, duplicação, ruído de OCR/HTML, caracteres inválidos e distribuição de tamanho. Triagens automáticas nunca substituem a revisão humana.

**Critério de saída:** corpus linguístico com proveniência e direitos documentados, amostras humanas aprovadas e conjunto de teste independente.

## Fase posterior — treinamento e capacidade conversacional própria

Pré-treinamento literário não ensina automaticamente a obedecer instruções, dialogar, usar ferramentas ou responder fatos. Depois de resolver a qualidade e os direitos dos dados:

1. Fazer primeiro um experimento pequeno e controlado de adaptação linguística em dados autorizados, preservando o checkpoint original.
2. Comparar antes/depois nos mesmos testes linguísticos, incluindo regressões em continuação literária.
3. Só depois criar um corpus separado de instruções e respostas em português, com conteúdo original ou licença comprovada, para supervised fine-tuning.
4. Avaliar seguimento de instruções, consistência de turnos, utilidade, factualidade, calibração e segurança em benchmarks independentes.
5. Integrar busca/RAG, memória e ferramentas como módulos separados, com avaliações próprias.

## Regras de integridade

- Não confundir redução de loss, compressão do tokenizer, naturalidade literária e capacidade conversacional.
- Não comparar perplexidade por token entre tokenizadores diferentes como se fosse a mesma escala.
- Não declarar revisão humana concluída sem registros preenchidos.
- Não aprovar direitos sem evidência suficiente nem incluir em treinamento documentos em HOLD.
- Preservar os checkpoints e suas proveniências; novos experimentos devem ser versionados e reproduzíveis.


## Achado linguístico de 14/12/2026 — prioridade atual

A auditoria do corpus identificou 104 ocorrências de controles C1 em 64 documentos (62 no treino e 2 na validação): U+0092, U+0093, U+0094, U+0096 e U+0097. Esses valores são compatíveis com aspas e travessões Windows-1252 decodificados incorretamente. A página de origem [Quincas Borba/CXXXVIII no Wikisource](https://pt.wikisource.org/wiki/Quincas_Borba/CXXXVIII) mostra pontuação corrompida na própria transcrição; portanto, pelo menos parte do problema é upstream, não introduzido pelo importador. A tabela de mapeamento Unicode está documentada em https://static-scripts.sil.org/cms/sites/nrsi/download/unicodeword/unicodeissuesinword97-2000.pdf#page=8.

O relatório detalhado está em `training/LINGUISTIC_CORPUS_FINDINGS_2026-12-14.md`. A auditoria completa encontrou 0 vazamentos de IDs e 0 duplicatas exatas entre splits. Os 402 documentos sinalizados não são 402 erros: há sobreposição entre categorias e o limite de 1.000 caracteres é um filtro de inspeção, não uma reprovação automática.

**Próximo passo obrigatório:** revisar as 64 ocorrências C1 contra as fontes originais; construir um corpus derivado experimental que mantenha o original, o hash, o índice e cada transformação; corrigir apenas pontuação confirmada; manter qualquer caso duvidoso em HOLD. Só após validação humana comparar a versão derivada com o corpus original. Não modernizar grafia histórica e não retreinar ainda.


**Ressalva de direitos adicional:** a página primária do Wikisource consultada declara CC BY-SA 4.0 para a transcrição, enquanto o manifesto importado registra CC0-1.0 declarado pelo agregador. A obra subjacente pode ser de domínio público, mas isso não resolve por si só a licença das contribuições/transcrição. Manter `PENDING_INDEPENDENT_HUMAN_REVIEW`; reconciliar licença do agregador e licença visível em cada fonte original antes de treinamento posterior ou distribuição. Achado detalhado em `training/LINGUISTIC_CORPUS_FINDINGS_2026-12-14.md`.


## Atualização da revisão C1 — 14/12/2026

A auditoria original identificou 104 ocorrências C1 em 64 documentos (62 no treino e 2 na validação). O exportador seguro recuperou os offsets e contextos curtos, validando novamente o SHA-256 da base fixada. A transcrição pública foi conferida nos 64 registros; a comparação com fac-símiles avançou para **21 documentos e 40 ocorrências** em *Esaú e Jacó*, *Memórias Póstumas de Brás Cubas* e *Quincas Borba*. Um caso de *Esaú e Jacó* permanece em HOLD por contexto ambíguo. Restam **42 documentos / 63 ocorrências** sem conferência visual. As 40 correspondências assistidas ainda aguardam segunda revisão humana.

A comparação visual mostra guillemets (« ») onde a camada textual usa U+0093/U+0094. Portanto, nenhuma substituição genérica Windows-1252 será aplicada. O relatório atualizado está em [C1_SOURCE_REVIEW_2026-12-14.md](C1_SOURCE_REVIEW_2026-12-14.md). A fila detalhada local inclui documento, offset, código, contexto, URL e estado de revisão.

**Estado operacional:** nenhum texto original foi modificado, nenhuma correção foi aplicada, nenhum checkpoint foi alterado e nenhum treinamento ou teste A/B foi repetido. Os 64 registros continuam com direitos em `PENDING_INDEPENDENT_HUMAN_REVIEW`. A próxima ação é terminar a comparação visual dos 63 casos restantes, resolver o HOLD e obter segunda revisão das correspondências assistidas. Somente depois criar um corpus derivado, com patches locais por offset e manifesto, preservando o original e os hashes. Não retreinar enquanto os direitos e a validação do derivado não forem aprovados.
