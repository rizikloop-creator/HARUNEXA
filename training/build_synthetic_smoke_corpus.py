#!/usr/bin/env python3
"""Build an original, project-internal Portuguese corpus for a training smoke test.

The corpus is synthetic and authored for validating the training pipeline.
It is not a substitute for the reviewed third-party rights registry and is
not evidence that any external source has been approved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

DOCS = [
    ("linguagem-clara", "train", """A linguagem clara organiza ideias para que outra pessoa consiga compreendê-las. Uma boa explicação apresenta primeiro o assunto, depois desenvolve os pontos necessários e termina com uma conclusão coerente. Frases curtas podem ajudar, mas clareza não significa eliminar detalhes importantes. O objetivo é reduzir ambiguidades, definir palavras técnicas e mostrar a relação entre as afirmações.

Ao revisar um texto, é útil perguntar se cada parágrafo tem uma função reconhecível. Um parágrafo pode apresentar uma ideia, explicar uma causa, comparar alternativas ou oferecer um exemplo. Quando várias funções diferentes aparecem misturadas, separar o conteúdo costuma melhorar a leitura. Também é importante distinguir fatos observados, interpretações e hipóteses. Essa separação permite que o leitor avalie a força de cada afirmação."""),
    ("raciocinio", "train", """Raciocinar é construir uma conclusão a partir de informações e regras. Uma conclusão confiável depende tanto da qualidade das premissas quanto da validade da relação entre elas. Se uma premissa é falsa, incompleta ou desatualizada, até uma dedução formalmente correta pode produzir um resultado inadequado.

Uma forma prática de analisar um problema é identificar o que já se sabe, o que ainda precisa ser descoberto e quais condições limitam as respostas possíveis. Depois, as alternativas podem ser comparadas com critérios explícitos. Quando faltam dados, a resposta responsável descreve a incerteza em vez de preencher a lacuna com uma suposição apresentada como fato."""),
    ("matematica", "train", """A matemática descreve relações entre quantidades, formas, padrões e mudanças. Na aritmética, a adição combina quantidades, a subtração mede uma diferença, a multiplicação representa agrupamentos repetidos e a divisão reparte uma quantidade ou compara medidas. A escolha da operação depende do significado do problema, não apenas das palavras usadas no enunciado.

Uma solução deve preservar as unidades e permitir conferência. Se uma pessoa compra três objetos de vinte reais, o custo total é três vezes vinte, ou sessenta reais. Se paga cem reais, o troco é a diferença entre cem e sessenta, ou quarenta reais. Escrever as etapas torna mais fácil localizar um erro e explicar o resultado."""),
    ("metodo-cientifico", "train", """O método científico é um conjunto de práticas para formular perguntas, propor explicações e confrontá-las com evidências. Uma hipótese precisa ser suficientemente clara para que suas consequências possam ser examinadas. A observação, a medição e a experimentação devem registrar procedimentos que outras pessoas possam compreender e, quando possível, repetir.

Um resultado isolado não encerra uma investigação. É necessário considerar o tamanho da amostra, possíveis vieses, incertezas de medição e explicações alternativas. Uma hipótese pode receber apoio sem se tornar uma verdade definitiva. A ciência progride quando resultados são comparados, métodos são criticados e conclusões são revistas diante de evidências melhores."""),
    ("fontes", "train", """A procedência de uma informação descreve de onde ela veio e como chegou ao leitor. Uma referência útil identifica o autor ou órgão responsável, o título do material, a data e um endereço estável. Em documentos digitais, também pode ser importante registrar a versão consultada e a data de acesso, pois páginas e arquivos podem mudar.

Citar uma fonte não torna automaticamente verdadeira toda afirmação que ela contém. É preciso avaliar se a fonte é primária ou secundária, se está atualizada e se realmente sustenta a frase citada. Quando uma página resume um estudo, a confirmação de um detalhe importante pode exigir a leitura do estudo original. A transparência permite que outra pessoa refaça a verificação."""),
    ("programacao", "train", """Programar é expressar instruções de forma precisa para que um computador execute uma tarefa. Um programa pode receber dados, transformá-los, tomar decisões e produzir resultados. Variáveis guardam valores, funções agrupam operações reutilizáveis e estruturas de controle determinam quais passos serão executados.

