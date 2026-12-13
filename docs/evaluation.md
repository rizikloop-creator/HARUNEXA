# Plano de avaliação

Nenhum checkpoint será considerado utilizável apenas porque a loss diminuiu.

## Gates obrigatórios
1. **Dados:** licenças e proveniência revisadas; duplicatas; contaminação entre splits; PII e segredos.
2. **Treino:** seed, configuração, hardware, tempo, tokens, checkpoint e logs reproduzíveis.
3. **Linguagem pt-BR:** gramática, compreensão, resumo, paráfrase, perguntas factuais com fonte, instruções de vários passos.
4. **Raciocínio:** aritmética, lógica, código executado em sandbox e casos adversariais.
5. **Confiabilidade:** alucinação, recusa apropriada, prompt injection, robustez a entradas longas e desconhecidas.
6. **Regressão:** comparar com o checkpoint anterior no mesmo conjunto congelado.
7. **Multimodal:** medir ASR e visão isoladamente antes dos testes integrados.

Relatar acurácia por tarefa, taxa de erro, perplexidade quando aplicável, latência p50/p95, memória e limites conhecidos. Conjunto de teste fica fora do treino. Não publicar pontuação sem scripts, versão dos dados e ambiente.
