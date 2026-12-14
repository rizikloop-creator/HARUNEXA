# HARUNEXA — avaliação humana da geração literária

## Objetivo

Avaliar se um checkpoint produz português legível e coerente antes de qualquer ajuste conversacional. Métricas de perda/perplexidade não substituem esta avaliação.

## Procedimento

1. Avaliar cada amostra sem olhar para o nome do checkpoint, quando houver mais de uma versão.
2. Preservar prompt, texto integral, seed, parâmetros de geração e hash do checkpoint.
3. Não corrigir nem completar o texto gerado.
4. Pontuar cada dimensão de 1 a 5. Usar N/A quando o trecho não permitir avaliar.
5. Registrar exemplos concretos que justifiquem notas 1, 2 ou 5.

## Escala comum

- **1 — Inaceitável:** falhas graves e frequentes.
- **2 — Fraco:** compreensível apenas em partes; problemas recorrentes.
- **3 — Parcial:** compreensível, mas irregular.
- **4 — Bom:** poucos problemas; leitura natural na maior parte.
- **5 — Muito bom:** consistente e natural no trecho avaliado.

## Dimensões

| Dimensão | O que observar |
|---|---|
| Ortografia e acentuação | Palavras deformadas, acentos, pontuação e capitalização |
| Gramática e concordância | Flexão verbal/nominal, regência e estrutura das frases |
| Coerência local | Relação lógica entre frases e continuidade do assunto |
| Coesão e continuidade | Referentes claros, transições e ausência de saltos sem motivo |
| Naturalidade em português | Construções idiomáticas, fluidez e ausência de tradução literal |
| Repetição e degeneração | Loops, frases duplicadas, palavras repetidas e colapso |
| Fidelidade ao prompt | Continuação compatível com o início fornecido, sem exigir resposta factual |

Não pontuar factualidade histórica ou conhecimento externo neste teste literário; isso exige um benchmark separado com fontes verificadas.

## Critério provisório para avançar

Não iniciar ajuste conversacional apenas porque a perda caiu. Exigir:
- nenhuma amostra com texto ilegível ou colapso de repetição;
- média >= 4 em ortografia/gramática, coerência local e naturalidade;
- média >= 3,5 nas demais dimensões aplicáveis;
- revisão humana de todas as amostras do conjunto e registro de divergências;
- comparação com o checkpoint anterior usando os mesmos prompts e parâmetros;
- avaliação em obras inteiras reservadas, sem vazamento de trechos da mesma obra entre treino e teste.

Estes limiares são um gate interno de engenharia, não uma certificação científica nem prova de capacidade conversacional.

## Registro por amostra

Copiar o modelo de `generation_review_template.json`, preencher as notas e observações, e manter o hash do checkpoint. Se a amostra for ruim, registrar o trecho exato e a categoria do erro. Não reescrever o texto para fazê-lo parecer melhor.