Um código legível utiliza nomes que descrevem a finalidade das variáveis e divide problemas grandes em partes menores. Comentários devem explicar decisões ou detalhes que não sejam evidentes no próprio código. A simplicidade facilita a manutenção, mas não dispensa validação: entradas inesperadas, arquivos ausentes e falhas externas precisam ser tratados de maneira previsível."""),
    ("python", "train", """Python é uma linguagem de programação utilizada em automação, análise de dados, aplicações web e pesquisa. Uma lista mantém uma sequência ordenada de elementos; um dicionário associa chaves a valores; uma função recebe parâmetros e pode devolver um resultado. A indentação define blocos de código, por isso o alinhamento faz parte da sintaxe.

Ao ler um arquivo de texto, um programa deve indicar a codificação esperada e tratar erros de leitura. Ao trabalhar com dados estruturados, deve verificar se cada campo tem o tipo e o conteúdo esperados. Testes pequenos ajudam a descobrir erros cedo. Uma execução que termina sem exceção demonstra apenas que aquele caminho foi executado, não que todos os resultados estejam corretos."""),
    ("testes-software", "train", """Testes de software verificam se um programa se comporta conforme requisitos definidos. Um teste unitário examina uma função ou componente de forma isolada. Um teste de integração verifica a interação entre partes do sistema. Um teste de ponta a ponta percorre um fluxo próximo da experiência real de uso.

Um bom conjunto de testes inclui casos normais, limites e entradas inválidas. Também é importante que o teste falhe quando o comportamento esperado deixa de ocorrer. Uma marca verde no sistema de integração contínua indica que os testes executados passaram naquele ambiente e naquele commit. Ela não garante ausência de defeitos, segurança completa ou qualidade de todas as funcionalidades."""),
    ("modelos-linguagem", "train", """Um modelo de linguagem aprende padrões estatísticos a partir de sequências de texto. Em um modelo causal, cada posição é treinada para prever o próximo elemento com base no contexto anterior. O treinamento ajusta parâmetros internos para reduzir uma função de perda em exemplos observados.

A qualidade do resultado depende dos dados, da arquitetura, do tokenizer, do procedimento de otimização e da avaliação. Um conjunto pequeno pode demonstrar que o código de treinamento funciona, mas não oferece por si só cobertura de conhecimento ou capacidade geral. Um checkpoint é um registro dos parâmetros e da configuração em determinado ponto do experimento; ele precisa ser avaliado antes de ser tratado como um modelo útil."""),
    ("transformer", "train", """A arquitetura Transformer utiliza mecanismos de atenção para combinar informações de diferentes posições de uma sequência. Na atenção, representações são transformadas em consultas, chaves e valores. A similaridade entre consultas e chaves determina pesos que combinam os valores relevantes para cada posição.

Em um Transformer causal, uma máscara impede que a posição atual consulte tokens futuros durante o treinamento. Blocos adicionais aplicam transformações não lineares, conexões residuais e normalização. O número de camadas, a largura das representações e o tamanho do contexto influenciam custo e capacidade. A arquitetura, isoladamente, não determina a qualidade: dados e avaliação continuam essenciais."""),
    ("dados", "train", """Um conjunto de dados confiável precisa preservar significado, origem e contexto. Cada registro deve ter um identificador estável, uma referência à fonte e metadados suficientes para explicar como foi obtido e transformado. Quando os dados são divididos em treino, validação e teste, documentos relacionados devem permanecer juntos para reduzir vazamento de informação.

A deduplicação evita que cópias do mesmo conteúdo distorçam as métricas. A normalização precisa ser cuidadosa para não apagar diferenças importantes, como pontuação legal, acentos ou códigos. Um manifesto com hashes permite detectar alterações nos arquivos. O relatório deve registrar quantos itens foram aceitos, rejeitados ou duplicados e explicar os critérios aplicados."""),
    ("privacidade", "train", """Privacidade significa tratar informações pessoais de forma responsável e limitada à finalidade necessária. Um conjunto de dados pode conter nomes, endereços, números de telefone ou detalhes sensíveis mesmo quando foi publicado na internet. A disponibilidade pública não elimina a necessidade de avaliar contexto, necessidade, riscos e regras aplicáveis.

Filtros automáticos ajudam a localizar padrões, mas não reconhecem todos os casos. Uma sequência que parece um telefone pode ser um número de processo; um nome próprio pode não identificar uma pessoa. Por isso, sinais automáticos devem orientar revisão contextual e não ser confundidos com uma garantia de anonimização. Dados desnecessários devem ser excluídos ou protegidos antes do uso."""),
    ("memoria-rag", "train", """Uma memória baseada em recuperação, frequentemente chamada RAG, procura trechos relevantes em uma coleção e fornece esses trechos como contexto para o modelo. O sistema de recuperação não substitui o modelo que formula a resposta. Ele oferece evidências que podem ser citadas, comparadas e verificadas.

