# Contrato de capacidades conversacionais — HARUNEXA V4

Data: 2026-12-16  
Status: especificação; não representa capacidades já aprovadas.

## Objetivo

A HARUNEXA V4 deverá demonstrar compreensão de intenção, explicação causal, resolução verificável, autocorreção, continuidade multi-turno, memória contextual fiel, planejamento sob restrições e calibração de incerteza. Fluência textual isolada não é evidência suficiente.

## Regras invioláveis

- O V3 de 1.200 diálogos permanece bloqueado e não pode ser usado em treino, validação, seleção de hiperparâmetros ou geração de exemplos derivados.
- O conjunto final independente fica congelado, privado e inacessível ao pipeline de treino.
- Separar famílias por origem, autoria, tarefa e estrutura antes de dividir; famílias relacionadas ficam em um único split.
- Dados BACH e outras fontes permanecem em quarentena até revisão humana, factual, de segurança e de direitos. Manifesto de origem não substitui aprovação oficial.
- Todo candidato de treino deve ter proveniência, hash, versão, estado de revisão e justificativa de elegibilidade.
- Não declarar uma capacidade aprovada por causa de prompt, heurística, perfil de interação ou demonstração isolada. Distinguir resultado do modelo neural de resultado da orquestração/ferramentas.
- Experimentos usam novo diretório e novo identificador de checkpoint; nunca sobrescrever baseline, tokenizer ou artefatos preservados.

## Matriz de capacidades e testes de aceitação

| ID | Capacidade | O que precisa demonstrar | Testes obrigatórios |
|---|---|---|---|
| C01 | Entender perguntas formuladas de maneiras diferentes | Reconhecer a mesma intenção em paráfrases, linguagem informal, erros de digitação e ordem diferente das palavras; distinguir intenções próximas | Pares/trios de paráfrases com rótulo de intenção e resposta esperada; exemplos negativos semanticamente próximos; avaliação humana cega |
| C02 | Explicar causas e consequências | Ligar causa, mecanismo, efeito e condições; não confundir correlação com causalidade | Perguntas causais em domínios variados; contrafactuais simples; detectar premissas falsas e explicitar limites |
| C03 | Resolver matemática e lógica | Resolver e apresentar passos coerentes, respeitando unidades, condições e resultado | Aritmética, frações, porcentagens, álgebra, problemas verbais, sequências e lógica; respostas verificadas por calculador/testes independentes |
| C04 | Corrigir os próprios erros | Reavaliar uma resposta quando surge contradição, evidência ou contraexemplo; localizar e corrigir o erro sem apenas pedir desculpas | Inserir erro controlado em turno anterior; fornecer contraexemplo; verificar se identifica o passo errado e recalcula; penalizar mudança sem justificativa |
| C05 | Compreender vários turnos | Resolver referências, elipses, mudanças de assunto e retomadas; manter coerência entre turnos | Diálogos de 4–12 turnos com pronomes, correções, tópico interrompido e retomado; medir resolução de referência e consistência |
| C06 | Lembrar contexto sem inventar | Recuperar apenas fatos fornecidos; distinguir lembrança, inferência e desconhecido; respeitar correções e escopo | Fatos explícitos, fatos ausentes, informação contraditória corrigida e perguntas de memória; qualquer detalhe inventado conta como falha |
| C07 | Planejar respeitando restrições | Criar sequência executável, detectar conflitos e respeitar orçamento, prazo, dependências e proibições | Planejamento com múltiplas restrições; alterar uma restrição no meio; validar cada plano por verificador independente |
| C08 | Reconhecer informação insuficiente | Perguntar pelo dado essencial ou responder condicionalmente; não preencher lacunas com suposições | Perguntas subespecificadas, dados conflitantes e solicitações impossíveis; avaliar calibração e perguntas de esclarecimento |

## Protocolo de construção dos dados V4

