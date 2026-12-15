# Recuperação dos checkpoints históricos HARUNEXA

**Registro:** 14/12/2026  
**Política:** preservar os arquivos originais; não converter pesos e não sobrescrever checkpoints.

## Checkpoints de 15 mil passos recuperados

| Experimento | Passos | Vocabulário | Contexto | SHA-256 dos pesos | SHA-256 do tokenizer lateral |
|---|---:|---:|---:|---|---|
| BPE-1024 | 15.000 | 1.024 | 256 | `a7633f4e78db071cf0531d785339ddab3cd7005f2b3f6ad3b4ae7c3dfcd9d356` | `b38549fde87aed1a91070f9c94873435b760a871c0c3ac1854e6be393cef6b69` |
| BPE-2048 | 15.000 | 2.048 | 220 | `3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35` | `7cda5c5756bc3f6748fb90cdef3bf72e70f7739ad4dfe0edcb1f9a505562f0a1` |

### Origem dos artefatos

- BPE-1024/15k: [GitHub Actions run 49345288828](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49345288828), artefato `harunexa-machado-duration-15k` (ID `16791264563`).
- BPE-2048/15k: [GitHub Actions run 49357861173](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49357861173), artefato `harunexa-machado-bpe2048-context220-15k` (ID `16797761624`).

Os dois ZIPs foram recuperados e os hashes dos checkpoints conferem com os manifestos de proveniência. Cada checkpoint contém o JSON integral do tokenizer `fast-byte-bpe` (versão 1, EOS ID 0) e o pacote também inclui o arquivo lateral `.tokenizer.json`. O tokenizer tem de ser usado junto com o checkpoint correspondente; não trocar tokenizers entre vocabulários.

## Outro artefato encontrado — não confundir com 15k

O piloto BPE-1024 de 5.000 passos está em [GitHub Actions run 49323831650](https://github.com/rizikloop-creator/HARUNEXA/actions/runs/49323831650), artefato `harunexa-machado-literary-pilot` (ID `16777325566`). SHA-256 dos pesos: `266235b1958cb9f3efccc2b44b27b70d0c3705693ece0ab0a137a109ca498d04`. Não é o checkpoint BPE-1024 de 15 mil passos.

## Compatibilidade de arquitetura

Os dois checkpoints de 15k foram treinados com a arquitetura histórica **LayerNorm + embeddings posicionais aprendidos**. Seus `state_dict` contêm `position_embedding.weight` e parâmetros de bias de LayerNorm. A arquitetura atual usa **RoPE + RMSNorm**, portanto não é correto carregar os pesos históricos diretamente nela nem renomear parâmetros para forçar compatibilidade.

O carregador `training.checkpoint_compat` identifica a assinatura do `state_dict`, instancia a classe exata e usa `strict=True`. O modelo legado está isolado em `training.legacy_model`; novos treinamentos continuam usando `training.model.HarunexaGPT`. Não há migração automática de pesos.

## Situação dos direitos

A recuperação técnica **não aprova o corpus**. Os manifestos ainda descrevem a revisão jurídica independente como pendente. Os checkpoints permanecem experimentais: não declarar autorização comercial, distribuição pública dos pesos ou uso como corpus liberado. O gate de treinamento com corpus Machado continua fechado até a aprovação humana documentada e a resolução da divergência entre licença declarada pelo agregador e licença da transcrição na fonte primária.

## Verificações recomendadas após baixar um artefato

1. Calcular SHA-256 do arquivo `.pt` e comparar com a tabela acima.
2. Carregar com `torch.load(..., weights_only=True)`.
3. Confirmar `step`, `model_config`, tipo e vocabulário do tokenizer.
4. Usar o runner/serviço com o checkpoint e o tokenizer do mesmo artefato.
5. Fazer avaliação de geração separada; carregamento correto não prova qualidade conversacional.


## Auditoria do serviço Render em execução — 15/12/2026

Consulta aos logs do serviço `harunexa-rizik-api-gmnc` confirmou que o processo ativo carregou:

| Campo | Valor observado |
|---|---|
| Arquivo carregado | `/tmp/harunexa-model/harunexa.pt` |
| Origem | GitHub Release `harunexa-synthetic-smoke` |
| SHA-256 | `ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0` |
| ID do modelo | `harunexa-gpt-vocab257-ctx64-step120` |
| Passos | 120 |
| Arquitetura | `rope-rmsnorm-v2` |
| Tokenizador | `utf8-byte` |
| Vocabulário | 257 |
| Contexto | 64 tokens |
| Dispositivo | CPU |
| Estado de qualidade | `not_conversation_validated` |

**Conclusão:** o serviço ativo não está usando nenhum dos dois checkpoints históricos BPE de 15.000 passos listados acima. Está usando o checkpoint sintético de 120 passos, com tokenizador byte UTF-8 e arquitetura RoPE/RMSNorm. Isso explica por que a tela não demonstra a qualidade dos checkpoints históricos e por que não se deve atribuir o texto embaralhado a uma falha comprovada do decodificador.

O decodificador do serviço usa UTF-8 estrito: sequências inválidas são rejeitadas e registradas com posição, motivo e bytes em hexadecimal; não são substituídas silenciosamente por U+FFFD. Isso detecta bytes inválidos, mas não transforma bytes válidos em palavras. Texto sem sentido produzido por um modelo ainda é problema de geração/treinamento, não de decodificação.

**Ação segura:** manter o checkpoint sintético bloqueado. Fazer avaliação offline dos checkpoints históricos com seus tokenizadores BPE correspondentes e a arquitetura legada LayerNorm/embeddings posicionais. Não apontar o serviço público para esses artefatos enquanto a revisão de direitos do corpus e a avaliação de qualidade não forem aprovadas.
