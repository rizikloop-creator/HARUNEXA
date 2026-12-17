# Fluxo Qwen3 no iPhone e comparação com HARUNEXA

**Estado em 17/12/2026:** Qwen3-0.6B-Q8_0 foi instalado e executado no PocketPal AI em um iPhone 13, conforme capturas fornecidas pelo responsável. Isso comprova a execução local básica no aparelho; ainda não comprova uma integração automática com a HARUNEXA nem uma avaliação independente.

## 1. Modelo auxiliar confirmado no aparelho

- Aplicativo: PocketPal AI para iOS.
- Modelo: `Qwen3-0.6B-Q8_0.gguf`.
- Arquivo exibido pelo aplicativo: 639 MB.
- Uso: somente auxiliar de comparação; não substitui a HARUNEXA e não é fallback do site.
- O modelo já respondeu diretamente no aparelho. Nas capturas, o aplicativo exibiu velocidades aproximadas entre 17,67 e 22,98 tokens/s em respostas distintas. Esses números são medições mostradas pelo app em sessões exploratórias, não um benchmark controlado.
- Evidência qualitativa exploratória: acertou o problema aritmético das maçãs; produziu uma explicação geral de IA/ML parcialmente adequada; na explicação de Transformer introduziu afirmações tecnicamente erradas. A resposta extensa posterior foi interrompida quando o PocketPal indicou contexto em 100%. Portanto, não atribuir uma nota formal a esses exemplos.

Não apagar o modelo nem substituí-lo por outra quantização sem uma decisão explícita. Em relatórios, identificar exatamente Qwen3-0.6B-Q8_0; não confundir com Q4_0 ou Qwen3.5.

## 2. Comparação gratuita e manual no iPhone

A comparação manual é o caminho inicial sem comprar recursos adicionais e sem depender de APIs externas.

1. Usar um conjunto de prompts de validação que não seja o teste final reservado.
2. Abrir uma conversa nova no PocketPal para cada tarefa, para que o histórico dos testes anteriores não influencie a resposta.
3. Enviar exatamente o mesmo texto do prompt ao Qwen e ao endpoint privado de avaliação HARUNEXA. Não usar o endpoint público de geração enquanto `generation_enabled=false`.
4. Registrar o nome completo e a quantização do modelo, o prompt, a data, os parâmetros de geração e se a resposta terminou sem truncamento.
5. Configurar, quando a interface permitir, os mesmos limites: máximo de tokens, temperatura, top-k, top-p e penalidade de repetição. Se algum parâmetro não puder ser igualado e verificado nos dois lados, marcar a rodada como **exploratória / parâmetros não equivalentes**, não como comparação controlada.
6. Não transportar o histórico de uma conversa de um modelo para o outro. Cada tarefa deve começar com o mesmo prompt isolado.
7. Separar respostas A/B da chave que identifica os modelos. O avaliador humano não deve saber qual resposta veio de qual modelo.
8. Avaliar precisão, cumprimento da instrução, legibilidade pt-BR, completude, coerência, honestidade sobre incerteza, repetições e erros críticos. Resposta truncada é marcada como truncada; não deve ser tratada como resposta completa.
9. Guardar os resultados em um local privado e versionar somente os relatórios agregados que não exponham prompts privados, dados pessoais ou chaves de identidade.

**Limite atual:** as capturas confirmam a execução do Qwen no PocketPal, mas a comparação com HARUNEXA ainda não foi executada. O serviço público da HARUNEXA permanece bloqueado para geração; a comparação formal exige um endpoint privado de avaliação autenticado e um conjunto de validação apropriado.

## 3. API local do PocketPal: opção, não requisito

A documentação oficial do PocketPal descreve um servidor HTTP local compatível com OpenAI, com `GET /v1/models` e `POST /v1/chat/completions`. Na distribuição App Store, o servidor local é um recurso do PocketPal Plus. Não é necessário comprá-lo para manter o modelo instalado e conversar offline.

Há duas limitações específicas para o iPhone:
- O iOS pausa o servidor alguns segundos depois que o PocketPal sai da tela.
- A documentação informa que um site HTTPS aberto no Safari no iPhone não consegue chamar esse endpoint local por bloqueio de conteúdo misto.

Por isso, não assumir que o site HARUNEXA no Safari pode chamar o PocketPal em segundo plano. Não pedir ao responsável para comprar PocketPal Plus como pré-requisito. Não ativar acesso a outros dispositivos nem permitir que websites usem o servidor apenas para contornar a limitação; isso amplia a superfície de acesso ao modelo.

Referência técnica oficial: https://github.com/a-ghorbani/pocketpal-ai/blob/main/docs/local-api-server.md

## 4. Modo automatizado em computador/servidor próprio

O runner `scripts/run_qwen3_local.sh` e `scripts/compare_local_models.py` continuam sendo uma opção separada para um computador ou servidor próprio com recursos suficientes. O runner atual baixa a variante Q4_0 pelo llama.cpp; essa variante não é o mesmo arquivo Q8_0 instalado no iPhone. Todo relatório deve declarar quantização e runtime exatos.

O comparador automatizado envia o mesmo prompt e limites de geração aos dois endpoints. O template/tokenizador interno de cada modelo continua diferente; portanto, equivalência de prompt e de parâmetros não significa equivalência de tokenização ou arquitetura.

## 5. Proibições de segurança e dados

- Não enviar respostas de referência nem critérios de correção aos modelos durante a geração.
- Não usar o conjunto de teste final para ajustar parâmetros, prompts, tokenizer ou pesos.
- Não incorporar automaticamente respostas do Qwen ao pré-treino ou SFT da HARUNEXA.
- Qualquer candidato de dados derivado de uma saída Qwen permanece em quarentena até revisão individual de autoria, licença/termos, proveniência, factualidade, privacidade, qualidade e autorização para a finalidade pretendida.
- Não usar saídas do ChatGPT/OpenAI para desenvolver o modelo.
- Não incluir tokens, chaves ou saídas privadas no frontend público ou no repositório.

## 6. Promoção da HARUNEXA

A HARUNEXA permanece o modelo que está sendo desenvolvido para ser o cérebro principal. O Qwen é somente auxiliar. A promoção exige avaliação independente e humana, evidência reproduzível, aprovação dos dados utilizados e critérios definidos antes de abrir o teste reservado. Até lá, preservar checkpoints, manter `generation_enabled=false` e não habilitar fallback para outro modelo.
