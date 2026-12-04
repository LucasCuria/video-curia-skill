---
name: videos-curia
description: Faz vídeos em motion graphics (MP4, renderizados localmente) dos sistemas da W Gestão de Sistemas — Cúria Online, Cúria Festa, Curia Pay (web e maquininha), Fiel Online e Cúria Zap (chat de autoatendimento no WhatsApp) — com narração em PT-BR, música e o padrão visual da série. Use quando o usuário pedir um vídeo de apresentação ou tutorial de qualquer um desses sistemas, ou para alterar um vídeo já feito.
---

# Vídeos Cúria (padrão da série)

Os scripts prontos estão em `scripts/` (um por vídeo já feito) e as imagens fixas em `base/`. Para um vídeo novo,
copie o script do vídeo mais parecido para a pasta de trabalho e adapte; não comece do zero.

## Regras do usuário (sempre)
- Escreva tudo para o usuário em português do Brasil. "Não cometa erros": confira tudo antes de entregar.
- **Versionamento**: esta skill é um repositório git com remoto no GitHub. Qualquer alteração em arquivos da skill
  (SKILL.md, `scripts/`, `base/`) deve terminar com `git add -A`, `git commit -m "<descrição>"` e `git push`,
  rodados na pasta da skill. Não deixe alteração sem commit e push.
- **Dados de pessoas sempre fictícios**: nomes, CPF (use dígito verificador inválido), telefones (DDD 00),
  e-mails, logins, seriais. Revise cada print antes de usar.
- Diocese: não mostrar, salvo pedido. Dados da **paróquia**: só manter se o usuário disser (no Fiel Online ele pediu
  para manter a Paróquia Santo Expedito como está). No Cúria Zap a gravação era da Paróquia Catedral Maria Mãe da
  Igreja: na 1ª e 2ª versões o nome virou "Paróquia São Judas Tadeu"; na 3ª o usuário mandou usar como exemplo, sem
  anonimizar, a **Paróquia Concatedral Nossa Senhora da Glória** (contato e saudação). O QR Code do Pix continua
  fictício e as telas com endereço e telefone ficaram de fora.
- QR Code real (Pix, link) não vai para o vídeo: gere um fictício do mesmo tamanho (`cv2.QRCodeEncoder`, mesma versão,
  código de exemplo em domínio de exemplo) e confira com `cv2.QRCodeDetector` que ele lê o código fictício.
- Não mostre telas de um produto no vídeo de outro, salvo pedido (no Cúria Zap: "não mostre imagens do Curia Pay").
- **Pix dinâmico gratuito** (vale para todos os produtos: Cúria Online, Zap, Pay, Eventos...): o Pix dinâmico é uma
  cobrança Pix gerada pelo banco parceiro (a **Cresol**) na conta em que a paróquia recebe o dinheiro dos fiéis. Na
  maioria dos bancos a instituição paga uma taxa por Pix recebido (uns R$ 0,10 cada); com a Cúria não há taxa. Sempre
  que o vídeo mostrar Pix, **diga que é gratuito**, numa menção só: a fala aprovada no Cúria Eventos é "E a paróquia
  recebe pelo Pix dinâmico, que é gratuito em parceria com a Cresol: sem taxa por Pix recebido." (o usuário gostou do "sem
  taxa"). Na tela, leve: etiqueta "Gratuito", selo pequeno "GRÁTIS"; taxa riscada e R$ 0,00 "forçou muito". Não
  compare com outros bancos.
  **Cresol junto do Pix dinâmico gratuito** (pedido do usuário em 03/12/2026, vale para todos os vídeos): sempre que
  falar do Pix dinâmico gratuito, a voz diz "Cresol" logo depois do "gratuito" ("...que é gratuito com a Cresol" ou
  "...que é gratuito em parceria com a Cresol", a forma que o usuário pediu no Cúria Festa) e a
  tela escreve "Cresol" e mostra a logo. **Pronúncia: "Cressol"** (som de dois ss); escrito "Cresol" a voz fala
  "Crezol", então no texto da narração escreva **"Cressol"** (só na narração; na tela é sempre "Cresol"). Confira o
  "s" medindo a fricativa (`fricativa.py`): sem vibração grave (surdo) e ~130 ms; o "z" tem grave forte e ~60 ms (no
  Festa Cresol: "Cressol" 140 ms, grave 0,02; "Cresol" grave 0,14). Logo da Cresol: em vetor, `cresol_logo.py` com
  `base/marca/cresol.svg` (o SVG oficial do site da Cresol, horizontal; anel laranja `#F48321`, símbolo e nome verde
  `#025C45`; modos "cor" e "branco", horizontal, vertical ou só o símbolo). A imagem antiga
  (`cresol.png`) foi apagada em 03/12/2026, quando o usuário mandou trocar todas pela logo nova: use sempre o vetor.
  Mostre a marca, mas **sem exagero, para não perder o sentido**. No Cúria Eventos (pedido de 03/12/2026: "SEMPRE q
  falar de pix... coloca a logo da cresol"): etiquetas "Pix dinâmico gratuito" e "Em parceria com a Cresol"; um
  cartão branco "Pix dinâmico gratuito / em parceria com a" + logo vertical da Cresol quando a voz fala do Pix
  (`pix_parceria`, ~22 s); o cartão da paróquia com o rodapé "em parceria com a" + logo (~27 s); e no fechamento a
  etiqueta "Pix dinâmico gratuito" com "Em parceria com a" + logo embaixo das etiquetas. Nada de logo gigante, tela
  só da Cresol ou vinheta do banco.
  **Quem paga usa um Pix comum**: o fiel/participante "paga no Pix", nunca "paga pelo Pix dinâmico" (o usuário corrigiu).
  O Pix dinâmico é do lado da **paróquia**, que recebe por ele: "a paróquia recebe pelo Pix dinâmico, que é gratuito".
- **Cúria Eventos**: a integração com o **Cúria Festa é opcional** (nunca "já vem integrado"); com o Cúria Online é
  direta. Na inscrição o participante paga só no Pix e recebe o ingresso com QR Code (tela, e-mail e ficha em PDF),
  lido pela equipe no "Validador de QR Code" (check-in). A página pública se divulga pelo link ou por um QR Code
  próprio (modal "QR Code da página pública", baixa em SVG/PNG). Roteiro e prints em
  `C:\Curia Online\edits\#\2026\Curia Eventos\` (`roteiro-curia-eventos-apresentacao.md`, `Logo\`, `Prints\`).
- Vídeos **curtos** ("o mais breve possível"); tutoriais até ~1 min; apresentações 30–50 s.
- Voz não muito rápida (o usuário reclamou de vídeo corrido): rate +0% a +8%.
- Formato padrão 1920x1080 @ 60 fps (16:9); vertical (1080x1920) só quando pedir: os scripts que aceitam
  `--vertical` (hoje `festa_maq_video.py`, `maquininha_video.py`, `zap_video.py`, `fiel_video.py` e `eventos_video.py`) ligam `CURIA_VERTICAL=1` antes de importar `curia_video` (W e H trocam) e o
  selo do `curia_marca` vai para o canto de **cima** à direita (embaixo fica o aparelho). Num script sem `--vertical`,
  faça o mesmo: texto em cima, aparelho embaixo no meio, a mesma narração e a mesma trilha.
- **Salve o MP4 na pasta em que o usuário está trabalhando** (o diretório de trabalho da sessão, ex.
  `G:\Meu Drive\Curia Online\edits\#\2026\Curia Festa`), na subpasta certa se ela existir (`Apresentações`,
  `Tutoriais`), com o nome `<sistema>-<assunto>.mp4` (e `-vertical` na versão vertical). Não salve em `~/Downloads`
  nem em outra cópia da pasta (ex. `C:\Curia Online\...`), salvo pedido.
