# HARUNEXA — autorização de SFT privado

O usuário confirmou em conversa em 2026-12-14 que os 11 diálogos sintéticos originais foram revisados e autorizou seu uso exclusivamente para treinamento privado interno.

- 11 conversas: 9 para treino e 2 para validação, separadas por grupo.
- Treinamento: autorizado.
- Uso comercial: NÃO autorizado.
- Distribuição do checkpoint: NÃO autorizada.
- Fonte: diálogos sintéticos originais criados para este projeto; não são extraídos de livros ou de terceiros.
- As 30 tarefas do benchmark permanecem em conjunto separado e suas notas humanas não são preenchidas automaticamente.

O pipeline aceita esse tipo específico de autorização privada por meio de `INTERNAL-PRIVATE-TRAINING` e `user_authorized_synthetic`. Ele rejeita se houver qualquer tentativa de marcar uso comercial ou distribuição dos pesos como autorizados. Dados de terceiros continuam sujeitos à verificação independente de licença e direitos.

O SFT deve gravar em um caminho novo, nunca sobrescrever o checkpoint-base. A avaliação pós-SFT deve repetir as mesmas perguntas, prompt, parâmetros e dispositivo do baseline, registrando respostas e métricas sem inventar notas humanas.
