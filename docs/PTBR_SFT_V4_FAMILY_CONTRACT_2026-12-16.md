# V4 pt-BR SFT — contrato de famílias e divisão independente

Este contrato prepara um conjunto novo, sem reutilizar o lote V3 bloqueado. O validador estrutural não escreve exemplos nem concede aprovação de direitos ou qualidade.

## Metadados obrigatórios por conversa

Cada registro JSONL deve conter:
- `id`: identificador único.
- `group_id`: unidade indivisível da conversa.
- `messages`: turnos completos de usuário e assistente.
- `families`: IDs estáveis e não vazios para `origin`, `authorship`, `task` e `structure`.

Exemplo de estrutura (valores ilustrativos, não dados aprovados):

```json
{
  "id": "v4-example-0001",
  "group_id": "conversation-family-001",
  "messages": [
    {"role": "user", "content": "Pergunta original..."},
    {"role": "assistant", "content": "Resposta original..."}
  ],
  "families": {
    "origin": "original-authoring-batch-a",
    "authorship": "author-family-a",
    "task": "explain-compare",
    "structure": "multi-turn-with-correction"
  }
}
```

Os IDs de família devem refletir relações reais. Não atribua IDs diferentes a paráfrases ou variantes da mesma origem, autoria, tarefa substantiva ou estrutura.

## Regra de divisão

1. Classificar as famílias antes de dividir.
2. Atribuir famílias inteiras a um único split.
3. Garantir que nenhum ID, grupo, conversa exata ou família de qualquer dimensão cruze treino, validação e teste.
4. Manter o teste final reservado, sem seleção de hiperparâmetros.
5. Nunca reutilizar `ptbr-v3-*` ou o lote V3.

## Validação estrutural

```bash
python -m training.validate_sft_families \
  --train data/conversations/v4/train.jsonl \
  --validation data/conversations/v4/validation.jsonl \
  --test data/conversations/v4/test.jsonl \
  --output outputs/v4-family-isolation.json
```

O validador gera hashes SHA-256 e contagens por família. Qualquer vazamento, duplicata ou metadado ausente interrompe o processo.

## Portões que continuam obrigatórios

- Revisão humana real de cada resposta: factualidade, raciocínio, clareza, naturalidade pt-BR, segurança, completude e fidelidade.
- Autorização de treinamento e registro de direitos no formato aceito pelo gate oficial.
- Auditoria de diversidade e de PII.
- Pré-voo de cobertura integral de respostas, janelas e truncamento zero.
- SFT em novo checkpoint, sem sobrescrever o checkpoint-base.
- Benchmark reservado congelado e avaliação humana cega após o treino.

Passar neste validador significa apenas que a separação estrutural foi respeitada. Não significa que o conjunto esteja juridicamente autorizado, linguisticamente correto ou pronto para treinamento.