- Organização das apresentações (combinada com o usuário): só a versão final fica à vista, em
  `Apresentações\Horizontal\` (16:9) ou `Apresentações\Vertical\` (9:16); crie a subpasta se faltar. Antes de
  sobrescrever, mova a versão anterior para `Apresentações\Versões antigas\` com o próximo `-vN` livre (nunca deixe
  `-vN` junto das finais). Tutoriais ficam direto em `Tutoriais\`.

## Ambiente (Windows)
- Python 3.14; pycairo, numpy, edge-tts, Pillow, opencv, scipy, faster-whisper. Se faltar pycairo:
  `pip install --target <scratchpad>/pylib pycairo` e rode com `PYTHONPATH=<pylib>`.
- Rode sempre com `PYTHONIOENCODING=utf-8` e `< /dev/null`. Nunca use `python - <<EOF ... < /dev/null` (abre o REPL e
  trava): escreva o script num arquivo.
- Fontes: Gotham (títulos, `curia_video.FAM`), Inter (telas desenhadas), Consolas (códigos), Montserrat. Sem a
  Gotham instalada, o cairo troca por Arial em silêncio: use `cv.FAM = "Montserrat"`.
- Se não houver Python nem ffmpeg no PATH: um Python 3.12 com numpy e Pillow pode existir em
  `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/`; instale o resto com `pip install --target
  <scratchpad>/pylib` (pycairo opencv-python-headless scipy edge-tts faster-whisper) e coloque um ffmpeg (build da
  gyan.dev) numa pasta `bin` do scratchpad, no PATH dos comandos.

## Pipeline
1. **Narração**: `narracao.py` (edge-tts, voz `pt-BR-FranciscaNeural`), uma fala por cena, com o tempo de cada
   palavra em `narracao.json`. Adicione `FALAS_<VIDEO>` e a chave em `FALAS`. "Curia Pay" se escreve "Cúria Pei"
   para a voz falar certo; "Pix ou dinheiro" sai "pixel dinheiro": escreva "no Pix ou em dinheiro". Confira a
   pronúncia transcrevendo com faster-whisper (large-v3, CPU int8); se o PyAV recusar o arquivo
   (`metadata_errors`), decodifique o áudio com o ffmpeg (16 kHz mono float32) e passe o array. Uma palavra que sai
   errada só na transcrição do áudio inteiro (ex.: "aporte" → "veste") pode estar certa: transcreva o trecho sozinho.
   Mas antes confira se o MP3 não veio **cortado**: o edge-tts às vezes encerra o arquivo antes do fim da última
   palavra (na maquininha, "opções" saiu "ops": arquivo de 4,68 s com a palavra terminando em 5,08 s; o usuário
   ouviu). A transcrição do trecho sozinho NÃO pega isso (o whisper completou "Opções"). `narracao.py` agora compara a
   duração do MP3 com o `fim` da última palavra e gera de novo; em falas antigas, confira à mão.
2. **Telas**: prints viram telas planas sem a borda da janela; dados pessoais trocados copiando letras da própria
   print (classe `Linha` em `fiel_telas.py`) ou desenhando por cima. Tirar legenda de vídeo antigo: moda temporal
   por pixel (`maquininha_telas.py`). Texto de **WhatsApp** (Roboto, não instalada): `texto_wa.py` refaz um parágrafo
   com as palavras inteiras copiadas da própria gravação e as letras do nome novo cortadas de outras palavras (cortes
   previstos pela largura das letras no Arial e ajustados na coluna de menos tinta; acento que se perde vem de outra
   letra, ex.: o Ã com o til do Õ de "DOAÇÕES"), quebrando as linhas no limite medido nas quebras originais. Confira
   com recorte ampliado: o parágrafo novo deve ter o mesmo número de linhas (escolha um nome que dê isso).
3. **Vídeo**: cairo desenha quadro a quadro; tudo amarrado às palavras (`WT(fala, palavra)`); renderiza em partes
   paralelas (`multiprocessing`, 6) com ffmpeg libx264 crf 17, junta com concat, áudio AAC 192k.
4. **Áudio**: música sintetizada (96 bpm D–A–Bm–G nas apresentações; 104 bpm G–D–Em–C no Festa), efeitos (whoosh,
   blip, toque, sino), ducking sob a voz, −14 LUFS, true peak ≤ −1,5 dBTP (no MP4: o AAC soma uns 0,1–0,3 dB; no
   Cúria Zap o teto da trilha foi −1,8 para o MP4 ficar em −1,8).
5. **Capa (thumb) — SEMPRE, em todo vídeo e em cada formato** (pedido do usuário: "pra sempre sair com uma thumb
   bonita referente ao assunto do vídeo"). Sem isso a miniatura é o 1º quadro, que é o fundo vazio da abertura.
   - Desenhe uma capa própria em vetor, no padrão da série, **sobre o assunto do vídeo**: o título curto e grande
     (o nome do produto ou do tema), uma frase de apoio, a logo (do produto, ou a vertical da Cúria quando não há
     produto) e um painel com o elemento visual mais forte do vídeo (o aparelho com a tela principal, ou a
     ilustração-chave). Referência: `capa()` em `escala_video.py` (fundo claro, pílula, "O FIM DA ESCALA", 6×1 riscado →
     5×2, painel marinho com a igreja, o "sim" e a semana com as folgas; 16:9 texto à esquerda e painel à direita,
     9:16 empilhado). Letras grandes: a capa é vista pequena.
   - No script: função `capa(c)`, `--thumb ARQ.png` (só grava a capa) e `--capa` (o **1º quadro** do vídeo vira a capa:
     WhatsApp e redes usam esse quadro; passe a flag também para os processos do Pool no `initargs`).
   - Depois do render, **embuta a capa** no MP4 como capa (`attached_pic`, para o Explorer/players) e salve a capa em
     JPG ao lado do vídeo (`<nome>-capa.jpg`, para subir como capa no Instagram/YouTube):
     `ffmpeg -i video.mp4 -i capa.jpg -map 0 -map 1 -c copy -disposition:v:1 attached_pic saida.mp4`.
   - Olhe a capa ampliada antes de renderizar (nada apertado: o usuário notou a seta colada no "5×2").
   - Quando o elemento é um aparelho (maquininha, celular), ponha-o **direto no fundo claro**, sem painel escuro atrás:
     o usuário estranhou o painel marinho na capa do Curia Pay ("pq esse fundo azul atrás da máquina? não entendi").

## Padrão visual
- Abertura clara com o logo se montando (cruz cai, nome aparece) e frase sincronizada com a fala; meio em azul-
  marinho; encerramento claro com logo, frase e etiquetas; transições com faixas (`festa_video.sweep`).
- Aparelho com a tela real: notebook (`base/32.png`) no Cúria Online/Festa/Pay web; maquininha verde no Curia Pay;
  Clover branca da Cresol em vetor (`clover_moldura.py`) nas versões Cresol;
  iPhone em vetor (`base/iphone.png` como referência) no Fiel Online e no Cúria Zap (a moldura do usuário,
  `base/moldura_iphone.png`, tem as mesmas proporções: tela 800x1740, borda 26, aro 9, canto 92, os mesmos botões).
- Gravação de celular Android dentro do iPhone: só a área do app (sem as barras), com a barra de status do iPhone
  desenhada (hora da conversa, sinal, wi-fi, bateria) e o indicador de início embaixo. Para o texto da conversa ficar
  legível, aproxime a câmera (`pose_on` com escala 0,6 a 0,85, o celular pode sair pelas bordas de cima e de baixo);
  a borda direita do celular não pode passar do selo do canto (x 1688) quando ele desce até a borda de baixo (há um
  assert em `zap_video.py`).
- Coluna de texto: pílula (tag), título em 2 linhas, etiquetas com ícone que **saem voando do elemento destacado**.
  Títulos simples e curtos, sem repetir o que as etiquetas já dizem: o usuário trocou "Receba do jeito certo" por
  "Receba pelo cartão, Pix ou dinheiro" e depois, por ser redundante com as etiquetas, por "Receba por:". O título
  pode ter 1 linha (a coluna se ajusta à altura).
- Destaque dourado/ciano deslizando entre elementos, resto da tela escurecido, toque com onda.
- O destaque tem de ficar **em cima do botão** ("está ficando torto, fora do quadrado"): meça o retângulo em cada
  estado da tela, porque os botões podem mudar de lugar quando um é tocado (no Cúria Festa, sem "Parcelas" os botões de
  pagamento vão 37 px para a esquerda), e faça o destaque pular junto. Se a tela rola, meça a rolagem quadro a quadro
  (ela pode passar do ponto e voltar) e faça o destaque seguir (`segue` e `ROLA_PAG` em `festa_maq_video.py`).
- Vídeo gravado no celular: esconda as barras do Android e o teclado (pule a digitação ou monte a tela com o valor
  digitado e a parte de baixo de um quadro sem teclado); corte carregamentos, erros e tempo parado.
- Cores: Cúria Online azul-marinho + laranja; Festa marinho/laranja; Curia Pay `#13284D`/`#3EB9F8`;
  Fiel Online `#0B1650` + dourado `#F0A038`; Cúria Zap: as da logo (marinho `#05144F`, laranja `#F5A23D`), com o
  verde do WhatsApp só em ícone.

