# Conjunto conversacional original pt-BR — rascunho

Este arquivo contém 11 diálogos originais em português brasileiro, com 6 turnos cada (66 mensagens no total), cobrindo explicações, matemática, programação, revisão de texto, incerteza factual, solução de problemas e continuidade contextual.

## Estado

- Uso: preparação e revisão humana; **não usar no SFT ainda**.
- Direitos/licença: pendentes de confirmação independente. O campo CC0-1.0 é apenas um valor provisório de schema e NÃO representa uma declaração jurídica concluída.
- Permissões de treinamento, uso comercial e distribuição de checkpoint: pendentes.
- Revisão humana: pendente.
- Separação treino/validação/teste: ainda não definida; deve ocorrer por grupo de conversa, nunca por turnos isolados.
- As conversas são exemplos sintéticos originais, não extraídos de livros ou de terceiros.

O pipeline `training/train_sft.py` deve rejeitar este arquivo enquanto os campos de aprovação não forem confirmados. Não altere os estados para aprovado sem revisão real e evidência documental.

## Próximos critérios de aprovação

1. Revisar factualidade, clareza, gramática e segurança de cada resposta.
2. Confirmar titularidade/licença e permissões de treinamento, uso comercial e distribuição dos pesos.
3. Corrigir os diálogos e registrar revisor/data.
4. Deduplicar e separar por `group_id` em treino e validação; manter avaliação conversacional independente.
5. Somente então executar SFT para um novo caminho de checkpoint, preservando o checkpoint-base.