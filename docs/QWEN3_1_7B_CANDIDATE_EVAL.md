# Qwen3-1.7B — avaliação isolada da candidata

## Decisão técnica

A primeira candidata a comparar com o serviço atual é **Qwen3-1.7B**. O cartão oficial declara licença Apache-2.0, suporte a mais de 100 idiomas/dialetos e contexto nativo de 32.768 tokens. O GGUF `Q4_K_M` publicado por `ggml-org` ocupa aproximadamente 1,28 GB e é compatível com llama.cpp.

Links:
- Modelo oficial: https://huggingface.co/Qwen/Qwen3-1.7B
- GGUF Q4_K_M: https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF
- Guia oficial llama.cpp para esse GGUF: https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF

## Como avaliar

Notebook: `notebooks/qwen3_1_7b_candidate_eval.ipynb`

Abra no Google Colab:
https://colab.research.google.com/github/rizikloop-creator/HARUNEXA/blob/experiment/qwen3-1.7b-colab-eval-2026-12-18/notebooks/qwen3_1_7b_candidate_eval.ipynb

O notebook baixa o modelo oficial Qwen3-1.7B sem token, executa seis prompts genéricos em português e mede tempo total, tokens gerados e tokens/s. Quando o gateway atual está disponível, faz três chamadas curtas ao Qwen3-0.6B para dar uma comparação exploratória. O notebook grava CSVs somente na sessão do Colab.

O modo de execução é:
- GPU disponível: BitsAndBytes NF4 4-bit;
- sem GPU: CPU FP32, que pode ser muito lento ou exceder a RAM disponível.

NF4 4-bit não é a mesma quantização GGUF Q4_K_M. Portanto, os tempos e saídas do notebook servem como triagem, não como benchmark pareado definitivo do servidor de produção.

## Limitações de hospedagem gratuita

O serviço atual `harunexa-qwen3-rizik` usa o plano Free do Render, com 512 MB de RAM e 0,1 CPU compartilhada. Ele já está muito próximo do limite de memória com o Qwen3-0.6B Q4_K_M de 484 MB. O GGUF Qwen3-1.7B Q4_K_M de cerca de 1,28 GB não cabe nesse serviço. Não substituir o Dockerfile, o endpoint ou o modelo atual por essa candidata nessa máquina.

A documentação atual do Hugging Face informa:
- Gradio/Docker Spaces normais que usam compute exigem plano PRO para contas pessoais;
- contas pessoais gratuitas elegíveis podem hospedar até dois Gradio Spaces ZeroGPU;
- ZeroGPU gratuito dá 5 minutos de GPU por dia por conta, com fila compartilhada;
- Spaces em hardware gratuito dormem após cerca de 48 horas sem uso.

O Colab gratuito não garante GPU, disponibilidade nem duração de sessão. É um ambiente de avaliação temporário, não uma API sem limites nem uma hospedagem permanente.

Fontes oficiais:
- Render Free: https://render.com/docs/free
- Render preços: https://render.com/pricing
- Hugging Face Spaces: https://huggingface.co/docs/hub/spaces-overview
- Hugging Face ZeroGPU: https://huggingface.co/docs/hub/spaces-zerogpu
- Colab FAQ: https://research.google.com/colaboratory/faq.html

## Regras de segurança e aceitação

- Não substituir nem apagar o Qwen3-0.6B que já está conectado à BACH.
- Não alterar `qwen3-config.js` nem o endpoint de produção nesta etapa.
- Não alterar checkpoint, pesos de HARUNEXA, tokenizer, corpus, memória ou dados privados.
- Não tratar este smoke test como validação independente ou autorização para SFT.
- Comparar legibilidade, correção, fidelidade às instruções, matemática, código, coerência e velocidade.
- Só criar uma implantação separada quando houver hardware compatível e um endpoint estável; só trocar o cérebro principal depois de benchmark pareado aprovado.
- Não guardar prompts ou respostas em logs públicos.