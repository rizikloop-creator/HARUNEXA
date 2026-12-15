# Dados de instruções HARUNEXA — preparação sem aprovação automática

Esta pasta é reservada ao conjunto de instruções e respostas autorais do projeto, separado do corpus de pré-treinamento.

## Regras

- Criar exemplos manualmente por integrantes identificados do projeto ou usar material cuja licença permita expressamente o uso pretendido.
- Não importar respostas de outros modelos como se fossem texto escrito por uma pessoa do projeto.
- Um registro não está aprovado apenas porque é original, curto, público ou está neste repositório.
- Revisar cada par prompt/resposta quanto a correção, clareza, naturalidade pt-BR, factualidade, segurança e ausência de dados pessoais.
- Separar treino e validação por ID e, quando aplicável, por autor/fonte/conjunto de origem.
- Registrar fonte, licença, autor/titular, revisor, data ISO, obrigações e evidência de direitos.
- Manter `rights_status` e `review_status` como `pending` até aprovação humana real. O loader `training.sft.load_approved_examples` rejeita registros pendentes.
- A revisão do dataset de instruções não substitui a revisão de direitos do checkpoint-base. O SFT também exige `rights_review.status = approved` e SHA-256 correspondente ao checkpoint.

## Estrutura JSONL esperada

Cada linha deve ser um objeto JSON com estes campos:

```json
{
  "id": "instr-000001",
  "prompt": "Pergunta escrita por uma pessoa do projeto.",
  "response": "Resposta candidata, revisada por uma pessoa.",
  "source": "autoria: pessoa/equipe identificada; registro interno",
  "license": "OWNED-ORIGINAL",
  "rights_status": "pending",
  "review_status": "pending",
  "reviewer": "PENDING_HUMAN_REVIEW",
  "reviewed_at": "PENDING"
}
```

O exemplo acima é somente um modelo e **não é dado de treinamento**. A data `PENDING` não passa pelo validador. Só preencher revisor/data e mudar os dois status para `approved` após a revisão real e documentada.

## Fila inicial de revisão pt-BR

`ptbr_sft_review_queue.jsonl` contém 12 rascunhos assistidos por IA, preparados apenas para orientar a revisão. Cada linha está explicitamente marcada com `authoring_status=ai_assisted_draft`, `rights_status=pending`, `review_status=pending`, `reviewer=PENDING_HUMAN_REVIEW` e `reviewed_at=PENDING`.

**Não é um dataset autorizado e não pode ser usado no SFT.** Uma pessoa integrante do projeto deve reescrever ou verificar cada resposta, confirmar autoria/direitos, corrigir eventuais erros, registrar sua própria revisão e só então preencher os campos de aprovação. A fila existe para revisão, não para contornar a política de dados autorais.