## Marca Cúria Online (produtos do Cúria Online)
O Fiel Online e o Cúria Zap são produtos do Cúria Online, e o vídeo precisa deixar isso claro. Use este padrão em todo
vídeo do Fiel Online e do Cúria Zap. Para Cúria Festa e Curia Pay, pergunte ao usuário antes de aplicar.
- **Logo vertical (nova, desde nov/2026)**: a que o usuário mandou para trocar na vinheta (`base/marca/curia_vertical.png`,
  244x310): círculo com anéis laranja e marinho e a estrela vazada, as duas figuras com os braços cruzados embaixo,
  "CURIA", "ONLINE DO BRASIL" e "gestão pastoral e financeira" (em laranja). Sem barra e sem ®. A logo antiga (mãos se
  tocando, tirada da referência) e o `curia_marca.py` dela ficaram em `base/marca/antiga/`.
- **Abertura "Cúria Online apresenta"** (`curia_marca.abertura`, toda em vetor), inspirada nas referências do usuário
  (`ezgif-45934fee14dc3de6.mp4`, em `G:\Meu Drive` ou `~/Downloads`):
  - traços marinho e dourados giram e as duas figuras chegam girando e cruzam os braços num clarão;
  - nascem os anéis (crescendo e girando) e a estrela; uma **onda líquida** azul (`curia_marca.onda`) atravessa a tela
    inteira da esquerda para a direita por cima do nome e "CURIA" aparece atrás dela (máscara suave) enquanto a voz diz
    o nome; sobem "ONLINE DO BRASIL" e, 0,18 s depois, "gestão pastoral e financeira";
  - entra "apresenta"; a logo encolhe e voa para o canto, e só então o logo do produto se monta.
  - A 1ª fala é "Cúria Online apresenta: <produto>."
  - A onda imita a da referência (de 6,4 s a 7,6 s): fita grossa e brilhante, com sombreado suave em malha de Coons
    (`cairo.MeshPattern`, sem emendas) nas cores medidas lá (#0B2550 a #5584B2, brilho #A9BFD6); o corte é uma elipse
    achatada que gira (estreita até um tubo, nunca some); nariz cheio com a ponta esfumada; o rabo se abre em 3 fios
    grossos que ficam para trás, afinam e somem (o fio fica transparente ao afinar, para não virar "arame"); respingos
    sorteados uma vez, com trajetória e rastro próprios. Dura `ONDA_DUR` = 1,15 s.
  - Marcos: `c_onda = WX(ABRE, "cúria") - 0.3` (o nome aparece em `ONDA_REVELA` = 0,24 a 0,64 s depois), com
    `LEAD_A = 1.85` para sobrar tempo às figuras; a onda tem de acabar antes de `voa` (há um assert).
  - O que o usuário recusou: a 1ª fita (faixa marinho chapada, com respingos que tremiam: "seca e dura, sem animação
    clean") e a própria referência em tela cheia no lugar da abertura ("qualidade horrível e lento": 1280x720 a 24 fps
    ampliado). Não use vídeo de referência como imagem; desenhe em vetor.
- **Selo no canto** de baixo à direita do começo ao fim: cartão branco com "UM PRODUTO" e a logo horizontal da
  Cúria, com um brilho de tempos em tempos. Ele não pode tampar o aparelho nem os textos.
- **Bordão no final**: o selo volta para o centro e vira a logo vertical grande, com "Missão de servir a Igreja"
  ("servir a Igreja" em dourado) e um traço dourado embaixo. Escreva sem o "A" no começo: o usuário pediu para
  tirar. A última fala é "Cúria Online: missão de servir a Igreja."
- **Código**: tudo está em `curia_marca.py` (`abertura`, `onda`, `revela`, `selo`, `logo_v`, `aneis`, `ondas`,
  `particulas`, `clarao`, `brilho_logo`). `zap_video.py` e `festa_maq_video.py` mostram como amarrar às falas: funções
  `curia_abertura`, `selo_curia` e `final`, e os marcos `c_*`, `voa`, `zap_in`/`festa_in` e `fim`. `fiel_video.py`
  já usa a abertura nova (LEAD_A 1,85, `c_onda = WX - 0.3`, efeitos da onda líquida), desde 27/11/2026.
- **Máscaras da logo vertical**: prontas em `base/marca/` (`cl_anel_ouro`, `cl_anel_navy`, `cl_estrela`, `cl_navy`,
  `cl_ouro`, `cl_curia`, `cl_sub`, `cl_sub2` e `cl.json`), com a logo horizontal do selo (`curia_h.png`); copie para a
  pasta de imagens do vídeo. **Ao refazer um vídeo antigo (Fiel, Festa), copie as máscaras novas para a pasta dele**:
  as antigas (`cl_barra`...) não servem mais no `curia_marca.py` novo. O símbolo vem da logo do Cúria Zap (mesmo
  desenho, 2,5x mais resolução; escala 0,403 e posição (43, 0) medidas por correlação, diferença média de 0,8%) e os
  três textos vêm da própria vertical, ampliados com as bordas refeitas. Para refazer:
  `python curia_marca.py --vertical base/marca/curia_vertical.png --simbolo base/zap/CURIAZAP.png --horizontal base/marca/curia_h.png --dir PASTA`.
  Cores oficiais (as mesmas dos PNGs): marinho `#05144F` e laranja `#F5A23D`.
- **Duração**: a marca soma uns 6 s; o vídeo com ela continua com no máximo 1 min.
- **Pronúncia**: na transcrição automática, o "a" de "Cúria" às vezes some antes de vogal ("Cure online"). Peça ao
  usuário para ouvir a abertura e o final.

## Cúria Zap (chat de autoatendimento da paróquia no WhatsApp)
- O que o produto faz (bio do usuário): dízimo e outros recebimentos pelo **Pix dinâmico gratuito**, com integração
  total ao Cúria Online; liturgia diária, localização da paróquia, santo do dia, agenda paroquial, convite para
  compartilhar; sem instalar aplicativo, tudo no WhatsApp. O menu do bot (Escolher): Contribuir (dízimo, ofertas e
  doações), Localização, Falar com uma pessoa, Liturgia, Agenda da paróquia, Santo do dia, Convidar amigo; Contribuir
  abre DÍZIMO (identificação do dizimista) e DOAÇÕES (sem CPF).
- Pedidos do usuário na 1ª versão: breve e objetivo; mostrar só o mais importante do bot (não todas as conversas);
  "alfinetada" nos sistemas que só têm uma identidade visual genérica de dízimo; "moldamos para a personalidade da sua paróquia";
  falar da integração com o Cúria Online "conforme as sincronizações, como no Pay" (dizimistas, tipos de oferta e
  recebimentos), mas sem nenhuma tela do Curia Pay.
- Roteiro da 3ª versão (41 s; a 4ª, abaixo, trocou as falas 2, 3 e 5): "Cúria Online apresenta: Cúria Zap." / "Tem sistema de dízimo com
  uma identidade visual genérica, igual para todas as paróquias." (três celulares cinza iguais, desenhados, sem imitar
  nenhum sistema) / "O Cúria Zap atende com o nome e a foto da sua paróquia, direto no WhatsApp, sem instalar
  aplicativo." (câmera perto do contato no alto da conversa, com o destaque na foto e no nome) / "Liturgia diária, santo do dia, agenda e localização da paróquia." (menu) / "E o dízimo e as
  doações pelo Pix dinâmico gratuito, ali mesmo na conversa." (folha Contribuir e QR Code) / "Tudo integrado ao Cúria
  Online: dizimistas, tipos de oferta e recebimentos, sempre sincronizados." (cartão com a logo vertical, linha de
  sincronização) / "Só no Cúria Zap o atendimento tem a identidade da sua paróquia." (na 2ª versão o usuário trocou
  "personalidade" por "identidade"; o destaque fica no contato) / bordão.
