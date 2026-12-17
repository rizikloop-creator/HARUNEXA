# HARUNEXA — fluxo de dados conversacionais pt-BR com autoria humana

**Estado: especificação de preparação. Não autoriza treino por si só.**

## Restrição de origem do conteúdo

Não incorporar saídas geradas pelo ChatGPT/OpenAI ao corpus de treinamento da HARUNEXA. Os Termos de Uso da OpenAI vigentes desde 01/01/2026 atribuem ao usuário os direitos sobre Output, na medida permitida pela lei aplicável, mas proíbem usar Output para desenvolver modelos que concorram com a OpenAI. A HARUNEXA deve obter exemplos de autoria humana própria ou de fontes externas cuja licença e permissões permitam expressamente o uso pretendido. Referência: https://openai.com/policies/terms-of-use/

Esta especificação, scripts de validação e metadados de auditoria não são dados de treinamento. Não transformar documentação técnica ou respostas do assistente em exemplos de SFT.

## Fontes admissíveis para avaliação individual

1. **Obra original de colaborador humano:** registrar autor, declaração/contrato de titularidade ou licença concedida ao projeto, data, escopo, restrições e prova da autorização. O colaborador deve autorizar expressamente treinamento privado interno e uso das respostas no modelo.
2. **Fonte externa:** registrar URL e cópia/hash da evidência da licença, titular, autor/tradutor, situação dos direitos da obra e tradução, obrigações de atribuição e permissões. Verificar item a item conforme o gate jurídico existente. Não presumir que domínio público de uma obra torna livre uma tradução ou edição específica.
3. **Material do usuário/projeto:** registrar quem forneceu o texto, declaração de autoria/titularidade e o escopo autorizado. Não presumir que upload ou envio para revisão concede autorização de treinamento.

Não usar conteúdo com direitos, autor, licença, permissão ou evidência em estado pendente/HOLD. Uma aprovação para treino privado não implica uso comercial nem distribuição de pesos.

## Registro obrigatório por conversa

Cada registro deve possuir:
- id, group_id, language=pt-BR, category, messages;
- source_id, source_class, source_url quando aplicável;
- author_id, author_type, authorship_evidence_id;
- origin_family_id, task_family_id, structure_family_id;
- license, rights_status, rights_evidence, training_permission, training_scope, commercial_use_permission, checkpoint_distribution_permission, attribution_obligations;
- review_status, quality_review_status, reviewer, reviewed_at;
- SHA-256 do conteúdo original e SHA-256 do registro normalizado para auditoria.

Não inserir nomes, contatos, credenciais ou dados pessoais sensíveis em exemplos. Exemplos matemáticos devem ter cálculo conferido; código deve ter testes ou revisão técnica; afirmações factuais devem possuir fonte verificável ou ser redigidas como problemas autocontidos.

## Produção de diversidade

A equipe autora deve criar respostas originais e individualizadas, não preencher quotas com paráfrases de um molde. Variar:
- domínio, objetivo e nível de dificuldade;
- perguntas diretas, tarefas em várias etapas, comparação, síntese, crítica, correção e extração;
- respostas curtas, médias e explicações detalhadas;
- contexto de conversa, correções do usuário, esclarecimentos, mudanças de requisito e diálogos multi-turno;
- tratamento de incerteza, evidência ausente e limites de conhecimento.

Cada conversa deve resolver o pedido específico. Evitar respostas genéricas repetidas, aberturas artificiais, frases de recusa como preenchimento e repetições para atingir contagem.

## Revisão individual e autorização

Uma pessoa revisora deve decidir cada registro, sem aprovações automáticas por lote. Verificar factualidade, precisão técnica, naturalidade pt-BR, fidelidade à instrução, coerência multi-turno, segurança, privacidade, originalidade, repetição e direitos. Registrar decisão, revisor, data, justificativa e hashes. Registros reprovados são corrigidos e revisados novamente ou excluídos.

Permissão mínima pretendida para o piloto: treinamento interno privado; uso comercial e distribuição/transferência de checkpoints permanecem "no", salvo autorização separada e documentada. Nunca preencher CC0-1.0 ou Public-Domain como valor provisório.

## Separação de famílias e conjuntos

Antes de qualquer split:
1. Agrupar por origem, autoria, obra/fonte, group_id, família de tarefa e estrutura.
2. Detectar duplicatas exatas e normalizadas e similaridade lexical.
3. Fazer revisão semântica humana para pares limítrofes e exemplos derivados.
4. Atribuir famílias inteiras a um único conjunto. Não cortar turnos de uma mesma conversa em conjuntos diferentes.
5. Não dividir famílias apenas para obter proporções convenientes. Se a independência falhar, falhar fechado e recriar os dados.

### Treino

O conjunto de treino deve ter autoria humana documentada, com variedade de autores, origens e famílias. Não reutilizar o lote V3 bloqueado ou o conteúdo V4 retirado.

### Validação independente

A validação deve ser redigida por autor humano diferente dos autores do treino e revisada por uma pessoa independente. Não compartilhar exemplos, respostas, templates, paráfrases, origem de textos, tarefas derivadas ou famílias de estrutura com o treino. O manifesto deve declarar os autores e as famílias separadas e registrar auditoria de não sobreposição.

### Teste final lacrado

O teste final deve ser criado por pessoa/equipe independente, armazenado fora do branch de treino e fora dos artifacts comuns de CI. Congelar seus hashes após revisão. Restringir acesso ao avaliador, manter registro de acesso e não revelar perguntas/respostas ao autor do treino. Não utilizar o teste para treinamento, seleção de hiperparâmetros ou ajustes iterativos. Abrir apenas depois de congelar o candidato e o protocolo de avaliação.

## Portão de execução

A ordem obrigatória é:
1. autoria/proveniência documentadas;
2. direitos e permissões aprovados registro a registro;
3. revisão linguística, factual, técnica e de segurança aprovada;
4. diversidade, deduplicação e famílias aprovadas;
5. treino e validação independentes, teste lacrado e manifestos com hashes congelados;
6. pré-teste completo com cobertura sem perda de todas as respostas, split sem vazamento e forward finito;
7. avaliação humana e benchmark independente;
8. somente então SFT privado em novo caminho, preservando a base.

Nenhuma etapa posterior pode compensar falha de uma etapa anterior. Um pré-teste aprovado não prova qualidade conversacional. Não iniciar treino, exportar pesos, publicar checkpoints ou habilitar geração enquanto os gates não estiverem aprovados.
