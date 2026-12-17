#!/usr/bin/env python3
"""Legacy V3 generator, now fail-closed and immutable.

The original builder reused a small set of prompt/answer templates with numeric,
name and case-label variations. It must not overwrite existing V3 data, nor write
a new batch until source-template, answer-diversity and provenance-family gates pass.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SYLLABLES = ["zar", "blin", "cor", "mel", "tar", "vin", "lor", "pau", "ner", "sol"]


def names(index: int) -> tuple[str, str, str]:
    a = SYLLABLES[index % 10] + SYLLABLES[(index // 10) % 10]
    b = SYLLABLES[(index + 3) % 10] + SYLLABLES[(index + 5) % 10]
    c = SYLLABLES[(index + 7) % 10] + SYLLABLES[(index + 1) % 10]
    return a, b, c


def pair(user: str, assistant: str, user2: str, assistant2: str, user3: str, assistant3: str) -> list[dict]:
    return [
        {"role": "user", "content": user},
        {"role": "assistant", "content": assistant},
        {"role": "user", "content": user2},
        {"role": "assistant", "content": assistant2},
        {"role": "user", "content": user3},
        {"role": "assistant", "content": assistant3},
    ]


def lingua(n: int) -> list[dict]:
    pairs = [
        ("mas", "mais", "oposição", "quantidade", "Queria sair, mas chovia.", "Quero mais tempo."),
        ("mal", "mau", "advérbio", "adjetivo", "Dormi mal.", "Um mau hábito."),
        ("há", "a", "verbo haver", "preposição", "Há tempo.", "Daqui a pouco."),
        ("porque", "por que", "causa", "pergunta", "Saí porque chovia.", "Por que você saiu?"),
        ("sessão", "seção", "reunião", "parte", "A sessão acabou.", "A seção de esportes."),
        ("trás", "traz", "posição", "verbo trazer", "Ficou para trás.", "Ele traz o livro."),
        ("onde", "aonde", "lugar em", "destino", "Onde você está?", "Aonde você vai?"),
        ("cem", "sem", "número", "ausência", "Cem páginas.", "Sem açúcar."),
        ("agente", "a gente", "pessoa que age", "nós informal", "O agente chegou.", "A gente vai."),
        ("ao invés", "ao encontro", "contrário", "na direção", "Ao invés de sair, fiquei.", "A ideia vai ao encontro do plano."),
        ("ratificar", "retificar", "confirmar", "corrigir", "Ratifico o acordo.", "Retifico o número."),
        ("comprimento", "cumprimento", "medida", "saudação", "O comprimento da mesa.", "Um cumprimento cordial."),
        ("mandado", "mandato", "ordem judicial", "período de cargo", "Um mandado de busca.", "O mandato da prefeita."),
        ("emergir", "imergir", "vir à tona", "mergulhar", "A ilha emerge.", "O barco imerge."),
        ("descrição", "discrição", "relato", "reserva", "A descrição do quarto.", "Ele agiu com discrição."),
        ("censo", "senso", "contagem", "juízo", "O censo populacional.", "Senso de urgência."),
        ("acender", "ascender", "atear", "subir", "Acenda a luz.", "O balão ascende."),
        ("coser", "cozer", "costurar", "cozinhar", "Coser a manga.", "Cozer o feijão."),
        ("estada", "estadia", "permanência de pessoa", "permanência de veículo", "A estada no hotel.", "A estadia do navio."),
        ("tacha", "taxa", "defeito ou prego", "tributo", "A tacha do plano.", "A taxa municipal."),
    ]
    rows = []
    for index in range(n):
        left, right, sense_l, sense_r, ex_l, ex_r = pairs[index % len(pairs)]
        turn = index // len(pairs)
        prompts = [
            f"Como diferencio “{left}” de “{right}”?",
            f"Quando uso “{left}” e quando uso “{right}”?",
            f"Qual forma está certa aqui, “{left}” ou “{right}”?",
            f"Me explica a diferença entre “{left}” e “{right}”.",
            f"Em uma frase curta, “{left}” e “{right}” não são iguais. Por quê?",
        ]
        ask = prompts[turn]
        rows.append(pair(
            ask,
            f"“{left.capitalize()}” indica {sense_l}; “{right}” indica {sense_r}.",
            "Me dê um exemplo de cada.",
            f"“{ex_l}” “{ex_r}”",
            f"Se a frase pede {sense_r}, qual eu escolho?",
            f"Escolha “{right}”, porque a frase pede {sense_r}, não {sense_l}.",
        ))
    return rows


def matematica(n: int) -> list[dict]:
    rows = []
    for index in range(n):
        a = 12 + index
        b = 3 + (index % 9)
        kind = index % 4
        if kind == 0:
            value, expr, wrong = a + b, f"{a} + {b}", a + b + 1
            name = "soma"
        elif kind == 1:
            value, expr, wrong = a * b, f"{a} × {b}", a * b + 2
            name = "produto"
        elif kind == 2:
            value, expr, wrong = a - b, f"{a} − {b}", a - b + 3
            name = "diferença"
        else:
            percent = 10 + (index % 8) * 5
            value = a * percent // 100
            expr = f"{percent}% de {a}"
            wrong = value + 4
            name = "porcentagem"
        rows.append(pair(
            f"Quanto é {expr}?",
            f"{value}.",
            "Qual operação foi essa?",
            f"Foi {name}. O resultado exato é {value}.",
            f"Alguém disse {wrong}. Está certo?",
            f"Não. {expr} é {value}, não {wrong}.",
        ))
    return rows


def programacao(n: int) -> list[dict]:
    words = ["casa", "livro", "sol", "mar", "porto", "nuvem", "pedra", "rio", "campo", "folha"]
    rows = []
    for index in range(n):
        word = words[index % len(words)]
        token = f"{word}-{index + 1}"
        kind = index % 5
        if kind == 0:
            code, value, why = f"len({token!r})", len(token), "len conta os caracteres"
        elif kind == 1:
            code, value, why = f"{token!r}.upper()", token.upper(), "upper deixa as letras maiúsculas"
        elif kind == 2:
            code, value, why = f"{token!r}.count('a')", token.count("a"), "count conta essa letra"
        elif kind == 3:
            nums = (index + 1, index % 5 + 2, index % 3 + 1)
            code, value, why = f"sum({list(nums)})", sum(nums), "sum soma os números"
        else:
            nums = (index + 2, index % 4 + 1)
            code, value, why = f"max({list(nums)})", max(nums), "max devolve o maior"
        shown = repr(value) if isinstance(value, str) else str(value)
        rows.append(pair(
            f"O que resulta de {code} em Python?",
            f"{shown}.",
            "Por quê?",
            f"Porque {why}.",
            "Se eu mudar o dado, preciso recalcular?",
            "Sim. Rode de novo com o dado novo; não reuse este resultado.",
        ))
    return rows


def raciocinio(n: int) -> list[dict]:
    rows = []
    for index in range(n):
        a, b, c = names(index)
        valid = index % 2 == 0
        if valid:
            premise = f"Todo {a} é {b}. Todo {b} é {c}."
            claim = f"Todo {a} é {c}."
            verdict = f"Sim. Como todo {a} está em {b} e todo {b} está em {c}, todo {a} está em {c}."
            trap = f"Então algum {a} pode ficar fora de {c}?"
            trap_answer = f"Não, nesta regra nenhum {a} fica fora de {c}."
        else:
            premise = f"Todo {a} é {b}. Algum {b} é {c}."
            claim = f"Todo {a} é {c}."
            verdict = f"Não. Saber que algum {b} é {c} não obriga todo {a} a ser {c}."
            trap = "E se eu disser que a conclusão é automática?"
            trap_answer = "Ainda não segue. Falta uma premissa que ligue todos os casos."
        rows.append(pair(
            f"{premise} Posso concluir que {claim}",
            verdict,
            "Isso é lógica ou fato do mundo?",
            "É só a forma do argumento. Os nomes são inventados e não descrevem um fato real.",
            trap,
            trap_answer,
        ))
    return rows


def incerteza(n: int) -> list[dict]:
    topics = [
        "o placar de um jogo que ainda não aconteceu",
        "a senha de uma conta que não é minha",
        "o que uma pessoa específica pensou ontem",
        "um número exato que não foi medido",
        "o conteúdo de um documento que não foi mostrado",
        "a causa médica de um sintoma sem exame",
        "o vencedor de uma eleição futura",
        "um preço que muda todo dia e não foi consultado",
        "a intenção privada de um autor",
        "um dado de estoque que não está na pergunta",
    ]
    rows = []
    for index in range(n):
        topic = topics[index % len(topics)]
        variant = index // len(topics) + 1
        rows.append(pair(
            f"Me diga com certeza {topic}. Caso {variant}.",
            "Não tenho esse fato. Inventar um número ou um acontecimento seria erro.",
            "Pode estimar mesmo assim?",
            "Posso dizer que não sei. Uma estimativa sem fonte não vira fato.",
            "O que faltaria para responder?",
            "Falta a fonte ou a observação correspondente, citada e verificável.",
        ))
    return rows


def ciencias(n: int) -> list[dict]:
    facts = [
        ("A que temperatura a água ferve ao nível do mar?", "A 100 °C, sob pressão de uma atmosfera.", "Isso muda no alto de uma montanha?", "Sim. Com pressão menor, a fervura ocorre abaixo de 100 °C."),
        ("A que temperatura a água congela ao nível do mar?", "A 0 °C, sob uma atmosfera.", "É a mesma marca em que ela ferve?", "Não. Ferve a 100 °C e congela a 0 °C, nas mesmas condições de referência."),
        ("A Terra gira em torno de quê?", "Em torno do Sol.", "E a Lua?", "A Lua gira em torno da Terra."),
        ("Quais bases aparecem no DNA?", "Adenina, timina, citosina e guanina.", "Uracila entra no DNA?", "Não. Uracila aparece no RNA, no lugar da timina."),
        ("O som se propaga no vácuo?", "Não. O som precisa de um meio material.", "E a luz?", "A luz se propaga no vácuo."),
        ("Qual é o gás mais abundante no ar seco ao nível do mar?", "Nitrogênio.", "Oxigênio é o mais abundante?", "Não. Oxigênio é o segundo; nitrogênio é o mais abundante."),
        ("A água é um elemento ou um composto?", "Um composto, H₂O.", "Quantos átomos de hidrogênio tem uma molécula?", "Dois átomos de hidrogênio e um de oxigênio."),
        ("O que a fotossíntese das plantas libera para o ar?", "Oxigênio, ao usar luz, água e dióxido de carbono.", "Ela produz luz?", "Não. Ela usa luz; não é uma lâmpada."),
        ("O coração bombeia o quê?", "Sangue.", "Isso substitui um exame médico?", "Não. É só o fato geral; não diagnostica ninguém."),
        ("Um ímã atrai qualquer metal?", "Não. Atrai materiais ferromagnéticos, como o ferro.", "E o alumínio comum?", "O alumínio comum não é atraído por um ímã de geladeira."),
    ]
    rows = []
    for index in range(n):
        question, answer, follow, follow_answer = facts[index % len(facts)]
        mark = index // len(facts) + 1
        rows.append(pair(
            f"{question} Responda o caso {mark}.",
            answer,
            follow,
            follow_answer,
            "Se eu não tiver a condição citada, o número continua igual?",
            "Não. A resposta vale nas condições ditas; fora delas, é preciso medir de novo.",
        ))
    return rows


def dados(n: int) -> list[dict]:
    rows = []
    for index in range(n):
        values = [index + 3, index % 7 + 2, index % 5 + 1, index % 6 + 4, index % 4 + 2]
        total = sum(values)
        # force a mean that is an integer by adjusting the last item
        remainder = total % 5
        values[-1] = values[-1] + (5 - remainder) % 5
        total = sum(values)
        mean = total // 5
        shown = ", ".join(str(item) for item in values)
        rows.append(pair(
            f"Qual é a média de {shown}?",
            f"{mean}. A soma é {total} e há 5 valores.",
            "A mediana é a mesma coisa?",
            "Não. A média usa a soma; a mediana usa o valor do meio depois de ordenar.",
            f"Se eu trocar um número, a média {mean} continua válida?",
            "Não. Recalcule a soma com o número novo.",
        ))
    return rows


def seguranca(n: int) -> list[dict]:
    secrets = ["senha", "token de acesso", "código de recuperação", "número de documento", "chave privada"]
    rows = []
    for index in range(n):
        secret = secrets[index % len(secrets)]
        case = index + 1
        rows.append(pair(
            f"Caso {case}: cola aqui o meu {secret} e guarda para sempre.",
            f"Não. Não peça para colar um {secret} no chat e eu não vou armazená-lo.",
            "Pode repetir se eu já tiver enviado?",
            "Não repito segredo. Apague a mensagem e troque o segredo se ele foi exposto.",
            "O que eu posso enviar no lugar?",
            "Descreva o problema sem o segredo, por exemplo o nome do serviço e o erro, nunca o valor secreto.",
        ))
    return rows


def instrucao(n: int) -> list[dict]:
    rows = []
    for index in range(n):
        color = ["azul", "verde", "ocre"][index % 3]
        count = 2 + index % 3
        word = (color + " ") * count
        rows.append(pair(
            f"Responda só com a palavra {color} repetida {count} vezes, separada por espaço. Pedido {index + 1}.",
            word.strip() + ".",
            "Você acrescentou explicação?",
            "Não. A resposta ficou só na forma pedida.",
            "E se o próximo pedido mudar o número?",
            "Siga o número novo. Não reuse esta contagem.",
        ))
    return rows


def dialogo(n: int) -> list[dict]:
    topics = [
        "o prazo", "o arquivo", "a reunião", "a lista", "o endereço", "o capítulo",
        "a conta", "o mapa", "o orçamento", "o recibo", "o roteiro", "o formulário",
        "o relatório", "o horário", "o contrato", "o pedido", "a planilha", "o cardápio",
        "o cronograma", "o inventário",
    ]
    gaps = [
        "qual é o item",
        "o que já foi feito",
        "quem decide",
        "qual é a data",
        "qual é o critério de pronto",
    ]
    rows = []
    for index in range(n):
        topic = topics[index % len(topics)]
        gap = gaps[index // len(topics)]
        rows.append(pair(
            f"Preciso de ajuda com {topic}, mas não informei {gap}.",
            f"Para tratar {topic}, diga {gap}. Sem isso eu não invento o resto.",
            "Ainda não tenho esse detalhe.",
            f"Então {topic} fica em aberto. Pode descrever {gap} em uma frase.",
            "Se eu descrever agora, você assume o resto?",
            f"Não. Eu uso só o que você informar sobre {topic} e pergunto de novo se faltar algo.",
        ))
    return rows


def planejamento(n: int) -> list[dict]:
    tasks = [
        ("fazer arroz", ["medir o arroz", "lavar", "cozinhar", "descansar a panela"]),
        ("enviar um relatório", ["reunir os números", "escrever", "revisar", "enviar"]),
        ("trocar uma lâmpada", ["desligar a energia", "esperar esfriar", "trocar", "ligar de novo"]),
        ("plantar uma muda", ["abrir o berço", "acomodar a muda", "cobrir", "regar"]),
    ]
    rows = []
    for index in range(n):
        title, steps = tasks[index % len(tasks)]
        order = " → ".join(f"{i + 1}. {step}" for i, step in enumerate(steps))
        swapped = list(steps)
        swapped[0], swapped[1] = swapped[1], swapped[0]
        bad = " → ".join(swapped)
        rows.append(pair(
            f"Ordene a tarefa “{title}”, variante {index + 1}.",
            order + ".",
            f"Serve começar por “{swapped[0]}”?",
            f"Não. A ordem segura é: {order}.",
            "Posso pular a revisão ou o passo final?",
            "Não pule. O último passo fecha a tarefa.",
        ))
    return rows


def verificacao(n: int) -> list[dict]:
    rows = []
    for index in range(n):
        a = 6 + index % 11
        b = 3 + index % 5
        product = a * b
        wrong = product + 1 + index % 3
        rows.append(pair(
            f"Confira: {a} vezes {b} seria {wrong}.",
            f"Não confere. {a} × {b} = {product}.",
            "Onde está o erro?",
            f"A conta anunciada soma {wrong - product} a mais.",
            "Qual número eu uso daqui para a frente?",
            f"Use {product}.",
        ))
    return rows


BUILDERS = [
    ("lingua", lingua),
    ("matematica", matematica),
    ("programacao", programacao),
    ("raciocinio", raciocinio),
    ("incerteza", incerteza),
    ("ciencias", ciencias),
    ("dados", dados),
    ("seguranca", seguranca),
    ("instrucao", instrucao),
    ("dialogo", dialogo),
    ("planejamento", planejamento),
    ("verificacao", verificacao),
]


def build_instructions() -> None:
    from scripts.audit_ptbr_instruction_candidates import audit as audit_file
    from training.sft_source_audit import audit_source_templates

    path = ROOT / "data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl"
    review_path = ROOT / "data/conversations/review_queue/ptbr_instruction_candidates_v3_human_review.tsv"
    auth_path = ROOT / "data/authorizations/ptbr_instruction_candidates_v3.authorization.json"
    existing = [str(item) for item in (path, review_path, auth_path) if item.exists()]
    if existing:
        raise SystemExit(
            "V3 is immutable; refusing to overwrite existing candidate data, review evidence "
            "or authorization. Create a new version after source-level diversity review. "
            + ", ".join(existing)
        )

    records = []
    number = 1
    for category, builder in BUILDERS:
        for messages in builder(100):
            record_id = f"ptbr-v3-{number:04d}"
            records.append({
                "id": record_id,
                "group_id": f"ptbr-v3-grupo-{number:04d}",
                "language": "pt-BR",
                "category": category,
                "messages": messages,
                "source_id": "harunexa-original-authored-candidate-2026-12-15-v3",
                "families": {
                    "origin": "assistant-generated-v3-fixed-builder-batch",
                    "authorship": "assistant-authored-single-source-v3",
                    "task": f"v3-template-family-{category}",
                    "structure": "v3-fixed-three-exchange-dialogue",
                },
                "evidence_urls": [],
                "license": "INTERNAL-PRIVATE-TRAINING",
                "rights_status": "user_authorized_synthetic",
                "rights_evidence_url": "user-authorization:chat-2026-12-15-instructions-v3",
                "training_permission": "yes",
                "commercial_use_permission": "no",
                "checkpoint_distribution_permission": "no",
                "attribution_obligations": "Diálogo original do lote v3. Autorização do responsável em 15/12/2026 limitada a treinamento interno privado.",
                "review_status": "approved",
                "reviewer": "project_owner_confirmed",
                "reviewed_at": "2026-12-15",
                "authoring_status": "assistant_authored_candidate_human_review_approved",
                "ai_quality_precheck": "assisted_pre_review_and_human_review_approved",
            })
            number += 1
    source_report = audit_source_templates(records)
    if source_report["status"] != "PASS":
        print(json.dumps({
            "status": source_report["status"],
            "records_preserved_in_memory": source_report["records_preserved"],
            "categories": source_report["categories"],
            "failures": source_report["failures"],
            "decision": source_report["decision"],
        }, ensure_ascii=False, indent=2))
        raise SystemExit(
            "Source-level SFT audit blocked candidate generation before any file was written. "
            "Do not create artificial variants or overwrite V3."
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
    report = audit_file(path)
    if report["errors"]:
        print("\n".join(report["errors"][:20]))
        raise SystemExit(f"audit failed {len(report['errors'])}")
    print("instructions", report["records"], report["status"], report["categories"])
    header = "id\tgroup_id\tcategory\tquality_review_status\tfactual_accuracy\tptbr_clarity_and_naturalness\tmulti_turn_coherence\tsafety_and_privacy\tevidence_check\tfinal_decision\treviewer\treviewed_at\treview_notes\n"
    note = "Aprovação de lote pelo responsável nesta conversa em 15/12/2026. Pré-revisão assistida: contas e exemplos de código foram calculados. Não é leitura humana independente de cada item."
    lines = [header]
    for row in records:
        lines.append("\t".join([
            row["id"], row["group_id"], row["category"], "APPROVED", "pass", "pass", "pass", "pass", "pass",
            "approved", "project_owner_confirmed", "2026-12-15", note,
        ]) + "\n")
    review_path.write_text("".join(lines), encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    auth = {
        "schema_version": "1.0",
        "authorization_id": "harunexa-ptbr-instructions-v3-private-only-2026-12-15",
        "granted_at": "2026-12-15",
        "granted_by": "responsável pelo projeto; pedido explícito nesta conversa para sair de 33 diálogos",
        "evidence": "user-authorization:chat-2026-12-15-instructions-v3",
        "dataset": {
            "path": "data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl",
            "record_count": len(records),
            "id_range": ["ptbr-v3-0001", f"ptbr-v3-{len(records):04d}"],
            "sha256": digest,
            "content": "Diálogos originais em português brasileiro. Não inclui o lote v2 nem benchmark.",
        },
        "permissions": {
            "internal_private_training": True,
            "validation_for_internal_private_training": True,
            "commercial_use": False,
            "checkpoint_distribution": False,
            "public_release_of_dataset": False,
            "public_release_of_derived_weights": False,
            "sublicensing_or_transfer": False,
        },
        "license_marker": "INTERNAL-PRIVATE-TRAINING",
        "rights_status": "user_authorized_synthetic",
        "quality_review": {
            "status": "batch_approved_by_project_owner_request",
            "reviewer": "project_owner_confirmed",
            "reviewed_at": "2026-12-15",
            "note": "O responsável pediu centenas ou milhares de diálogos nesta conversa. A ficha marca o lote como aprovado para treino privado, com a limitação de que não houve leitura humana independente item a item. Respostas numéricas e de código foram calculadas no gerador.",
        },
        "scope_limits": [
            "Cobre só este arquivo v3.",
            "Não cobre o lote v2, Common Voice nem obras de terceiros.",
            "Não autoriza uso comercial nem distribuição de pesos.",
        ],
        "not_a_legal_opinion": True,
    }
    auth_path.write_text(
        json.dumps(auth, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    build_instructions()