- 3ª versão: o usuário achou "cara" informal ("algo mais formal, tipo identidade visual") e pediu: "foque nos dados do
  contato, não no balão do texto". Por isso o destaque (na cena e no final) é só a barra do contato (foto e nome); o
  nome dentro da saudação não tem destaque.
- **4ª versão (04/12/2026, ~43 s, a atual)**, pedidos do usuário: "retire o ataque aos softwares com identidade
  genérica" (saíram a fala e os celulares cinza); "quando for falar do Cúria Zap já no início, quase igual à fala do
  final, pra ficar chiclete"; Pix sempre ligado à Cresol; "adicionar a parceria no começo e fim também"; capa; "deixa
  o final mostrando 1,5 segundos mais tempo pro pessoal conseguir ler" (`GAP_F` 0,45 → 1,95 e `K["fim"]` =
  `FIM["T"] - 0.33`); "não é pra fazer com fundo laranja ainda" (o "Estilo Cresol" não vale aqui: fundo claro e
  marinho de sempre; depois ele pediu a versão Cresol, abaixo). Falas 2, 3 e 5 novas (as outras iguais; copie `narracao_zap` e gere com `--so 2,3,5`):
  - "Só o Cúria Zap dá a identidade visual da sua paróquia." (com "dá", como o usuário escreveu: ele recusou o "tem",
    que ecoava a frase do fim). Cena: o logo do Zap sobe (`zap_sobe`) e a frase entra embaixo palavra por palavra
    (`frase_chiclete`, "identidade visual da sua paróquia" em laranja, traço no fim), com "Em parceria com" + logo da
    Cresol embaixo (`parceria`, como no Cúria Festa); a varredura leva tudo para o marinho.
  - "Ele atende com o nome e a foto da paróquia, direto no WhatsApp, sem instalar aplicativo."
  - "E o dízimo e as doações ali mesmo na conversa, pelo Pix dinâmico, que é gratuito em parceria com a Cressol: sem
    taxa por Pix recebido." (o "s" de "Cressol" conferido com `fricativa.py`: surdo, igual ao do Eventos). A mensagem
    do Pix chega em "conversa", o destaque vai da mensagem ao QR Code em "Pix"; a seção é "Direto na conversa" (título
    de 1 linha, para caber 4 etiquetas no 9:16): "Dízimo e doações", "Pix dinâmico gratuito" com o símbolo da Cresol
    no círculo (`icon("cresol")`), etiqueta branca "Em parceria com" + logo (`chip_parceria`, em "Cressol") e "Sem
    taxa por Pix recebido".
  - Fim: "Em parceria com" + Cresol embaixo da frase do Zap e embaixo do bordão da Cúria.
  - Capa (`capa`, `--thumb`/`--capa`): fundo claro, logo do Zap, pílula "ATENDIMENTO NO WHATSAPP", a frase chiclete
    grande, etiqueta "Pix dinâmico gratuito" (símbolo da Cresol), "Em parceria com" + Cresol e o celular direto no
    fundo com o contato em destaque. `--imagens` precisa de `cresol.svg` (de `base/marca/`) e, com `--cresol`, de
  `zap_branca.png` (de `base/zap/`).
  - Entrega: `Apresentações\Horizontal\curia-zap-apresentacao.mp4` e
    `Apresentações\Vertical\curia-zap-apresentacao-vertical.mp4` (cada um com `-capa.jpg`), na pasta do projeto
    (`Documents\e\Curia Zap`); a versão anterior em `Versões antigas\`.
- **Versão Cresol** (`--cresol`, 04/12/2026, "agora faz a versão com fundo laranja da Cresol"): a 4ª versão no
  Estilo Cresol, com a mesma narração (`narracao_zap4`) e os mesmos tempos. O laranja (`m_hi` → `m_lo`) abre em círculo
  no logo do Zap (`zap_in` − 0,25 s, `LAR_D` 0,7 s) e vai até o encerramento da Cúria (`fim`), quando o claro volta em
  círculo a partir da logo da Cúria (`bg`/`bg_cor`/`escuro_now`). No laranja entra a **logo branca oficial do Zap**
  (`base/zap/zap_branca.png`, do usuário, 2374x1149, com "Chat de Autoatendimento" e os dois balões vazados): ela tem
  o mesmo desenho da colorida, então reduzida a 1272x616 cai no quadro do `ZGEO`, e cada pixel vai para a parte da
  colorida mais próxima (`carrega_zap_branca`), para ela se montar igual (`zap_logo_branca`). Recusadas: a colorida
  pintada de branco ("distorcida") e uma branca sem o subtítulo ("essa logo na real"). A frase chiclete e a do fim em branco e
  creme `m_clara`; pílulas verdes; etiquetas brancas; "Em parceria com" + Cresol branca (`parceria(..., escuro=True)`)
  na abertura e no fim do Zap (no bordão da Cúria, que é claro, fica em cores). Na seção do Pix a etiqueta "Pix
  dinâmico gratuito" leva o ícone do Pix em verde, porque a etiqueta "Em parceria com" + logo já está no quadro.
  Faixas verde/laranja; anéis e brilhos creme; na integração, os pontos da linha em verde e branco. Capa própria
  (`capa_cresol`): laranja, logo branca, pílula verde, título branco e creme, etiqueta, parceria branca e o celular
  sobre um brilho `m_hi` com arcos creme. `CRESOL` só é ligado pelo `main`/`_init` (o `eventos_video` importa este
  módulo e tem o seu próprio `--cresol`). Entregas: `Apresentações\Horizontal\curia-zap-apresentacao-cresol.mp4` e
  `Apresentações\Vertical\curia-zap-apresentacao-cresol-vertical.mp4` (cada um com `-capa.jpg`).
- Contato: `base/zap/contato.png` é o print do usuário (447x79, WhatsApp no computador) com a foto e o nome.
  `zap_telas.py --foto contato.png` troca o avatar (círculo do print ampliado para o do WhatsApp, 51 px) e o nome
  (Arial, a mais parecida com a Roboto entre as fontes instaladas; 20 px estreitado para caber até os três pontinhos).
  A saudação diz "assistente digital da CONCATEDRAL NOSSA SENHORA DA GLÓRIA." (texto do usuário): as letras vêm da
  gravação; o N vem de "Nessa" no balão da liturgia (126 s) e o H, que não aparece em nenhum balão, é montado com duas
  hastes do I e a barra do meio do E (`faz_H`).
- Versão vertical para o Reels (`zap_video.py --vertical`, pedido do usuário; salva na pasta do projeto como
  `curia-zap-apresentacao-vertical.mp4`): texto de y 200 para baixo (abaixo do selo do canto de cima, à esquerda em
  x 90), celular embaixo no meio com o topo da moldura em y 830 (`V_TOPO`): perto do contato (escala 1,0) na cena da
  identidade, a tela inteira (0,62) no menu, na contribuição e no Pix; na integração o cartão do Cúria Online fica em
  cima à esquerda, as etiquetas à direita dele e o celular pequeno embaixo, com a linha de sincronização subindo do
  celular ao cartão; a frase da alfinetada e a do fim em três linhas. Um assert para se o texto de uma seção chegar no
  celular.
- Gravação usada: `WhatsApp Video 2026-11-26 at 13.40.30.mp4` (576x1280, VFR, tema escuro). Quadros: 15,05 s (só o
  "Oi"), 16,50 (saudação), 18,60 (menu), 28,90 (Contribuir marcado), 37,50 e 39,70 (folha Contribuir), 74,96 (Pix com
  o QR).
- Pronúncia: escrita certa, a voz diz "**dezimistas**" (o usuário reclamou: tem de ser com i). Escreva
  "**djizimistas**" na fala (o vídeo mostra "Dizimistas"); "dizzimistas" e "díizimistas" não resolvem, "dizi-mistas" e
  "dí zimistas" também saem certos mas podem criar pausa. Vale para qualquer vídeo que diga "dizimistas" (a
  maquininha diz, na fala 7).

## Cúria Eventos (site de inscrições de eventos e retiros)
- 1ª versão (03/12/2026, `eventos_video.py`, 16:9, ~54 s; a fala 5 ganhou "com a Cresol" no mesmo dia) do roteiro v6 aprovado ("ta ok"), em
  `C:\Curia Online\edits\#\2026\Curia Eventos\roteiro-curia-eventos-apresentacao.md`. Narração `--video eventos`
  (rate +3%; `--so 5` regera só a fala 5). Duas falas foram escritas diferente do roteiro só pela pronúncia: "...a paróquia cria tudo no Cúria
  Eventos, em poucos passos." e "Cúria Eventos. Inscrição, pagamento e presença num só lugar." (avisar o usuário).
