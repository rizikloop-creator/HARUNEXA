# HARUNEXA
**IA própria em desenvolvimento, com cérebro linguístico central e percepção modular.**

HARUNEXA é um projeto de pesquisa e engenharia para construir um modelo de linguagem próprio. O modelo central deverá compreender instruções, raciocinar e gerar respostas. Recuperação de conhecimento, visão e áudio serão módulos auxiliares que entregam evidências ao cérebro — nunca substitutos dele.

## Estado real do projeto
- [x] Repositório e interface web inicial.
- [x] Adaptador que informa explicitamente quando o modelo ainda não está conectado.
- [x] Testes iniciais do núcleo e pipeline de CI.
- [x] Primeiro pipeline de validação, deduplicação e separação de corpus JSONL.
- [ ] Auditoria de fontes, licenças, consentimento e privacidade de um corpus real.
- [ ] Tokenizer e baseline causal treinável.
- [ ] Avaliação linguística pt-BR, factualidade, instruções e robustez.
- [ ] Memória RAG local com proveniência e referências.
- [ ] Visão local e transcrição local de áudio.
- [ ] Integração multimodal com o modelo central.

**Ainda não existe um modelo HARUNEXA treinado ou conectado.** Não afirmar que o modelo foi treinado nem que módulos futuros funcionam até existirem artefatos e resultados reproduzíveis.

## Arquitetura planejada
1. **HARUNEXA GPT:** modelo causal de linguagem próprio.
2. **Dados:** JSONL com texto, fonte, licença declarada, idioma e divisão.
3. **Treinamento:** tokenizer versionado, checkpoints, seeds e configuração registrada.
4. **Avaliação:** perda de validação, perplexidade, testes pt-BR, factualidade, instruções e regressões.
5. **Memória RAG:** documentos, busca lexical/semântica, trechos recuperados e referências.
6. **Percepção:** OCR/visão e ASR locais; resultados estruturados enviados ao cérebro.
7. **Aplicação:** interface como cliente; inferência e segredos não ficam no frontend.

## Preparação do corpus

Requer Python 3.10+ e usa apenas a biblioteca padrão:

```bash
python scripts/prepare_dataset.py --input data/raw/corpus.jsonl --output data/processed --min-chars 40
python -m unittest discover -s tests -v
```

Cada linha de entrada deve ser um objeto JSON com os campos obrigatórios:

```json
{"text":"Texto de exemplo suficientemente longo...","source":"identificador-da-fonte","license":"CC-BY-4.0","language":"pt-BR","split":"train"}
```

Divisões aceitas: `train`, `validation` e `test`. O pipeline valida os campos, rejeita registros inválidos, remove duplicatas normalizadas entre todas as divisões e gera arquivos separados, `rejected.jsonl` (sem copiar o texto rejeitado) e `manifest.json` com hashes SHA-256.

**Importante:** preencher o campo `license` não prova que temos direito de usar o conteúdo. A licença, os termos da fonte, privacidade, consentimento e direitos precisam ser revisados por uma pessoa antes de incluir qualquer dado no treinamento. Não inserir credenciais, dados pessoais sensíveis ou conversas privadas.

## Próxima etapa de engenharia
O pipeline de dados está em fase inicial e ainda precisa ser testado com um corpus real autorizado. Depois disso, a próxima entrega será um baseline pequeno e reproduzível para validar o fluxo de treinamento — não uma promessa de desempenho comparável a modelos gigantes. Um treino pequeno não cria automaticamente uma IA no nível de sistemas de grande escala.

## Princípios
- O modelo próprio permanece como único gerador central de respostas.
- Módulos auxiliares retornam dados estruturados, confiança e proveniência.
- Sem fallback silencioso para APIs de outros modelos.
- Segredos nunca ficam no frontend nem no Git.
- Cada módulo tem testes próprios e testes de integração.
- Datasets, configurações, checkpoints e relatórios devem ser versionados.
- O sistema deve admitir quando não há evidência suficiente.
- Não executar código enviado por usuários no servidor; limitar uploads e requisições e revisar segurança antes de qualquer lançamento.
