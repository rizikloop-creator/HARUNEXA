# Decisão do proprietário — 15/12/2026

**Proprietário:** rizikloop-creator  
**Data da decisão:** 15 de dezembro de 2026  
**Contexto:** Continuação do desenvolvimento do HARUNEXA após revisão do estado do corpus piloto de Machado de Assis e da branch de GQA.

## Decisão tomada

O proprietário do projeto escolheu explicitamente a **opção B**:

> Considerar a revisão atual suficiente e liberar o uso experimental do estado atual do corpus, mesmo com os itens ainda pendentes.

Isso significa:

- O proprietário autoriza o uso **experimental** do corpus no estado em que se encontra na data desta decisão.
- A revisão visual dos C1 permanece parcial (conforme documentado em `training/C1_SOURCE_REVIEW_2026-12-14.md`).
- Os direitos continuam formalmente em `PENDING_INDEPENDENT_HUMAN_REVIEW` no registro técnico.
- Nenhuma correção automática de C1 foi aplicada ao corpus original.
- O corpus original e os checkpoints existentes permanecem intactos.

## Limitações explicitamente aceitas

- 42 documentos / 63 ocorrências C1 ainda sem conferência de fac-símile.
- 1 caso em HOLD.
- 40 correspondências visuais assistidas ainda aguardavam segunda revisão humana no momento da decisão.
- Divergência de licença entre o agregador (CC0-1.0 declarado) e as páginas do Wikisource (CC BY-SA 4.0 na transcrição).
- Nenhum documento externo foi formalmente marcado como `approved` no pipeline de direitos.

## Consequências operacionais

1. É permitido preparar experimentos controlados (incluindo SFT com dados originais do proprietário e uso experimental do piloto literário).
2. Qualquer checkpoint resultante deve ser claramente marcado como experimental e não autorizado para distribuição comercial ou de pesos até nova revisão.
3. O corpus original não deve ser sobrescrito. Qualquer versão corrigida deve viver em diretório derivado separado, com manifesto de transformação e hashes.
4. A próxima prioridade técnica continua sendo:
   - Registrar esta decisão (este documento).
   - Preparar caminho seguro para SFT com os diálogos originais do proprietário.
   - Manter a rastreabilidade completa de proveniência.

## Registro de integridade

Esta decisão não altera o conteúdo do corpus, não altera os checkpoints existentes e não remove os avisos de direitos. Ela apenas registra a autorização explícita do proprietário para avançar experimentalmente no estado atual.

**Status após esta decisão:** uso experimental autorizado pelo proprietário | revisão formal e direitos ainda documentados como incompletos.
