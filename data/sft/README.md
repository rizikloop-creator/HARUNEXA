# SFT — Diálogos originais pt-BR (estrutura pronta)

Esta pasta contém a estrutura pronta para o Supervised Fine-Tuning com os **11 diálogos originais** em português brasileiro criados pelo proprietário do HARUNEXA.

## Arquivos

| Arquivo | Função |
|---------|--------|
| `train.jsonl` | Exemplos de treino (preencher) |
| `validation.jsonl` | Exemplos de validação (preencher) |
| `base_provenance.template.json` | Provenance do checkpoint base |
| `EXAMPLE_ROW.json` | Exemplo de uma linha válida |

## Campos obrigatórios (por linha do JSONL)

Cada linha precisa ser um objeto JSON com **todos** estes campos preenchidos:

```json
{
  "id": "dialog-01-turn-03",
  "prompt": "texto do usuário",
  "response": "texto da resposta do HARUNEXA",
  "source": "original-owner-dialogues-2026",
  "license": "owner-private-experimental",
  "rights_status": "approved",
  "review_status": "approved",
  "reviewer": "rizikloop-creator",
  "reviewed_at": "2026-12-15T00:00:00Z"
}
```

### Regras importantes

- `rights_status` e `review_status` **devem** ser exatamente `"approved"`.
- `reviewed_at` deve ser uma data ISO válida.
- `id` deve ser único em todo o conjunto (treino + validação).
- Não deixe nenhum campo vazio.
- O script `training/sft.py` rejeita qualquer exemplo que não tenha todos os campos aprovados.

## Sugestão de divisão (11 diálogos)

- **Treino:** 9 diálogos (ou ~80% dos turnos)
- **Validação:** 2 diálogos (ou ~20% dos turnos)

Mantenha turnos do **mesmo diálogo** juntos no mesmo split (não misture turnos do mesmo diálogo entre train e validation).

## Como preencher

1. Abra `EXAMPLE_ROW.json` para ver o formato exato.
2. Preencha `train.jsonl` e `validation.jsonl` (uma linha JSON por turno/exemplo).
3. Copie `base_provenance.template.json` para `base_provenance.json` e preencha os dados reais do checkpoint que será usado como base.
4. Quando estiver pronto, rode o SFT:

```bash
python training/sft.py \
  --base checkpoints/seu-checkpoint-base.pt \
  --base-provenance data/sft/base_provenance.json \
  --train data/sft/train.jsonl \
  --valid data/sft/validation.jsonl \
  --output checkpoints/harunexa-sft-experimental.pt \
  --steps 300 \
  --batch-size 2
```

## Status atual

- Estrutura criada em 15/12/2026.
- Conteúdo dos 11 diálogos ainda não preenchido.
- Aguardando o proprietário preencher e marcar como aprovado.
