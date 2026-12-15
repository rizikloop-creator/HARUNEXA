# Lote Gutenberg aprovado em 15/12/2026

O responsável pediu texto real das três obras que ainda estavam pendentes e de outras obras originais no mesmo critério. Este arquivo registra o que entrou, o que ficou de fora e como o texto foi limpo.

Evidência: `user-authorization:chat-2026-12-15-gutenberg-batch`.

## O que foi aprovado

Treino, obras inteiras:

| ID | Obra | Autor | Ano | Caracteres limpos | Janelas |
|---|---|---|---:|---:|---:|
| 55752 | Dom Casmurro | Machado de Assis | 1899 | 381376 | 225 |
| 55682 | Quincas Borba | Machado de Assis | 1891 | 453922 | 259 |
| 67535 | Triste Fim de Policarpo Quaresma | Lima Barreto | 1915 | 398938 | 224 |
| 67162 | Helena | Machado de Assis | 1876 | 336312 | 192 |
| 53101 | A Mão e a Luva | Machado de Assis | 1874 | 203874 | 116 |
| 67780 | Yayá Garcia | Machado de Assis | 1878 | 330346 | 193 |
| 56737 | Esaú e Jacó | Machado de Assis | 1904 | 415810 | 239 |
| 57001 | Papéis Avulsos | Machado de Assis | 1882 | 322754 | 196 |
| 33056 | Histórias sem Data | Machado de Assis | 1884 | 300238 | 179 |
| 61653 | Poesias Completas | Machado de Assis | 1901 | 253891 | 146 |

Fora do treino, também obras inteiras:

| ID | Obra | Divisão | Caracteres limpos | Janelas |
|---|---|---|---:|---:|
| 55797 | Memorial de Aires | validation | 290378 | 162 |
| 67935 | Relíquias de Casa Velha | test | 278746 | 159 |

Memórias póstumas (#54829) já estava aprovada e não foi rejanelada nem misturada com este lote.

## Limpeza

Cada arquivo veio de `https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt`. Ficou só o miolo entre as marcas START e END. Saiu o parágrafo inicial “Produced by” e as linhas `[Illustration:`. O resultado foi recusado se ainda houvesse “project gutenberg”, gutenberg.org ou o caractere U+FFFD. As janelas têm cerca de 2.000 caracteres, cortadas em fronteira de parágrafo. O `document_id` é o da obra (`gutenberg-{id}`), não o da janela.

Hashes: `data/raw/gutenberg_approved/manifest-2026-12-15.json`.

## Direitos

Prazo brasileiro de 70 anos a partir de 1º de janeiro do ano seguinte à morte: Machado de Assis, 1908; Lima Barreto, 1922. O catálogo do Project Gutenberg marca domínio público nos Estados Unidos. Uso comercial e distribuição de checkpoint deste texto, neste projeto interno, seguem a mesma decisão já registrada para #54829, depois da retirada da marca e da licença da plataforma.

Notas de edição, sem mudar a decisão:

- Quincas Borba permanece com o ano 1891 já registrado na linha pendente. Uma ficha descritiva do Project Gutenberg também citou 1892. É o mesmo eBook #55682, não outra obra.
- A Mão e a Luva conserva a advertência do próprio Machado, de 1907. Ele morreu em 1908.
- Yayá Garcia está com o ano da obra, 1878. O arquivo identifica reimpressão Garnier de 1919. Não restou biografia depois da limpeza.

## O que não entrou

- O Cortiço #69187 continua em HOLD. A ficha bibliográfica não fecha.
- Iracema #67740 continua em HOLD. A edição inclui notícia biográfica.
- Traduções e textos que não são o original em português, inclusive Os Trabalhadores do Mar e Brazilian Tales, continuam de fora.

Isto não é parecer jurídico externo.
