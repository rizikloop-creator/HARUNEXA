# HARUNEXA — ajuste supervisionado de instruções (SFT)

Este estágio prepara o modelo próprio para responder instruções, em vez de apenas continuar textos. Ele não usa serviços de geração de terceiros e não cria exemplos automaticamente.

## Portões obrigatórios

O script `training.sft` só inicia quando:

1. O checkpoint-base possui um arquivo de proveniência cujo objeto `rights_review` registra `status: approved`, revisor e data.
2. O SHA-256 no arquivo de proveniência corresponde exatamente ao checkpoint.
3. Cada exemplo possui prompt, resposta, fonte, licença, `rights_status: approved`, `review_status: approved`, revisor e data.
4. IDs de treino e validação não se sobrepõem.
5. O checkpoint de saída é diferente do checkpoint-base.

O checkpoint Machado BPE-2048 de 15 mil passos está marcado como `PENDING_INDEPENDENT_HUMAN_REVIEW`. Portanto, ele será rejeitado pelo SFT até existir aprovação independente registrada. Os workflows de treinamento Machado também têm um bloqueio por variável de repositório, `MACHADO_RIGHTS_APPROVED`.

## Formato dos exemplos

Um registro por linha em JSONL:

```json
{
  "id": "instrucao-0001",
  "prompt": "Explique a diferença entre mas e mais.",
  "response": "Mas indica oposição; mais indica quantidade ou intensidade.",
  "source": "conteúdo original revisado",
  "license": "OWNED-ORIGINAL",
  "rights_status": "approved",
  "review_status": "approved",
  "reviewer": "revisor-humano",
  "reviewed_at": "2026-12-14T12:00:00Z"
}
```

O exemplo é apenas um modelo de formato. Não é um exemplo automaticamente aprovado para entrar no treinamento. Cada item real precisa ser escrito/revisado e ter sua origem e seus direitos documentados. Separe `train.jsonl`, `validation.jsonl` e `test.jsonl` por IDs e conteúdo, sem vazamento.

## Execução futura

Somente depois da aprovação do checkpoint-base e dos exemplos:

```bash
python -m training.sft \
  --base checkpoints/harunexa-approved-base.pt \
  --base-provenance provenance/harunexa-approved-base.json \
  --train data/instructions/train.jsonl \
  --valid data/instructions/validation.jsonl \
  --output checkpoints/harunexa-sft-v1.pt \
  --steps 1000 --batch-size 4 --learning-rate 0.00002 \
  --eval-interval 100 --seed 42 --device auto
```

O script:
- carrega os pesos e tokenizer do checkpoint-base;
- aplica perda apenas nos tokens da resposta do assistente, mascarando o prompt com `-100`;
- usa AdamW e clipping de gradiente;
- mede perda de validação apenas nas respostas;
- salva um novo checkpoint, preservando o original, com SHA do modelo-base, dados e metadados de SFT.

## Avaliação posterior

Um SFT menor na validação não garante raciocínio geral, factualidade nem boa conversa. O novo checkpoint deverá ser avaliado no conjunto de teste isolado, em tarefas de português, continuidade, instruções, cálculo, incerteza e uso de fontes. As respostas precisam de revisão humana. Não publique o checkpoint até os direitos do modelo-base e dos exemplos estarem aprovados.