Para ser confiável, cada trecho recuperado precisa manter uma referência ao documento de origem, à versão e à localização dentro do documento. A resposta deve distinguir o que foi encontrado na fonte daquilo que é inferência. Se a busca não localizar evidência suficiente, o sistema deve admitir a limitação. Uma coleção RAG também exige revisão de direitos, privacidade, qualidade e atualização."""),
    ("versionamento", "train", """O controle de versão registra mudanças em arquivos e permite comparar estados anteriores de um projeto. Um commit reúne alterações identificáveis, uma mensagem descritiva e uma referência ao estado anterior. Branches permitem experimentar sem misturar imediatamente o trabalho com a linha principal.

Um histórico claro facilita auditoria e recuperação. Antes de substituir um arquivo importante, deve-se conferir sua versão atual e preservar mudanças válidas. Em experimentos de aprendizado de máquina, é útil versionar código, configuração, manifesto de dados e métricas em conjunto. Os pesos podem ser armazenados como artefatos separados, ligados ao commit e aos hashes do conjunto usado."""),
    ("avaliacao", "train", """Avaliar um modelo exige medir mais do que uma única pontuação. A perda de validação mede o desempenho em exemplos reservados durante o desenvolvimento. Um conjunto de teste separado deve permanecer sem uso no ajuste de hiperparâmetros e servir para uma medição final mais independente.

Além de métricas numéricas, tarefas práticas podem examinar compreensão de instruções, raciocínio, factualidade, consistência, segurança e qualidade da língua. A avaliação deve guardar versão do modelo, dados, configuração, semente aleatória e ambiente. Resultados devem ser interpretados dentro do escopo testado, sem transformar um experimento curto em alegação de capacidade geral."""),
    ("financas", "validation", """Educação financeira começa pela distinção entre renda, despesa, patrimônio e dívida. Um orçamento registra entradas e saídas durante um período e ajuda a identificar compromissos fixos e gastos variáveis. A reserva de emergência tem a finalidade de cobrir imprevistos sem depender imediatamente de crédito caro.

Juros representam o custo de utilizar dinheiro de terceiros ou a remuneração de um capital aplicado. Juros simples incidem sobre o valor inicial em cada período; juros compostos incorporam os juros anteriores ao cálculo seguinte. Comparar ofertas exige observar taxa, prazo, tarifas, impostos e risco. Uma taxa isolada não descreve todo o custo de uma operação."""),
    ("energia", "validation", """Energia é uma grandeza física associada à capacidade de realizar trabalho ou produzir mudanças. Ela aparece em diferentes formas, como energia cinética, potencial, térmica, química e elétrica. A energia pode ser transferida e transformada, mas a conservação estabelece que ela não desaparece durante um processo físico; muda de forma ou de lugar.

A potência indica a taxa de transferência ou transformação de energia. Um aparelho de maior potência pode consumir mais energia por unidade de tempo quando opera em condições semelhantes. O consumo ao longo de um período depende da potência e da duração de uso. Medições e unidades explícitas ajudam a comparar equipamentos sem confundir potência com energia."""),
    ("ecologia", "validation", """Ecologia estuda as relações entre organismos e o ambiente. Um ecossistema inclui seres vivos, componentes físicos e as interações entre eles. A energia flui pelas cadeias alimentares, enquanto a matéria circula em ciclos envolvendo organismos, solo, água e atmosfera.

Mudanças em um componente podem afetar muitos outros. A remoção de uma espécie, a introdução de um organismo invasor ou a alteração da disponibilidade de água pode modificar relações ecológicas. Uma avaliação ambiental precisa considerar escala, duração, biodiversidade e incertezas. Uma observação local é útil, mas não deve ser generalizada automaticamente para todos os ecossistemas."""),
    ("astronomia", "validation", """A astronomia investiga corpos celestes e fenômenos do universo por meio de observações, modelos físicos e cálculos. Estrelas emitem energia por processos que ocorrem em seu interior. Planetas orbitam estrelas, enquanto satélites naturais orbitam planetas ou outros corpos maiores.