- Cenas: marca Cúria Online e o logo do Eventos se montando (a cruz cai, "curia" entra, as letras de EVENTOS saltam, o
  subtítulo sobe); Novo Evento no notebook (os tipos acendem com a fala, o título é digitado, os 6 passos se
  completam); editor da página pública (Elegante → Convite, cores, foto, texto, prévia no celular); modal "QR Code da
  página pública" e o iPhone lendo o QR com a câmera → página Convite → formulário → pagamento só PIX → QR do Pix →
  "Inscrição Confirmada!"; o valor voa até o cartão da paróquia ("+ R$ 185,00 recebido" e selo pequeno GRÁTIS;
  etiquetas "Pix dinâmico Cresol" e "Gratuito"; o cartão cresce com o rodapé "Pix dinâmico" + logo da Cresol); o celular rola até o QR de entrada, a ficha em PDF sai dele e o QR voa até
  o Validador ("Check-in realizado"); painel contando e os relatórios em leque com PDF e Excel acendendo; integração
  (Cúria Online direto; Cúria Festa com a pílula "Opcional" e os produtos da festa); encerramento claro e bordão.
- Página pública de exemplo: a do acampamento, anonimizada mas **mantendo acampamento** (pedido do usuário), com a arte
  desenhada (barraca, pinheiros, fogueira). Dados: Acampamento Jovem 2027, Paróquia São Judas Tadeu, Sítio Bom Pastor,
  Ana Beatriz Souza, ana.souza@exemplo.com, (00) 98765-4321, CPF 123.456.789-00, inscrição EVJ7K2Q9, R$ 150,00 +
  camiseta R$ 35,00 = R$ 185,00 (o roteiro dizia R$ 150,00 no cartão da paróquia; ela recebe o total). QR Codes em
  exemplo.com.br, conferidos com o leitor.
- Arquivos prontos: `base/eventos/telas/` (web_*.png e telas.json de `eventos_telas.py`; ev_*.png e ev_logo.json, o
  logo em partes, 2400x741, k=3) e `base/eventos/narracao/`. Para `--imagens`, junte numa pasta `base/marca/*`,
  `base/15.png`, `base/32.png` e `base/eventos/telas/*` (a logo da Cresol vem de `base/marca/cresol.svg`). Entrega em
  `Apresentações\Horizontal\curia-eventos-apresentacao.mp4` (com `-capa.jpg`).
- Parceria Cresol (03/12/2026): fala 5 "...que é gratuito em parceria com a Cressol: sem taxa por Pix recebido.";
  cartão `pix_parceria` e rodapé no cartão da paróquia (ver a regra do Pix dinâmico); o fechamento do produto fica
  `SEGURA_FIM` = 2 s a mais na tela ("deixar mais tempo nesta tela pro pessoal ler"). Vídeo com ~56 s.
- **Vertical** (`--vertical`, `Apresentações\Vertical\curia-eventos-apresentacao-vertical.mp4`): as cenas de
  notebook e celular são o palco 16:9 desenhado em escala (`palco()`: `PALCO_S` 0,88, centro (1288, 550) do 16:9 em
  (W/2, `PALCO_Y` 1250)); o texto da seção fica nativo em cima (título 74 px); a integração vira uma coluna (Cúria
  Online, Eventos, Festa); no fechamento as etiquetas vão uma por linha. Selo em cima à direita.
- **Versão Cresol** (`--cresol`, 04/12/2026, "faca uma versao horizontal e vertical, pra versao cresol"): o Estilo
  Cresol do Curia Pay maquininha. Laranja (`m_hi` → `m_lo`) abrindo em círculo a partir da logo do Eventos e o claro
  voltando em círculo no bordão da Cúria; logo do Eventos branca (`EV_NAVY = EV_LARANJA` = branco), títulos brancos,
  "num só lugar" e textos de apoio em creme `m_clara`, etiquetas brancas, pílulas verdes (`m_cresolg` →
  `m_cresolg2`), faixas verde/laranja; no fechamento "Em parceria com a" + logo da Cresol **branca**. A etiqueta "Em
  parceria com a Cresol" leva um check verde no lugar do símbolo da Cresol (o cartão ao lado já mostra a logo: não
  repetir no mesmo quadro). Capa própria (`capa_cresol`): logo branca, pílula verde "INSCRIÇÕES ONLINE", "Inscrição,
  / Pix e check-in / num só lugar", etiqueta "Pix dinâmico gratuito", "Em parceria com a" + Cresol branca, iPhone com
  a página pública sobre um brilho `m_hi` e o cartão "Inscrição confirmada"; no 9:16 tudo empilhado e o iPhone
  embaixo à direita. Narração e tempos iguais aos da versão normal. Entregas:
  `Apresentações\Horizontal\curia-eventos-apresentacao-cresol.mp4` e
  `Apresentações\Vertical\curia-eventos-apresentacao-cresol-vertical.mp4` (cada um com `-capa.jpg`). Comando:
  `eventos_video.py --cresol [--vertical] --imagens PASTA --vo base/eventos/narracao --out X.mp4 --workers 6 --capa`
  (`--thumb capa.png` grava só a capa).

## Conferência antes de entregar
- Capa: o 1º quadro do MP4 é a capa, a capa está embutida (`ffprobe` mostra o stream `attached_pic`) e o JPG está na
  pasta, em cada formato.
- ffprobe: quadros decodificados = soma das partes; duração.
- ebur128: −14 LUFS e pico.
- Emendas entre partes sem salto; folha de quadros extraídos do MP4 olhada inteira.
- Recortes ampliados das áreas com dados trocados.
- Transcrição do áudio final.
- Diga ao usuário que você não consegue ouvir o áudio.

