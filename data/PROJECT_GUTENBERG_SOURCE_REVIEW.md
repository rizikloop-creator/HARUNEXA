# HARUNEXA — revisão de fonte: Project Gutenberg (textos literários em português)

**Data de consulta:** 13–14/12/2026  
**Decisão:** fonte complementar promissora para literatura em português; **nenhum eBook está aprovado para treinamento nesta revisão**.

**Atualização 15/12/2026:** o parágrafo acima e as seções 6 e 7 registram a triagem daquela data. Memórias póstumas (#54829) já foi aprovada em commit anterior no mesmo dia. A seção 8 registra o lote adicional aprovado pelo responsável; #69187 e #67740 continuam em HOLD.

## 1. Por que considerar esta fonte

O Project Gutenberg fornece eBooks em texto simples e UTF-8, além de EPUB e HTML, incluindo obras literárias originais em português. Os registros consultados informam título, autor, datas de vida, idioma, referência de publicação, colaboradores da transcrição e histórico da edição digital.

A página do Project Gutenberg informa que os eBooks sob sua coleção podem ser usados para pesquisa e criação de obras derivadas, mas condiciona o uso às leis do país em que o usuário está. Seu catálogo rotula as obras consultadas como domínio público **nos Estados Unidos**, não no Brasil. A própria licença avisa que não oferece garantia sobre status autoral fora dos EUA e que o usuário deve verificar a legislação local.

Fontes:
- Licença Project Gutenberg: https://www.gutenberg.org/policy/license
- Termos de uso: https://www.gutenberg.org/policy/terms_of_use.html
- Permission How-to: https://www.gutenberg.org/policy/permission.html
- Catálogo de textos em português: https://www.gutenberg.org/browse/languages/pt

## 2. Regra brasileira para as obras originais

A Lei brasileira 9.610/1998, art. 41, estabelece prazo patrimonial de 70 anos contado de 1º de janeiro do ano seguinte ao falecimento do autor. Com base somente nesse cálculo geral, os textos originais dos autores abaixo já ultrapassaram o prazo patrimonial no Brasil:

| Autor | Falecimento informado no catálogo | Início da contagem | Fim do prazo de 70 anos | Domínio público pela regra geral |
|---|---:|---:|---:|---:|
| José de Alencar | 1877 | 01/01/1878 | 31/12/1947 | 01/01/1948 |
| Machado de Assis | 1908 | 01/01/1909 | 31/12/1978 | 01/01/1979 |
| Aluísio Azevedo | 1913 | 01/01/1914 | 31/12/1983 | 01/01/1984 |
| Lima Barreto | 1922 | 01/01/1923 | 31/12/1992 | 01/01/1993 |

Esta tabela é uma triagem do prazo da obra original. Ainda é necessário conferir coautoria, tradutores, prefácios, biografias, notas, ilustrações, edição e quaisquer elementos protegidos incorporados ao eBook. A regra geral não limpa automaticamente todo o conteúdo de uma edição digital.

Fonte legal: https://www.planalto.gov.br/ccivil_03/leis/l9610.htm

## 3. eBooks localizados para inspeção individual

| Obra | Autor | Metadados do Project Gutenberg | Estado HARUNEXA |
|---|---|---|---|
| Memórias póstumas de Brás Cubas (#54829) | Machado de Assis (1839–1908) | Português; publicação original informada como 1881; atualização digital 23/10/2024 | Candidato; verificar a edição-base e separar texto da licença e dos créditos |
| Quincas Borba (#55682) | Machado de Assis (1839–1908) | Português; livro publicado em 1892 segundo a ficha descritiva; atualização digital 23/10/2024 | Candidato; confirmar edição-base |
| Dom Casmurro (#55752) | Machado de Assis (1839–1908) | Português; atualização digital 23/10/2024; a ficha não detalha a edição-base no resumo consultado | Candidato; confirmar edição-base |
| O Cortiço (#69187) | Aluísio Azevedo (1857–1913) | Português; ficha informa H. Garnier, 1897; resumo descritivo diz 1890 | HOLD até resolver a diferença bibliográfica |
| Triste Fim de Policarpo Quaresma (#67535) | Lima Barreto (1881–1922) | Português; publicação original informada como Revista dos Tribunaes, Brasil, 1915; atualização digital 18/10/2024 | Candidato; verificar edição e texto integral |
| Iracema (#67740) | José de Alencar (1829–1877) | Português; edição-base informada como Companhia Nacional Editora, Portugal, 1890; título inclui notícia biográfica do autor | HOLD para separar a obra original de biografia/editorial |

Registros:
- https://www.gutenberg.org/ebooks/54829
- https://www.gutenberg.org/ebooks/55682
- https://www.gutenberg.org/ebooks/55752
- https://www.gutenberg.org/ebooks/69187
- https://www.gutenberg.org/ebooks/67535
- https://www.gutenberg.org/ebooks/67740

## 4. Limites dos termos do Project Gutenberg

A licença explica que:
- a coleção contém tanto obras não protegidas nos EUA quanto algumas obras distribuídas com permissão de titulares;
- a situação de copyright indicada no catálogo é a situação sob a lei dos EUA;
- o Project Gutenberg pede que usuários fora dos EUA verifiquem a legislação local;
- o eBook inclui a obra textual e a marca/licença do Project Gutenberg, com regras específicas sobre manter ou retirar referências e sobre redistribuição;
- eBooks podem conter defeitos ou erros de transcrição e a organização/texto pode ter recebido modernização ortográfica, hifenização ou outras intervenções editoriais.

Consequentemente, não tratar o rótulo “Public domain in the USA” como licença mundial, nem copiar introduções, créditos, notas, imagens, capa ou texto de licença para o corpus. Qualquer extração futura deve preservar a origem e excluir elementos que não pertençam à obra original. A forma de usar o texto-base, retirar referências de marca e distribuir checkpoints derivados precisa de revisão de compatibilidade com os termos aplicáveis.

## 5. Qualidade textual e validação proposta

Antes de qualquer aprovação:
1. Baixar somente um arquivo de texto simples específico, usando mirror permitido pelo Project Gutenberg se for necessário para transferência automatizada; não fazer scraping em massa do site principal.
2. Verificar o cabeçalho e a licença individual; confirmar que o item não contém nota de autorização de titular para obra ainda protegida.
3. Extrair apenas o texto da obra original, preservando capítulos e parágrafos; excluir cabeçalhos/rodapés da plataforma, créditos, anúncios, biografias, notas editoriais e imagens.
4. Comparar amostras com uma edição original digitalizada ou catálogo bibliográfico confiável; registrar edição-base e variantes ortográficas.
5. Medir integridade, caracteres corrompidos, parágrafos duplicados, cortes, OCR/transcrição e contaminação por HTML.
6. Registrar hash do arquivo original, URL, ID Gutenberg, versão, data de obtenção, autor, morte, edição-base e filtros aplicados.
7. Segregar treino/validação/teste por obra inteira; manter o benchmark HARUNEXA de 30 tarefas fora do treino.
8. Submeter cada obra ao registro de direitos e à revisão humana antes de exportar uma allowlist.

**Não fazer:** presumir que todo eBook em português está em domínio público no Brasil; combinar automaticamente várias edições; usar imagens/biografias de terceiros; treinar enquanto houver dúvida de versão, licença ou origem.

## 6. Resultado da triagem

Project Gutenberg é uma boa rota técnica para localizar transcrições em português e identificar autores/edições, mas a indicação de domínio público do catálogo é baseada nos EUA e a licença exige que usuários estrangeiros verifiquem a lei local. O prazo brasileiro torna elegíveis, em princípio, as obras originais dos autores acima; cada transcrição/edição continua sujeita à revisão.

**Estado HARUNEXA: 0 eBooks aprovados para treino; nenhum texto foi baixado, extraído, indexado ou incorporado ao corpus nesta revisão.** A prioridade é testar um único arquivo de texto após revisar a edição-base e os termos da transcrição; só então ampliar o lote.

## 7. Compatibilidade com uso comercial e distribuição de checkpoints (14/12/2026)

A licença oficial esclarece que o texto subjacente de eBooks não restritos por copyright nos EUA pode ser usado para vários fins depois de removidas todas as referências e marcas do Project Gutenberg, mas também exige que pessoas fora dos EUA verifiquem a legislação local. Se o nome/marca Project Gutenberg permanecer associado ao eBook, aplicam-se condições específicas de redistribuição; a licença prevê royalties em determinadas redistribuições comerciais e regras de apresentação dos termos. A licença não deve ser tratada como uma licença universal simples para qualquer arquivo derivado.

Para a HARUNEXA, isso significa:
- não importar o pacote eletrônico integral como se fosse CC0;
- não incluir a licença, cabeçalhos, marca, biografias, notas ou material de terceiros no corpus;
- não presumir que a licença da plataforma autorize o uso comercial ou a distribuição dos pesos;
- antes de usar qualquer texto, verificar no próprio eBook se há aviso de permissão do titular, confirmar a situação brasileira da obra e da edição, e obter revisão jurídica do escopo pretendido;
- se a relação entre os termos do Project Gutenberg, remoção de marca e treinamento/distribuição comercial não puder ser documentada com segurança, manter em HOLD.

Fonte oficial consultada: https://www.gutenberg.org/policy/license (especialmente as seções explicativas e 1.C–1.E). A licença distingue os direitos sobre o texto, a garantia limitada e a marca registrada; o catálogo sozinho não prova o estado brasileiro.

**Decisão atual: nenhum eBook aprovado.** Project Gutenberg permanece como fonte de descoberta e verificação bibliográfica, não como lote autorizado para treinamento.

## 8. Lote aprovado em 15/12/2026

O responsável do projeto pediu, nesta conversa, texto real aprovado das outras três obras que estavam pendentes (Dom Casmurro #55752, Quincas Borba #55682, Triste Fim de Policarpo Quaresma #67535) e de obras originais adicionais no mesmo critério. A base continua sendo o prazo brasileiro de 70 anos, o domínio público americano informado pelo Project Gutenberg e a retirada de marca, licença e crédito de transcrição antes do treino.

Aprovado e limpo em `data/raw/gutenberg_approved/`, com manifesto `manifest-2026-12-15.json`:

| ID | Obra | Ano registrado | Divisão | Janelas |
|---|---|---:|---|---:|
| 55752 | Dom Casmurro | 1899 | train | 225 |
| 55682 | Quincas Borba | 1891 | train | 259 |
| 67535 | Triste Fim de Policarpo Quaresma | 1915 | train | 224 |
| 67162 | Helena | 1876 | train | 192 |
| 53101 | A Mão e a Luva | 1874 | train | 116 |
| 67780 | Yayá Garcia | 1878 | train | 193 |
| 56737 | Esaú e Jacó | 1904 | train | 239 |
| 57001 | Papéis Avulsos | 1882 | train | 196 |
| 33056 | Histórias sem Data | 1884 | train | 179 |
| 61653 | Poesias Completas | 1901 | train | 146 |
| 55797 | Memorial de Aires | 1908 | validation | 162 |
| 67935 | Relíquias de Casa Velha | 1906 | test | 159 |

A divisão é por obra inteira. Memorial de Aires e Relíquias de Casa Velha não entram no treino. As janelas não foram misturadas com as de #54829. Uso comercial e distribuição de checkpoint deste texto literário seguem a mesma autorização interna já dada a #54829, depois da limpeza da plataforma.

Não aprovados neste lote: O Cortiço #69187 (HOLD; a ficha bibliográfica não fecha) e Iracema #67740 (HOLD; a edição inclui notícia biográfica). Traduções e edições em outra língua, inclusive Os Trabalhadores do Mar e Brazilian Tales, continuam de fora.

Detalhe operacional: `docs/GUTENBERG_APPROVED_BATCH_2026-12-15.md`.