A luz leva tempo para percorrer distâncias. Por isso, observar um objeto muito distante significa receber informação que saiu dele no passado. Telescópios em diferentes faixas do espectro revelam fenômenos distintos. Uma imagem astronômica pode combinar medições e tratamentos técnicos, então sua interpretação deve considerar legenda, escala, instrumento e método de processamento."""),
    ("estatistica", "validation", """Estatística descreve e analisa dados para compreender padrões e incertezas. A média é a soma dos valores dividida pela quantidade de observações; a mediana é o valor central após ordenar os dados. Distribuições assimétricas ou valores extremos podem fazer com que essas medidas contem histórias diferentes.

Uma amostra representa apenas uma parte da população estudada. Se a seleção não for adequada, o resultado pode sofrer viés. Correlação indica associação entre variáveis, mas não demonstra sozinha que uma delas causou a outra. Para avaliar causalidade, é necessário considerar desenho do estudo, fatores de confusão e evidências adicionais."""),
    ("astronomia-observacao", "test", """Uma observação científica deve registrar o instrumento utilizado, as condições relevantes, a unidade de medida e o procedimento. Duas observações só podem ser comparadas diretamente quando as diferenças de método e contexto são compreendidas. A ausência de um registro importante limita a interpretação posterior.

Uma boa documentação separa o dado bruto das transformações aplicadas. Se uma medição foi corrigida, filtrada ou convertida, o procedimento deve ser descrito. Isso permite que outra pessoa examine o resultado, repita os cálculos e identifique possíveis fontes de erro. Reprodutibilidade não significa que todo estudo produzirá números idênticos, mas que seu método pode ser avaliado."""),
    ("seguranca-digital", "test", """Segurança digital envolve proteger dispositivos, contas, redes e informações contra acesso ou alteração não autorizados. Senhas longas e únicas reduzem o impacto da reutilização de credenciais. A autenticação em múltiplos fatores acrescenta uma barreira quando uma senha é descoberta.

Atualizações corrigem falhas conhecidas, mas devem ser obtidas de fontes confiáveis. Cópias de segurança ajudam a recuperar dados após perda, defeito ou ataque. Nenhuma medida isolada elimina todos os riscos. Um plano de segurança combina prevenção, detecção, resposta e recuperação, considerando o valor dos dados e as ameaças relevantes."""),
    ("comunicacao", "test", """Comunicação eficaz considera quem receberá a mensagem, qual ação ou compreensão se espera e quais informações são indispensáveis. Uma explicação técnica pode precisar de termos definidos, enquanto uma orientação rápida pode começar pela ação principal. O contexto ajuda a escolher o nível de detalhe e o vocabulário.

Perguntas de esclarecimento são úteis quando uma informação ausente muda significativamente a resposta. Quando a incerteza é pequena, pode ser melhor declarar a suposição e continuar. Uma boa comunicação também corrige erros de forma transparente, preservando os fatos já confirmados e indicando o que ainda não se sabe."""),
]

def build(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    files = {}
    for split in ("train", "validation", "test"):
        rows = []
        for doc_id, doc_split, content in DOCS:
            if doc_split != split:
                continue
            rows.append({
                "text": content.strip(),
                "source": f"harunexa-original-synthetic:{doc_id}",
                "license": "original-project-internal-smoke-test",
                "language": "pt-BR",
                "split": split,
                "document_id": doc_id,
                "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
                "source_class": "internal_synthetic"
            })
        payload = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
        path = output / f"{split}.jsonl"
        path.write_text(payload, encoding="utf-8")
        files[path.name] = {
            "documents": len(rows),
            "bytes": len(payload.encode("utf-8")),
            "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest()
        }
    if not files["train.jsonl"]["documents"] or not files["validation.jsonl"]["documents"] or not files["test.jsonl"]["documents"]:
        raise SystemExit("All three splits must contain documents.")
    manifest = {
        "corpus_type": "internal_synthetic_smoke",
        "corpus": "HARUNEXA original synthetic smoke corpus",
        "purpose": "Validate the from-scratch training pipeline and produce an experimental checkpoint only.",
        "language": "pt-BR",
        "third_party_sources": [],
        "external_rights_registry": "not_applicable_to_this_original_internal_smoke_corpus; no external works included",
        "not_a_legal_approval": True,
        "not_a_legal_approval": True,
        "not_a_general_capability_corpus": True,
        "split_policy": "Whole documents assigned to exactly one split; no document crosses train/validation/test.",
        "files": files
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/synthetic_smoke"))
    args = parser.parse_args()
    manifest = build(args.output)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()

# Workflow trigger: keep the synthetic smoke training path explicitly isolated.

# Re-run after fixing the module entry point.