## Scripts de referência
- `curia_video.py`: base, com as funções comuns.
- `apresentacao_video.py`: apresentação do Cúria Online.
- `festa_video.py`, `relatorios_video.py`, `estoque_video.py`, `exportacao_video.py`: tutoriais do Cúria Festa.
- `pay_video.py` e `anonimizar_pay.py`: Curia Pay web.
- `maquininha_video.py` e `maquininha_telas.py`: Curia Pay na maquininha. Desde a 2ª versão tem a marca Cúria Online;
  na 3ª (nov/2026), a logo vertical nova e o **Pix gratuito** (pedido do usuário: fala "dinheiro ou Pix, que é
  gratuito", etiqueta "Pix gratuito", selo "GRÁTIS" no QR Code e "Pix gratuito e cartões" no fim). Narração
  `--video maquininha3 --rate +0%`. As telas prontas estão em `base/maquininha/` (para `--imagens`, junte as máscaras
  de `base/marca/`; `--base` precisa de `32.png` e `5.png`). Entrega em
  `C:\Curia Online\edits\#\2026\Curia Pay\Apresentações\Horizontal\curia-pay-maquininha.mp4` (as anteriores em `Versões antigas\`).
  Versão vertical para o Reels (`--vertical`, `Apresentações\Vertical\curia-pay-maquininha-vertical.mp4`): texto da seção em cima à esquerda
  (topo 150, título 64 px, etiquetas a cada 78 px) e a maquininha embaixo, inteira na largura (`vpose(escala, topo)`:
  o topo da moldura logo abaixo do texto, de 700 a 860 conforme o número de etiquetas, escala 0,66–0,73, o elemento
  destacado sempre acima de y 1890); as formas de pagamento à direita do título (x ~870, 78%); na confirmação a
  maquininha fica mais baixa para a segunda via subir sem cobrir as etiquetas; na integração o notebook embaixo do
  título (40, 390, 0,5), as etiquetas empilhadas à esquerda e a maquininha menor embaixo à direita, ligada à base do
  notebook. Confira com `--checa-selo` (o selo fica em cima à direita).
  **4ª versão, Cresol** (03/12/2026, horizontal e vertical, ~51 s): pedido do usuário: "sempre que for falar PIX
  vincule isso à Cresol" e trocar a maquininha da Stone pela **Clover da Cresol**, com toques de laranja "sem exagerar".
  - Narração `--video maquininha5 --rate +0%`: só a 5ª fala muda, e o usuário ditou o texto: "...dinheiro ou Pix
    dinâmico, que é gratuito em parceria com a Cressol, e envie o comprovante pelo WhatsApp". O usuário tirou o
    "direto na conta e sem taxas" da `maquininha4`. O "s" de "Cressol" foi conferido com `fricativa.py` (130 ms,
    surdo). A narração pronta está em `base/maquininha_cresol/narracao_maq5/`.
  - Moldura: a **mesma Clover 3D do Cúria Festa** (`base/festa_cresol/moldura.png` e `tela.json`, de
    `clover_moldura.py`). O usuário recusou a que eu fiz à parte ("não está 3D", "clover são folhas, não quadrados",
    o símbolo da Cresol saindo do fundo) e mandou usar essa. O `load_assets` lê do `tela.json` o `centro`, a caixa da
    tela e o `papel` (a segunda via sai pela impressora de cima, como na Clover de verdade). As poses da Stone servem.
  - Tela:
    - a etiqueta "Pix dinâmico gratuito" entra na palavra "Pix";
    - um 4º cartão, com a logo da Cresol, fica abaixo do QR (`tile_cresol`) e entra em "Cressol";
    - no fim, as etiquetas (com "Pix gratuito e cartões") e embaixo **"Em parceria com" + a logo da Cresol**
      (`parceria()`), como no Cúria Festa. O usuário pediu essa linha depois de ver "Pix [logo] e cartões".
    - Para pôr a logo dentro de uma etiqueta, escreva `{cresol}` (`CRESOL_TAG`) no texto do `chip`: `lab_w` e
      `lab_draw` desenham a logo com 1,5x a altura da fonte. A capa vertical usa isso.
  - Cores: "deixa o fundo laranja o vídeo todo, sem forçar muito". O miolo ficou no laranja do Cúria Festa Cresol,
    em vez do azul-marinho: `m_hi` `#F9A04A` → `m_lo` `#D45F0C`.
    - etiquetas brancas (`light=True`) e pílulas no verde da Cresol (`m_cresolg` → `m_cresolg2`);
    - brilho e anéis claros, e as faixas das transições em verde e laranja;
    - depois o usuário pediu "a partir do curia pay já pode colocar essa cor de fundo": o laranja abre em círculo a
      partir da logo do Curia Pay (`pay_in` − 0,25 s, `LAR_D` 0,7 s) e vai até o encerramento da marca (`fim`), quando
      o claro volta em círculo a partir da logo da Cúria. Só a vinheta "Cúria Online apresenta" e o encerramento da
      marca ficam claros. Sobre o laranja: logo do Curia Pay e da Cresol em branco (`branco=True`), títulos brancos e
      texto de apoio em `m_clara` `#FFF1E2`; a capa também é laranja (pílula verde).
  - Logo da Cresol em partes (`cresol_marca.png`, `cresol_nome.png` e `cresol.json`) em `base/maquininha_cresol/`.
    Para `--imagens`, junte `base/maquininha/*`, as máscaras de `base/marca/`, `base/maquininha_cresol/*.png|json` e,
    por cima, a moldura e o `tela.json` de `base/festa_cresol/`.
  - Capa (`capa()`, `--thumb`, `--capa`): fundo laranja (era claro) **sem painel atrás da maquininha** (o usuário estranhou o painel
    azul: "pq esse fundo azul atrás da máquina?"). Tem a logo do Curia Pay, a pílula verde "MAQUININHA DA PARÓQUIA",
    "A maquininha / inteligente", "para a gestão da sua paróquia" e a etiqueta "Pix dinâmico
    gratuito". No 16:9 vem embaixo "Em parceria com" + a logo da Cresol; no 9:16, a etiqueta leva a logo dentro. A Clover fica na tela inicial com brilho e arcos laranja, que somem antes dos textos.
    No 9:16 tudo fica empilhado, com o cartão da Cresol no canto.
- `fiel_video.py` e `fiel_telas.py`: Fiel Online, com iPhone, igreja, QR Code, app de banco genérico e a marca
  Cúria Online. A narração é `--video fiel2`: as falas 3 a 11 são as 2 a 10 da `fiel` (regerar as 12 com `--rate +0%`
  dá a mesma narração: a trilha bate com a do vídeo antigo com atraso zero). As prints originais (61 a 73) se perderam;
  o render antigo usou a Gotham (hoje só há a Montserrat). Para trocar só a vinheta do MP4 pronto
  (`C:\Curia Online\edits\#\2026\Fiel Online\Apresentações\Horizontal\fiel-online-tutorial.mp4`): `fiel_emenda.py` (extrai a tela
  do celular do quadro antigo, renderiza abertura e encerramento no tempo antigo − 0,2 s, pega o miolo do MP4 antigo
  atrasado 12 quadros, funde as emendas e, no fim, a coluna de texto em Gotham vem do antigo; trilha nova de
  `fiel_video.py --audio`). O `logo_fiel.png` da `base/` tem fundo transparente: ponha sobre branco antes de usar.
  **Telas refeitas do vídeo (27/11/2026)**: `base/fiel/prints_fiel` (para `--imagens`; já com a marca nova, o logo
  sobre branco e o `telas.json` com a matriz do QR lida da placa) e `base/fiel/narracao_fiel2` (para `--vo`). Saíram
  do MP4 16:9 com `fiel_extrai_telas.py` (cada quadro desentortado pela pose conhecida; o véu e os anéis dos
  destaques e o reflexo são renderizados e tirados; média ponderada dos quadros em que a tela está parada; zero onde
  passou etiqueta, cursor ou vetor) e `fiel_monta_telas.py` (fundos desfocados, modal e folhas como camadas, CPF
  digitado, botão ativo, cadastro preenchido; Nome e Sobrenome vazios vêm do campo Nome da Mãe). Ficam ~1,2x mais
  macias que as prints, o suficiente para o vertical. Com elas o `fiel_video.py` renderiza tudo de novo (com a
  Montserrat). Vertical: `--vertical` (celular fixo embaixo, `V_POSE` escala 0,62, sem os zooms; a igreja do 16:9
  ampliada `CH_S` com a placa no meio, atrás do celular; a câmera do celular usa as poses do 16:9, `POSE16`; texto em
  cima, etiquetas a cada 72 px e os passos do cadastro numa linha própria) e `--trilha` para reaproveitar a trilha do
  16:9. Entrega em `Apresentações\Vertical\fiel-online-tutorial-vertical.mp4`.
  **Parceria Cresol (04/12/2026, sem o fundo laranja: "não fazer com fundo laranja ainda")**: narração
  `--video fiel4` em `base/fiel/narracao_fiel4` (a fala 7 ganhou "E a paróquia recebe direto na conta pelo Pix
  dinâmico, que é gratuito em parceria com a Cressol", dita com o Pix pago na tela; o `fiel_video.py` liga tudo da
  Cresol sozinho quando a fala 7 tem "Cressol"; o vídeo foi de 58,5 para ~64 s). Na tela: a etiqueta "Pix dinâmico
  gratuito" + a logo num cartãozinho branco (`{cresol}` no fim do rótulo; pulsa quando a voz diz "Cresol"), e
  "Em parceria com" + a logo em cores (`parceria()`) embaixo da abertura do Fiel Online e embaixo das etiquetas do
  encerramento. **Tela de aprovação**: o usuário pediu para trocar "Dízimo indisponível" ("prejudica nossa marca")
  por algo como "Aguardando confirmação": `fiel_aprovacao.py` refaz `aprovacao.png` a partir de
  `aprovacao_original.png` (relógio azul no lugar do triângulo, título em Montserrat SemiBold; o texto de baixo fica).
  Capa: `capa()`, `--thumb` e `--capa` (fundo claro, "Contribuir ficou mais fácil", celular com a página da paróquia).
  **Versão Cresol** (`--cresol`, 04/12/2026, "agora faz ele com fundo laranja"): a mesma narração (`narracao_fiel4`)
  e os mesmos tempos no Estilo Cresol. O laranja (`GRAD_N` com `m_hi` → `m_lo`) se abre em círculo no meio do logo
  do Fiel Online (`fiel_in` − 0,25 s, `LAR_D` 0,7 s, `lar_centro`) e vai até `fim`, quando o claro volta em círculo
  a partir da logo da Cúria (`fim_centro`). A igreja (cena "Na missa") continua como é, com o véu claro; o miolo e
  o encerramento do Fiel ficam no laranja. Logo do Fiel branca (`fiel_logo(..., branco=True)`), frases em branco e
  creme (`TX_INK`/`TX_SUB`), etiquetas brancas, pílulas verdes, brilhos e anéis creme (`CREME`), faixas
  verde/laranja, "Em parceria com" + Cresol branca (`parceria(..., escuro=True)`). Capa laranja com a logo branca,
  pílula verde e o celular sobre um brilho `m_hi`. Entregas: `Apresentações\Horizontal\fiel-online-tutorial-cresol.mp4`
  e `Apresentações\Vertical\fiel-online-tutorial-cresol-vertical.mp4` (cada um com `-capa.jpg`).
- `curia_marca.py`: a marca Cúria Online (logo vertical nova, abertura, selo e bordão; monta as máscaras).
- `escala_video.py`: **informativo do Cúria Online sem produto** (30/11/2026): o fim da escala 6x1 (EC nº 141/2026)
  na paróquia, a partir do Word de perguntas e respostas do usuário (18 perguntas agrupadas em 10 cenas, ~1min48).
  Tudo em vetor, sem telas: abertura "Cúria Online apresenta", título "O fim da escala" com o 6×1 riscado virando
  5×2, dez cenas em marinho (pílula numerada "01 · TEMA", pergunta como título, respostas em etiquetas que saem da
  ilustração, nota pequena opcional, barra de progresso de 10 traços no alto) e o bordão. O selo do canto é só a
  logo horizontal (sem "UM PRODUTO"). Reaproveita `zap_video.chip`/`icon` (troca `zv.icon` para somar ícones).
  Narração `--video escala --rate +5%`; rode com `PYTHONPATH="<pylib>;<scripts da skill>"`; `--imagens` = as
  máscaras de `base/marca/`. Entrega na pasta de trabalho como `curia-online-fim-da-escala-6x1.mp4`.
  A EC é promulgada pelo Congresso (não "sancionada"): o vídeo fala só em "Emenda Constitucional 141".
  **2ª versão** (feedback da revisora, Katia: "achei muito rápido", "juntou perguntas", "eles terão que assimilar"):
  narração `--video escala2 --rate +0%`, cada pergunta dita em voz alta antes da resposta, falas como **listas de
  frases** unidas com pausa (`narracao.frases`, 0,55 s depois de "?" e 0,7 s nas outras), 1,3 s entre as cenas e a
  última cena 1 s parada antes do fim (~2min55). Pedidos de conteúdo: "Sim, vale para as igrejas que possuem
  empregados contratados pelo regime da CLT"; as 40 horas já em 2026 são **opcionais** ("se quiser, a paróquia pode
  optar": há sindicatos que não querem que vá direto); jornada reduzida **mantém as horas mas tem as duas folgas**;
  a semana dos dias (cenas 2 e 5) maior ("dar zoom"). A 1ª versão ficou em `Versões antigas\...-v1.mp4`.
  Público: paróquias de todas as dioceses e também as redes sociais (candidato a versão vertical).
  **3ª versão** ("tô achando longe e desproporcional", "deixar mais próximo com zoom", e o usuário: "pode aumentar
  de fato o tamanho"): as ilustrações são desenhadas no espaço antigo e ampliadas `ILU_K` 1,25 em volta de `ILU_C`
  (1395, 530); coluna com título até 100 px, etiquetas 37 px (altura 90), notas 27 px; `confere_coluna()` barra
  etiqueta ou nota que passe de x 905. Com a ampliação, nada da ilustração pode ficar em x > 1534 e y > 870 no espaço
  antigo (é onde o selo cai). Também tirou "inclusive o piso" do salário (pedido da Katia). **Prefira já começar
  assim: elementos grandes, que ocupem a tela; a revisora achou pequeno o que parecia equilibrado no computador.**
  **4ª versão** (o usuário: "achei muito pausado e meio lento... achar um equilíbrio"): narração
  `--video escala3 --rate +7%` (mesmo texto, pausas 0,35 s depois de "?" e 0,45 s nas outras), 0,9 s entre as cenas,
  última cena 0,6 s parada (~2min37). Ritmo de referência para informativo em perguntas e respostas: 1min48 (+5%,
  sem pausas, perguntas juntas) foi rápido demais; 2min55 (+0%, pausas 0,55/0,7, 1,3 s entre cenas) lento demais.
  **Vertical** (`--vertical`, `curia-online-fim-da-escala-6x1-vertical.mp4`, mesma narração e trilha): selo em cima à
  direita, texto da cena a partir de y 185 (assert se passar de 1000) e a ilustração no espaço livre embaixo, por cena:
  escala `min(1,18, livre/680)` (as ilustrações têm ~680 de altura no espaço antigo, topo em y 190) e centralizada
  quando sobra; título com o 6×1 → 5×2 a 0,95 no meio da altura; abertura e bordão com `CL_TOPO` 560/590.
- `eventos_video.py`, `eventos_vetor.py`, `eventos_telas.py`: apresentação do Cúria Eventos (ver a seção dele).
  `eventos_telas.py` anonimiza as prints (topo e barra lateral como "Usuário", sem diocese, números do painel em
  branco) e separa o logo em partes; `eventos_vetor.py` desenha em vetor, com dados fictícios, as telas do celular
  (página Convite, formulário, pagamento, Pix, confirmação de 3600 px que rola), a ficha em PDF, a prévia do editor, o
  modal do QR e o Validador; `eventos_video.py` monta o vídeo: notebook (32.png) com câmera por página
  (`CAMS`, `PAGES`), iPhone em vetor com a moldura do Zap, destaques dourados na página (`WTRACKS`) e no celular
  (`FTRACKS`), etiquetas `zv.chip` que saem do elemento destacado (`zv.icon` trocado para somar os ícones de
  `eventos_vetor.ic`). `--capa`, `--thumb`, `--stills` e `--audio` como nos outros.
- `zap_video.py`, `zap_telas.py`, `texto_wa.py`, `zap_logo.py`: apresentação do Cúria Zap (WhatsApp no iPhone em
  vetor, alfinetada, integração com o Cúria Online, marca). `zap_telas.py` prepara as telas da gravação (contato e
  saudação com a paróquia do exemplo, QR fictício, folhas e balão como camadas); `zap_logo.py` separa a logo do Zap em partes
  (`base/zap/`: símbolo, "curia", "zap", balões, "Chat de Autoatendimento"; os três pontos do balão "digitam").
  Narração `--video zap --rate +5%`.
- `festa_maq_video.py`, `festa_maq_telas.py`, `festa_maq_comum.py`: apresentação do app do Cúria Festa na maquininha
  com o vídeo gravado no celular dentro da moldura (sem as barras do Android e sem teclado), marca Cúria Online e a
  integração com a web. Narração `--video festa_maq`. Desde a 2ª versão o caixa fala só "abertura, sangria, aporte e
  fechamento" (sem a diferença); na 3ª a abertura voltou a ser a vetorial, com a onda líquida nova. Na 4ª (27/11/2026)
  só a vinheta mudou: logo vertical nova (máscaras de `base/marca/` no lugar das antigas `cl_barra`...), com as
  posições do Zap (`CL_TOPO` 120, `CL_FIM_TOPO` 140, "apresenta" +78, bordão +92); e saiu a versão vertical
  (`--vertical`). Telas prontas e narração em `base/festa_maq/` (`prints_festa_maq` para `--imagens`,
  `narracao_festa_maq` para `--vo`). Entrega em `<pasta de trabalho>\Apresentações\Horizontal\curia-festa-maquininha.mp4` e
  `Apresentações\Vertical\curia-festa-maquininha-vertical.mp4` (as anteriores em `Apresentações\Versões antigas\`).
  **Versão Cresol** (`--cresol`, 03/12/2026; ~49,6 s), pedida pelo usuário: "uma versão mais voltada pra Cresol",
  parceira do Cúria Online.
  - A maquininha é a **Clover (Flex) da Cresol** em vetor e **em 3D** (`clover_moldura.py`, v3). A 1ª versão,
    fina e quase sem perspectiva, o usuário recusou ("não achei parecido", "olhe os detalhes da máquina", "tem que ser
    em 3D"). Hoje ela tem:
    - frente: corpo branco; o vidro em relevo (tela + queixo) com sombra e brilho na borda, sem borda preta em volta
      da tela; "clover" no queixo (trevo de 4 folhas, uma vazada, + nome); embaixo, a leitora rebaixada entre os dois
      pés, com duas setas verdes e um traço verde;
    - lateral grossa em cima (impressora, ~0,68 da largura) e fina na pega (~0,27), com curva em S:
      - faixa branca da carcaça junto da frente, com a câmera, um pontinho, o botão verde de ligar entre emendas e o
        pé branco atrás;
      - painel laranja embutido, com "CRESOL" de cima para baixo e o símbolo;
      - pega cinza-chumbo;
    - projeção com perspectiva de verdade: giro de 30°, câmera a ~3 alturas, olho perto da base. A borda da frente
      mais perto fica maior, o fundo da lateral menor, e as bordas de cima convergem;
    - os cantos da direita da frente são quase retos, para emendar na lateral sem degrau (o usuário apontou:
      "lembra de juntar essas bordas").

    Referência: as fotos do usuário em `base/festa_cresol/ref/` (a `3.png` é a melhor para a lateral). A tela tem a
    proporção da tela plana (936x1944) e a mesma altura da moldura da Stone, então as poses servem. `tela.json` diz
    também de onde sai o ticket (`papel`). Para mexer na moldura, gere com `--dir` numa pasta à parte e compare lado
    a lado com a foto antes de renderizar.
  - Pix: a 4ª fala é "Receba no crédito, no débito, no Pix dinâmico, que é gratuito em parceria com a Cressol, ou em
    dinheiro, com o troco calculado na hora." (redação do usuário, 03/12/2026: "fala assim, receba no pix dinâmico
    que é gratuito em parceria com a cresol"; a anterior, "...gratuito da Cressol, direto na conta e sem taxas...",
    foi trocada). Gere com `--video festa_cresol --so 4` sobre uma cópia da narração do festa_maq. Etiqueta: "Pix
    dinâmico gratuito" com o logo da Cresol, que aparece quando a voz diz "Cressol" (a "Direto na conta, sem taxas"
    o usuário mandou tirar). No encerramento do Festa, "Em parceria com" + logo da Cresol.
  - Vertical: com 5 etiquetas numa seção, o passo entre elas é 88 px (94 com até 4); com 72 elas ficavam coladas
    (o usuário reclamou).
  - Cores: o miolo é laranja da Cresol (gradiente `#F9A04A` → `#D45F0C`) no lugar do azul-marinho, com etiquetas
    brancas, pílulas no verde `#025C45` e as faixas das transições em verde e laranja.
    **Do logo do Cúria Festa até o fim do encerramento do Festa, e na capa, o fundo é esse mesmo laranja** (o mesmo
    do Curia Pay Cresol). Foi pedido do usuário: "a partir do curia festa, já pode pôr essa cor de fundo". A função
    `laranja(t)` faz a transição em ~0,6 s antes do logo do Festa e ~0,5 s depois de `fim`. Nesse trecho:
    - o texto é branco (`cor_txt`, `cor_sub`);
    - o **logo do Cúria Festa sai todo branco** (`festa_logo_c(..., branca=True)`), que o usuário achou "melhor e
      mais legível" (a cruz laranja sumia no fundo);
    - "Em parceria com" + Cresol fica em branco. Também aparece na tela do começo, embaixo de "direto na
      maquininha", 1,1 s depois do logo do Festa (pedido do usuário). Se entrar só no fim da fala, "não dá nem
      tempo de ler";
    - os anéis são brancos.

    A abertura e o bordão da Cúria Online ficam no **fundo branco** de sempre ("aqui é branco ainda, é do Cúria
    Online"). O laranja claro que eu tinha posto ali foi recusado.
  - Capa (`capa()`, `--thumb`, `--capa`): logo do Cúria Festa, "Vendas da festa / na maquininha", as etiquetas (Pix
    dinâmico gratuito + Cresol, Crédito e débito, Caixa e relatórios), "Em parceria com Cresol" e a Clover com o
    pedido na tela; 16:9 texto à esquerda e maquininha à direita, 9:16 empilhado.
  - Arquivos: `base/festa_cresol/` (`moldura.png`, `tela.json`, `cresol.svg`; para `--imagens`, junte com
    `base/festa_maq/prints_festa_maq/`) e `base/festa_cresol/narracao_festa_cresol/`. Entrega
    `Apresentações\Horizontal\curia-festa-maquininha-cresol.mp4` e `Apresentações\Vertical\
    curia-festa-maquininha-cresol-vertical.mp4`, cada um com o `-capa.jpg`.
