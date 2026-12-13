# HARUNEXA
**Inteligência artificial própria, com cérebro linguístico central e percepção modular.**

HARUNEXA é um projeto de pesquisa e engenharia para construir um modelo de linguagem próprio. O modelo central será responsável por compreender instruções, raciocinar e gerar respostas. Recuperação de conhecimento, visão e áudio serão módulos auxiliares que entregam evidências ao cérebro — nunca substitutos dele.

## Estado real do projeto
- [x] Repositório e interface web inicial.
- [x] Adaptador de inferência que falha explicitamente enquanto não houver modelo conectado.
- [x] Testes iniciais e workflow de CI.
- [ ] Pipeline de preparação e auditoria de corpus.
- [ ] Primeiro modelo causal treinável do zero (baseline experimental).
- [ ] Avaliação linguística e de segurança antes de qualquer publicação.
- [ ] Memória RAG local com citações e proveniência.
- [ ] Visão local e transcrição local de áudio.
- [ ] Integração multimodal com o modelo central.

**Não afirmar que o modelo foi treinado ou que os módulos funcionam até existirem artefatos e resultados reproduzíveis.**

## Arquitetura
1. **HARUNEXA GPT:** decoder-only causal language model, treinado com dados licenciados e curados.
2. **Dados:** JSONL com texto, fonte, licença, idioma e split; deduplicação e auditoria.
3. **Treinamento:** tokenizer/representação versionada, checkpoints, seeds e configuração registrada.
4. **Avaliação:** perda de validação, perplexidade, benchmark pt-BR, factualidade, instruções, robustez e regressões.
5. **Memória RAG:** documentos locais, busca lexical/semântica, trechos recuperados e referências de origem.
6. **Percepção:** OCR/visão e ASR locais; resultados estruturados enviados ao cérebro.
7. **Aplicação:** interface é cliente; segredo, ingestão e inferência pesada ficam em backend controlado.

## Dados e licenças
Nunca coletar conteúdo sem verificar licença, termos, privacidade e direitos de uso. Não incluir dados pessoais sensíveis, credenciais ou conversas privadas sem consentimento e base legal. Manter proveniência por registro. Separar treino, validação e teste por documento/origem para evitar vazamento. Não misturar conjuntos de avaliação no treinamento.

Formato de cada linha:
`{"text":"...","source":"...","license":"...","language":"pt-BR","split":"train"}`

## Preparar corpus
Requer Python 3.10+; não exige dependências externas:
```bash
python scripts/prepare_dataset.py --input data/raw/corpus.jsonl --output data/processed --min-chars 40
python -m unittest discover -s tests -v
```
O script valida metadados, remove duplicatas exatas e gera aceitos, rejeitados e manifesto. Ele não verifica automaticamente se uma licença é válida: revisão humana é obrigatória.

## Treinar baseline experimental
O treinamento opcional usa PyTorch. É um protótipo de decoder causal em bytes UTF-8, não um modelo competitivo nem um produto final:
```bash
pip install torch
python training/train.py --train data/processed/train.jsonl --valid data/processed/validation.jsonl --steps 1000
```
Começar com corpus pequeno e orçamento de teste. Só aumentar escala após validar dados, memória, estabilidade e métricas. Não prometer desempenho de modelos grandes a partir de um treino pequeno.

## Princípios de engenharia
- O modelo próprio permanece o único gerador central de respostas.
- Módulos auxiliares retornam dados estruturados, confiança e proveniência.
- Sem fallback silencioso para APIs de outros modelos.
- Segredos nunca ficam no frontend nem no Git.
- Cada módulo tem testes próprios e testes de integração.
- Versionar datasets, configurações, checkpoints e relatórios.
- Respostas com RAG devem identificar as fontes recuperadas e admitir quando não há evidência.

## Segurança
Não executar código enviado por usuários no servidor. Limitar tamanho de arquivos e requisições. Sanitizar entrada e saída. Isolar uploads. Aplicar política de retenção e exclusão. Revisar licenças, privacidade e segurança antes de qualquer lançamento.