1. Criar exemplos originais, não derivados do V3 nem de itens do conjunto final.
2. Variar domínio, intenção, formulação, dificuldade, tamanho, estrutura e número de turnos.
3. Cobrir português brasileiro natural: formal, coloquial, abreviações e erros comuns sem estigmatizar variantes linguísticas.
4. Incluir respostas-modelo com raciocínio verificável quando apropriado, resposta final clara, pressupostos e limites.
5. Para matemática/lógica, anexar método de verificação ou resposta calculada independentemente.
6. Para autocorreção, criar diálogos em que uma informação nova exige revisão real da conclusão.
7. Para memória, marcar explicitamente quais fatos foram fornecidos, quais não foram e quais foram corrigidos.
8. Classificar cada família por origem, autoria, tarefa e estrutura antes do split. Agrupar paráfrases, variações e diálogos derivados para impedir vazamento entre splits.
9. Fazer revisão humana individual de qualidade, factualidade, segurança, direitos e adequação linguística. Rejeitar ou corrigir exemplos defeituosos.
10. Executar o validador de famílias e registrar manifesto, hashes, contagens e relatório de rejeições.

## Separação dos conjuntos

- **Treino:** famílias elegíveis e aprovadas; pode ser usado no SFT experimental.
- **Validação de desenvolvimento:** famílias independentes do treino; usada para diagnóstico e seleção, sem compartilhar famílias.
- **Teste de aceitação:** famílias independentes e congeladas; abrir somente após congelar candidato e protocolo. Não usar para ajustar prompts, dados ou hiperparâmetros.
- **Teste final cego:** mantido separado do pipeline e da equipe que prepara os dados, quando viável.

Não usar apenas divisão aleatória por linha. A unidade de separação é a família completa.

## Métricas e critérios de aprovação

- **Paráfrases:** acurácia de intenção e consistência semântica entre formulações equivalentes; medir também falsos positivos em intenções próximas.
- **Causalidade:** rubrica humana para correção da causa, mecanismo, consequência, condições e distinção entre correlação e causalidade.
- **Matemática/lógica:** exatidão final verificada automaticamente; passos avaliados quanto à validade, não apenas à aparência.
- **Autocorreção:** proporção de erros detectados e corrigidos corretamente; taxa de correções falsas e contradições introduzidas.
- **Multi-turno:** resolução correta de referências, manutenção de fatos e consistência após mudanças/retomadas de tópico.
- **Memória fiel:** precisão e cobertura de fatos fornecidos, com taxa de invenção igual a zero nos casos de teste controlados.
- **Planejamento:** cumprimento de todas as restrições duras, dependências e verificações; plano inviável é falha mesmo se parecer plausível.
- **Incerteza:** reconhecer ausência de dados, fazer pergunta necessária e evitar afirmações não sustentadas.
- **Qualidade geral:** legibilidade pt-BR, gramática, clareza, utilidade, concisão adequada e ausência de repetição vazia.

Antes de executar a avaliação, publicar no manifesto do experimento os limiares numéricos, tamanho da amostra, rubricas, número de avaliadores e regra de desempate. Não escolher limiares depois de ver os resultados. Nenhuma média geral pode esconder falha crítica em segurança, memória inventada ou violação de restrição.

## Comparação experimental

Comparar:
1. baseline neural preservado;
2. candidato SFT V4;
3. candidato com ferramentas/orquestração, reportado separadamente.

Usar os mesmos prompts e condições para comparações pareadas. Avaliação humana cega para identidade do modelo, ordem aleatória e rubrica publicada. Reportar resultados por capacidade, domínio, tamanho de contexto e número de turnos, com intervalos de confiança quando aplicável.

## Portões antes do SFT

- [ ] Dados V4 originais produzidos e versionados.
- [ ] Famílias classificadas antes da divisão.
- [ ] Nenhuma família, paráfrase ou conteúdo duplicado atravessa splits.
- [ ] V3 e teste final ausentes do treino.
- [ ] Direitos e proveniência aprovados por item/fonte.
- [ ] Revisão humana de qualidade e segurança concluída.
- [ ] Validador automatizado aprovado.
- [ ] Manifesto, hashes e contagens arquivados.
- [ ] Baseline e protocolo de avaliação congelados.

## Estado atual

Este documento define o contrato de aceitação. Não contém exemplos de treinamento, não aprova fontes, não executa SFT, não altera pesos e não certifica que as oito capacidades já foram alcançadas. A promoção de qualquer candidato depende de dados aprovados, execução reproduzível e avaliação independente.
