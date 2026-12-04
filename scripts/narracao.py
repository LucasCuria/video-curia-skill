#!/usr/bin/env python3
"""Gera a narração (PT-BR) dos vídeos, uma fala por cena, com o tempo de cada palavra.

--video online: apresentação do Cúria Online; --video festa: tutorial de produtos do Cúria Festa;
--video relatorios: tutorial de relatórios do Cúria Festa; --video estoque: tutorial de estoque do Cúria Festa;
--video online2: apresentação curta do Cúria Online, com as telas novas (versão 2.0.1);
--video online3: a mesma apresentação com a versão 2.0 (só a 1ª fala muda; gere com --so 1 sobre uma cópia da online2);
--video online4: a online3 citando as funções principais de cada tela (gere com --so 2,3 sobre uma cópia da online3);
--video online5: pastoral primeiro (sacramentos, catequese, chancelaria, patrimônio, LGPD) e dízimo e financeiro no fim;
  as falas 1, 2, 7 e 8 vêm da online4 (fala_1, fala_2, fala_3 e fala_5): copie-as e gere com --so 3,4,5,6;
--video online6: dízimo e financeiro em falas separadas; as falas 1, 2 e 9 vêm da online5 (fala_1, fala_2 e fala_8):
  copie-as e gere com --so 3,4,5,6,7,8.
Saída em --dir: fala_N.mp3 e narracao.json (duração e palavras com início/fim em segundos).
"""
import argparse
import asyncio
import json
import os
import subprocess

import edge_tts

VOZ = "pt-BR-FranciscaNeural"

FALAS_ONLINE = [
    "Apresentamos o sistema Cúria Online, versão dois ponto zero ponto um: "
    "a gestão completa da sua paróquia, em um só lugar.",
    "No painel inicial, você acessa todos os módulos e acompanha o resumo pastoral e financeiro da paróquia.",
    "Nos sacramentos, registre batismos, eucaristias, crismas e matrimônios, "
    "com agendamento, preparação e emissão de certidões.",
    "O dízimo é acompanhado de perto, com cada contribuição registrada e o histórico mês a mês.",
    "No financeiro, lance entradas e saídas, faça transferências, emita recibos e compare receitas e despesas.",
    "Gere relatórios como prestação de contas, razão e demonstrativos, "
    "e imprima certidões e declarações em poucos cliques.",
    "E ainda: catequese, chancelaria, agenda, intenções de missa, controle patrimonial "
    "e adequação à Lei Geral de Proteção de Dados.",
    "Cúria Online: tecnologia a serviço da sua paróquia.",
]

FALAS_FESTA = [
    "Veja como cadastrar produtos no Cúria Festa e adicioná-los ao seu evento.",
    "Primeira forma: em Cadastros, abra Produtos e clique em Novo.",
    "Preencha o nome e o valor, adicione uma imagem, escolha as categorias e clique em Salvar produto.",
    "Segunda forma: em Eventos, abra os detalhes da festa e clique em Cadastrar produto.",
    "Se quiser, adicione uma imagem. O produto é cadastrado na paróquia, "
    "com a opção de adicioná-lo direto ao evento.",
    "Se o produto veio de Cadastros, use Adicionar Vários Produtos, selecione os produtos e salve.",
    "Pronto! Seus produtos já estão na festa.",
]

FALAS_RELATORIOS = [
    "Veja como gerar relatórios no Cúria Festa.",
    "Em Relatórios, abra Relatório de Recebimentos, selecione o evento, confira a data e a hora do período "
    "e clique em Gerar.",
    "Você vê cada recebimento, os cancelados e o resumo com os totais.",
    "Para os produtos, abra Relatório de Produtos, escolha o evento e informe a data e também a hora, "
    "pois sem ela alguns relatórios não são gerados.",
    "Aparecem os mais vendidos por categoria e os totais. É só baixar ou imprimir.",
    "Pronto! Seus relatórios em poucos cliques.",
]

FALAS_ESTOQUE = [
    "Com o controle de estoque do evento ligado, veja como adicionar estoque aos produtos.",
    "Em Eventos, clique em Detalhes e abra a aba Estoque.",
    "Clique em Novo, escolha o produto, informe a quantidade e salve.",
    "Para adicionar mais ou retirar, clique no produto: você vai para a movimentação de estoque.",
    "Clique em Nova Movimentação, escolha Entrada ou Saída, informe a quantidade e salve.",
    "Pronto! Seu estoque sempre em dia.",
]

# tutorial de exportação: segue o roteiro gravado (VIDEO EXPORTAÇÃO CURIA FESTA.mp4), mais curto. O menu fica à
# esquerda (o roteiro fala em "painel lateral direito"), por isso aqui é só "menu lateral"
FALAS_EXPORTACAO = [
    "Veja como exportar os eventos do Cúria Festa para o Cúria Online.",
    "No menu lateral, clique em Exportação e em Realizar Nova Exportação.",
    "Informe o período inicial e final e o evento. Em Modelo de Exportação, selecione Cúria Online "
    "e clique no botão verde Buscar Dados Para Exportar.",
    "Os recebimentos aparecem separados por forma de pagamento: cartões, com crédito e débito juntos, Pix e dinheiro.",
    "Agora, parametrize cada forma de pagamento. Para os recebimentos, informe conta financeira, conta contábil, "
    "centro de custo, classe gerencial e histórico padrão.",
    "Se a sua paróquia ou diocese não usa classe gerencial, pode pular esse campo.",
    "Nos cartões e no Pix, as taxas também são exportadas: informe conta contábil, centro de custo, "
    "classe gerencial e histórico padrão.",
    "E a conta financeira muda em cada forma: operações via cartão, operações via Pix e, no dinheiro, caixa paroquial.",
    "Confira tudo e clique em Finalizar. A exportação é feita em segundo plano e, quando terminar, "
    "uma mensagem aparece na sua tela.",
    "Cúria Festa: a solução inteligente para o seu evento.",
]

# sem a exportação das taxas (não serão mais usadas): a mesma narração sem a 7ª fala; gere copiando as falas da
# exportacao (fala_8 a fala_10 viram fala_7 a fala_9), sem sintetizar de novo
FALAS_EXPORTACAO2 = FALAS_EXPORTACAO[:6] + FALAS_EXPORTACAO[7:]

FALAS_ONLINE2 = [
    "Cúria Online, versão dois ponto zero ponto um: a gestão completa da sua paróquia.",
    "Sacramentos, do batismo ao matrimônio, com agendamento e certidões.",
    "Dízimo e financeiro sob controle, com gráficos, recibos e relatórios.",
    "E ainda catequese, intenções de missa, agenda, chancelaria, patrimônio e LGPD.",
    "Cúria Online: tecnologia a serviço da sua paróquia.",
]

FALAS_ONLINE3 = ["Cúria Online, versão dois ponto zero: a gestão completa da sua paróquia."] + FALAS_ONLINE2[1:]

# as funções principais de cada tela, como na primeira apresentação (só a 2ª e a 3ª fala mudam)
FALAS_ONLINE4 = FALAS_ONLINE3[:1] + [
    "Sacramentos, do batismo ao matrimônio: registro, preparação, agendamento e certidões.",
    "Dízimo e financeiro: entradas, saídas, transferências, recibos e relatórios.",
] + FALAS_ONLINE3[3:]

# assuntos pastorais primeiro (com as telas que faltavam) e o financeiro no fim; as falas 1, 2, 7 e 8 são as da online4
FALAS_ONLINE5 = FALAS_ONLINE4[:2] + [
    "Na catequese: inscrições, renovações e grupos.",
    "Na chancelaria: pedidos, nomeações, provisões e ordenações.",
    "No patrimônio: imóveis, lotes e edificações.",
    "E a LGPD, com consentimentos e controle de acesso.",
] + FALAS_ONLINE4[2:3] + FALAS_ONLINE4[4:]

# dízimo e financeiro separados (com os itens dos menus) e falas pastorais menos repetitivas; as falas 1, 2 e 9 são as
# 1, 2 e 8 da online5. "Cúria Pei" é a grafia para a voz dizer "Cúria Pay" (o vídeo escreve Pay)
FALAS_ONLINE6 = FALAS_ONLINE5[:2] + [
    "Na catequese, inscrições e grupos, com exportação para os sacramentos.",
    "Na chancelaria, licenças, dispensas, nomeações e provisões, acompanhando cada pedido.",
    "O patrimônio reúne imóveis, lotes e edificações.",
    "E a LGPD em dia, com os termos de consentimento.",
    "No dízimo: cadastro de dizimistas, Cúria Pei, recebimento, relatórios, cartas e carnês.",
    "No financeiro: entradas e saídas, contas a pagar e receber, relatórios, conciliação bancária "
    "e captura de notas fiscais.",
] + FALAS_ONLINE5[7:]

# apresentação do Curia Pay ("Cúria Pei" é a grafia para a voz dizer "Pay"; o vídeo escreve Curia Pay)
FALAS_PAY = [
    "Conheça o Cúria Pei: as contribuições da sua paróquia, organizadas em um só lugar.",
    "Acompanhe dízimos e ofertas por forma de pagamento e gere relatórios em poucos cliques.",
    "Consulte o cadastro dos fiéis por nome, CPF, comunidade ou telefone.",
    "Envie mensagens pelo WhatsApp, em campanhas ou de forma automática.",
    "E tudo se integra ao Cúria Online, com a conta contábil de cada contribuição.",
    "Cúria Pei: menos trabalho manual, mais clareza e uma comunicação próxima com os fiéis.",
]

# apresentação da maquininha Curia Pay, para quem vai adquirir (o roteiro do vídeo antigo, curia-pay-antigo.mp4, resumido)
FALAS_MAQUININHA = [
    "Conheça o Cúria Pei, a maquininha inteligente para a gestão da sua paróquia.",
    "Na tela inicial: contribuir, atalhos, relatórios, modo PDV e opções.",
    "Escolha o tipo de contribuição e o dizimista: o sistema preenche os dados e mostra o histórico.",
    "Aceite crédito, débito, dinheiro ou Pix, e envie o comprovante pelo WhatsApp.",
    "Confirme e, se quiser, imprima a segunda via.",
    "Sem internet, continue recebendo em dinheiro e sincronize depois.",
    "E tudo se integra ao Cúria Online: usuários, dizimistas, tipos de oferta e recebimentos.",
    "Adquira o Cúria Pei, comece a usar e simplifique o dia a dia da secretaria.",
]

# a mesma apresentação como produto do Cúria Online: abertura "Cúria Online apresenta" e o bordão no fim. A 1ª fala da
# maquininha perde o "Conheça o Cúria Pei" (já dito na abertura); as falas 3 a 9 são as 2 a 8 da maquininha
FALAS_MAQUININHA2 = (["Cúria Online apresenta: Cúria Pei.", "A maquininha inteligente para a gestão da sua paróquia."]
                     + FALAS_MAQUININHA[1:] + ["Cúria Online: missão de servir a Igreja."])
# 3ª versão (logo nova da Cúria): o Pix é gratuito (pedido do usuário) e "djizimistas" para a voz dizer com i
FALAS_MAQUININHA3 = (FALAS_MAQUININHA2[:4]
                     + ["Aceite crédito, débito, dinheiro ou Pix, que é gratuito, e envie o comprovante pelo WhatsApp."]
                     + FALAS_MAQUININHA2[5:7]
                     + ["E tudo se integra ao Cúria Online: usuários, djizimistas, tipos de oferta e recebimentos."]
                     + FALAS_MAQUININHA2[8:])
assert FALAS_MAQUININHA2[4].startswith("Aceite") and FALAS_MAQUININHA2[7].startswith("E tudo")

# tutorial do Fiel Online: do QR Code no banco da igreja à contribuição pelo Pix (oferta) e ao pré-cadastro (dízimo)
FALAS_FIEL = [
    "Contribuir com a sua paróquia ficou muito mais fácil com o Fiel Online.",
    "Na missa, procure o QR Code no banco da igreja e aponte a câmera do celular.",
    "A página da sua paróquia abre na hora: toque em Contribuir agora e escolha o tipo.",
    "Na oferta, o nome é opcional: você pode contribuir de forma anônima.",
    "Escolha o valor e a comunidade, toque em Gerar QR Code Pix e confirme os dados.",
    "Agora é só pagar: escaneie o QR Code ou copie o código e cole no aplicativo do seu banco.",
    "Para o dízimo, você se identifica com o seu CPF.",
    "Se ainda não tiver cadastro, é só fazer o seu, em três passos rápidos.",
    "Depois que a paróquia aprovar o cadastro, o dízimo é feito do mesmo jeito que a oferta.",
    "Escaneie, escolha e contribua com o Fiel Online.",
]

# o mesmo tutorial como produto do Cúria Online: abertura "Cúria Online apresenta" e o bordão no fim. As falas 3 a 11
# são as 2 a 10 da fiel (copie fala_2..fala_10 para fala_3..fala_11) e gere com --so 1,2,12
FALAS_FIEL2 = (["Cúria Online apresenta: Fiel Online.", "Contribuir com a sua paróquia ficou muito mais fácil."]
               + FALAS_FIEL[1:] + ["Cúria Online: missão de servir a Igreja."])

# versão para a paróquia cujo QR Code abre direto a página de contribuição (sem a página com o botão Contribuir agora):
# só a 4ª fala muda; copie narracao_fiel2 e gere com --so 4
FALAS_FIEL3 = FALAS_FIEL2[:3] + ["A página de contribuição abre na hora: é só escolher o tipo."] + FALAS_FIEL2[4:]

# parceria com a Cresol (pedido de 04/12/2026): a 7ª fala ganha a frase do Pix dinâmico gratuito, dita enquanto a tela do
# banco mostra o Pix pago ("Cressol" para a voz falar o "s" surdo). Copie narracao_fiel2 e gere com --so 7
FALAS_FIEL4 = FALAS_FIEL2[:6] + [[FALAS_FIEL2[6], "E a paróquia recebe direto na conta pelo Pix dinâmico, que é "
                                                  "gratuito em parceria com a Cressol."]] + FALAS_FIEL2[7:]

# apresentação do app do Cúria Festa na maquininha (o vídeo do celular dentro da moldura), como produto do Cúria Online:
# abertura "Cúria Online apresenta" e o bordão no fim. As formas de pagamento seguem a ordem do vídeo gravado; "no Pix ou
# em dinheiro" (com o "no" e o "em"): "Pix ou dinheiro" sai como "pixel dinheiro"
# (a 2ª versão tirou a diferença do fechamento do caixa, a pedido do usuário)
FALAS_FESTA_MAQ = [
    "Cúria Online apresenta: Cúria Festa.",
    "As vendas da sua festa paroquial, direto na maquininha.",
    "Os produtos aparecem com foto, preço e categoria: é só tocar para montar o pedido.",
    "Receba no crédito, no débito, no Pix ou em dinheiro, com o troco calculado na hora.",
    "Confirme e imprima o comprovante e os tickets.",
    "No caixa: abertura, sangria, aporte e fechamento.",
    "Consulte os recebimentos, reimprima tickets e acompanhe os relatórios com gráficos.",
    "E tudo se integra ao Cúria Festa na web, com exportações, relatórios e muito mais.",
    "Cúria Festa: mais agilidade e controle na festa da sua paróquia.",
    "Cúria Online: missão de servir a Igreja.",
]

# versão Cresol do Cúria Festa na maquininha (dez/2026): a maquininha é a Clover da Cresol, parceira, e o Pix é o Pix
# dinâmico gratuito da Cresol (cai direto na conta, sem taxas). "Cressol" é a grafia para a voz dizer como o usuário
# pediu ("Cresol" sai "Crezol"; "Crésol" sai "Creso"). Só a 4ª fala muda: --video festa_cresol --so 4 sobre uma cópia
# da narração do festa_maq
FALAS_FESTA_CRESOL = FALAS_FESTA_MAQ[:3] + [
    "Receba no crédito, no débito, no Pix dinâmico, que é gratuito em parceria com a Cressol, "
    "ou em dinheiro, com o troco calculado na hora.",
] + FALAS_FESTA_MAQ[4:]

# apresentação do Cúria Zap (o chat de autoatendimento da paróquia no WhatsApp), como produto do Cúria Online: abertura
# "Cúria Online apresenta" e o bordão no fim. A 2ª fala é a alfinetada nos sistemas com "cara genérica de dízimo"; a 7ª,
# a frase do usuário ("só aqui no Curia Zap você integra a sua personalidade na paróquia") reescrita; na 2ª versão,
# "identidade" no lugar de "personalidade" (pedido do usuário). "djizimistas" é a grafia para a voz dizer
# "dizimistas" com i (escrito certo, ela dizia "dezimistas"). Na 3ª versão, sem "cara" (o usuário pediu algo mais
# formal): "identidade visual genérica" na 2ª fala e "o nome e a foto da sua paróquia" na 3ª (o contato no WhatsApp)
# 4ª versão (04/12/2026): sem a alfinetada aos sistemas de identidade genérica; a 2ª fala é a frase "chiclete",
# quase igual à do fim; o Pix dinâmico gratuito sempre com a Cresol ("Cressol" só aqui, na tela é Cresol)
FALAS_ZAP = [
    "Cúria Online apresenta: Cúria Zap.",
    "Só o Cúria Zap dá a identidade visual da sua paróquia.",
    "Ele atende com o nome e a foto da paróquia, direto no WhatsApp, sem instalar aplicativo.",
    "Liturgia diária, santo do dia, agenda e localização da paróquia.",
    "E o dízimo e as doações ali mesmo na conversa, pelo Pix dinâmico, que é gratuito em parceria com a Cressol: "
    "sem taxa por Pix recebido.",
    "Tudo integrado ao Cúria Online: djizimistas, tipos de oferta e recebimentos, sempre sincronizados.",
    "Só no Cúria Zap o atendimento tem a identidade da sua paróquia.",
    "Cúria Online: missão de servir a Igreja.",
]

# informativo do Cúria Online (sem produto) sobre o fim da escala 6x1 (EC 141/2026) na paróquia, a partir do Word de
# perguntas e respostas do usuário (18 perguntas agrupadas em 10 falas). Números por extenso para amarrar às palavras
FALAS_ESCALA = [
    "Cúria Online apresenta: o fim da escala seis por um na paróquia.",
    "A Emenda Constitucional cento e quarenta e um muda a jornada de trabalho. Vale para a igreja? "
    "Sim: para todo funcionário contratado pela CLT.",
    "São duas mudanças: dois dias de descanso por semana e menos horas de trabalho, sem reduzir o salário.",
    "Em dezesseis de dezembro de dois mil e vinte e seis, a jornada cai de quarenta e quatro para quarenta e duas "
    "horas semanais. Um ano depois, para quarenta. E a paróquia já pode adotar as quarenta horas agora.",
    "Dica: como o dia dezesseis cai numa quarta-feira, comece a nova escala na segunda, dia catorze.",
    "As folgas podem ser seguidas ou separadas, e não precisam ser no sábado e no domingo; mas uma delas, "
    "de preferência, no domingo. Só não vale dividir: cada folga tem vinte e quatro horas seguidas.",
    "O direito vale para todos: para quem tem jornada reduzida e até para a paróquia com um só funcionário. "
    "E quem já folga no fim de semana, mas faz quarenta e quatro horas, também precisa reduzir a jornada.",
    "Atenção: hora extra não substitui a folga. Secretaria fechada, mas com trabalho interno, não é descanso. "
    "E uma falta sem justificativa desconta o dia e só um descanso remunerado.",
    "A igreja pode abrir todos os dias: o que muda é a escala de cada funcionário. Na transição, as quarenta e duas "
    "horas podem ser feitas em cinco dias de até oito horas e vinte e quatro minutos.",
    "Quer meio expediente no sábado? Os outros dias passam desse limite e exigem acordo de compensação. "
    "O caminho mais seguro é o acordo coletivo com o sindicato.",
    "Definiu os novos horários? Envie ao Departamento Pessoal, para atualizar os contratos e o eSocial.",
    "Cúria Online: missão de servir a Igreja.",
]

# 2ª versão (feedback: "achei muito rápido", "juntou perguntas"): cada pergunta é feita em voz alta antes da resposta, a
# voz sem acelerar (--rate +0%) e cada fala é uma lista de frases, sintetizadas à parte e unidas com uma pausa
# (PAUSA_PERGUNTA depois de "?", PAUSA_FRASE nas outras). O vídeo continua com 10 cenas
FALAS_ESCALA2 = [
    "Cúria Online apresenta: o fim da escala seis por um na paróquia.",
    ["A Emenda Constitucional cento e quarenta e um mudou a jornada de trabalho.",
     "Ela vale para a igreja?",
     "Sim. Vale para as igrejas que possuem empregados contratados pelo regime da CLT."],
    ["O que muda?",
     "São duas mudanças: dois dias de descanso por semana e menos horas de trabalho.",
     "E sem reduzir o salário."],
    ["Quando isso começa?",
     "Em dezesseis de dezembro de dois mil e vinte e seis, a jornada cai de quarenta e quatro para quarenta e duas "
     "horas semanais.",
     "Um ano depois, em dezembro de dois mil e vinte e sete, cai para quarenta.",
     "E, se quiser, a paróquia pode optar pelas quarenta horas já agora."],
    ["Uma dica: o dia dezesseis cai numa quarta-feira.",
     "Então, comece a nova escala na segunda, dia catorze."],
    ["As duas folgas precisam ser seguidas?",
     "Não. Podem ser seguidas ou separadas.",
     "Precisam ser no sábado e no domingo?",
     "Também não. Mas uma delas, de preferência, no domingo.",
     "E não vale dividir: cada folga tem vinte e quatro horas seguidas."],
    ["Quem tem direito às duas folgas?",
     "Todos. Quem tem jornada reduzida, de quatro ou seis horas por dia, não precisa reduzir as horas, "
     "mas deve ter as duas folgas.",
     "A paróquia com um só funcionário também.",
     "E quem já trabalha de segunda a sexta, com quarenta e quatro horas, precisa reduzir a jornada."],
    ["Atenção!",
     "Pagar hora extra no lugar da folga? Não pode.",
     "Secretaria fechada ao público, mas com trabalho interno? Não é folga.",
     "E a falta sem justificativa desconta o dia e só um descanso remunerado."],
    ["A igreja pode continuar abrindo todos os dias?",
     "Pode. O que muda é a escala de cada funcionário.",
     "E, na transição, as quarenta e duas horas podem ser feitas em cinco dias de até oito horas e vinte e quatro "
     "minutos."],
    ["E se a paróquia quiser meio expediente no sábado?",
     "Os outros dias passam de oito horas e vinte e quatro, e é preciso um acordo de compensação.",
     "O caminho mais seguro é o acordo coletivo com o sindicato."],
    ["Por fim: definiu os novos horários?",
     "Envie ao Departamento Pessoal, para atualizar os contratos e o eSocial."],
    "Cúria Online: missão de servir a Igreja.",
]
PAUSA_PERGUNTA, PAUSA_FRASE = 0.55, 0.7
# 4ª versão do vídeo ("achei muito pausado e meio lento"): o mesmo texto, voz a +7% e pausas menores (equilíbrio
# entre a 1ª, rápida demais, e a 3ª): narracao.py --video escala3 --rate +7%
FALAS_ESCALA3 = FALAS_ESCALA2
PAUSAS = {"escala3": (0.35, 0.45), "fiel4": (0.55, 0.25)}

# Cúria Eventos (dez/2026): inscrições pela página pública, pagas no Pix; a paróquia recebe pelo Pix dinâmico gratuito;
# ingresso em QR Code e check-in; o Cúria Festa é opcional. Roteiro aprovado pelo usuário (v6). Pronúncia: com
# "no Cúria Eventos, a paróquia..." e "Cúria Eventos: inscrição..." a voz cola "Cúria Eventos" ("Cureventos", "Cura
# eventos" na transcrição); com a ordem e o ponto abaixo ela fala certo.
# Fala 5: o usuário pediu "Cresol" logo depois de "gratuito" (03/12/2026); na tela, rodapé discreto com a logo.
# A voz lê "Cresol" como "Crezol"; o certo é "Cressol" (som de dois ss): escrito "Cressol" só aqui, na tela é Cresol.
# Depois o usuário pediu "gratuito em parceria com a Cresol" (como no Festa e na maquininha).
FALAS_EVENTOS = [
    "Cúria Online apresenta: Cúria Eventos.",
    "Retiro, encontro, peregrinação ou rifa: a paróquia cria tudo no Cúria Eventos, em poucos passos.",
    "E monta a página pública do jeito que quiser: modelos, cores, fotos e textos.",
    "O participante abre a página pelo link ou pelo QR Code, se inscreve e paga no Pix, com aprovação na hora.",
    "E a paróquia recebe pelo Pix dinâmico, que é gratuito em parceria com a Cressol: sem taxa por Pix recebido.",
    "A confirmação já traz o ingresso com QR Code, e na entrada a equipe faz o check-in.",
    "No painel, você acompanha inscritos, recebimentos e presença, com relatórios em PDF e Excel.",
    "Tudo integrado ao Cúria Online e, se quiser, ao Cúria Festa.",
    "Cúria Eventos. Inscrição, pagamento e presença num só lugar.",
    "Cúria Online: missão de servir a Igreja.",
]

FALAS = {"eventos": FALAS_EVENTOS, "escala": FALAS_ESCALA, "escala2": FALAS_ESCALA2, "escala3": FALAS_ESCALA3, "online": FALAS_ONLINE, "festa": FALAS_FESTA, "relatorios": FALAS_RELATORIOS, "estoque": FALAS_ESTOQUE,
         "online2": FALAS_ONLINE2, "online3": FALAS_ONLINE3, "online4": FALAS_ONLINE4, "online5": FALAS_ONLINE5,
         "online6": FALAS_ONLINE6, "exportacao": FALAS_EXPORTACAO, "exportacao2": FALAS_EXPORTACAO2, "pay": FALAS_PAY, "maquininha": FALAS_MAQUININHA, "maquininha2": FALAS_MAQUININHA2, "maquininha3": FALAS_MAQUININHA3,
         "fiel": FALAS_FIEL, "fiel2": FALAS_FIEL2, "fiel3": FALAS_FIEL3, "fiel4": FALAS_FIEL4, "festa_maq": FALAS_FESTA_MAQ, "festa_cresol": FALAS_FESTA_CRESOL, "zap": FALAS_ZAP}


async def sintetizar(texto, mp3, rate):
    com = edge_tts.Communicate(texto, VOZ, rate=rate, boundary="WordBoundary")
    palavras = []
    with open(mp3, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                ini = ch["offset"] / 1e7
                palavras.append({"palavra": ch["text"], "ini": round(ini, 3),
                                 "fim": round(ini + ch["duration"] / 1e7, 3)})
    return palavras


def duracao(mp3):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


async def frases(textos, mp3, rate, sr=24000, pausas=None):
    """Sintetiza cada frase à parte (conferindo o corte do fim), junta com pausas e desloca o tempo das palavras."""
    import numpy as np
    partes, palavras, t0 = [], [], 0.0
    for j, tx in enumerate(textos):
        tmp = mp3 + f".parte{j}.mp3"
        for _ in range(6):
            pw = await sintetizar(tx, tmp, rate)
            if duracao(tmp) >= pw[-1]["fim"] + 0.1:
                break
        else:
            raise SystemExit(f"frase cortada: {tx}")
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", tmp, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                             capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout
        a = np.frombuffer(raw, np.int16)
        os.remove(tmp)
        palavras += [{"palavra": w["palavra"], "ini": round(w["ini"] + t0, 3), "fim": round(w["fim"] + t0, 3)}
                     for w in pw]
        if j < len(textos) - 1:
            pp, pf = pausas or (PAUSA_PERGUNTA, PAUSA_FRASE)
            pausa = pp if tx.rstrip().endswith("?") else pf
            a = np.concatenate([a, np.zeros(int(pausa * sr), np.int16)])
        partes.append(a)
        t0 += len(a) / sr
    tudo = np.concatenate(partes)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-",
                    "-c:a", "libmp3lame", "-b:a", "96k", mp3], input=tudo.tobytes(), check=True)
    return palavras


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--rate", default="+0%")
    ap.add_argument("--video", choices=sorted(FALAS), default="online")
    ap.add_argument("--so", default="", help="regera só estas falas (ex.: 3,5) e mantém as outras do narracao.json")
    args = ap.parse_args()
    os.makedirs(args.dir, exist_ok=True)
    so = {int(x) for x in args.so.split(",") if x}
    antigo = None
    if so:
        with open(os.path.join(args.dir, "narracao.json"), encoding="utf-8") as f:
            antigo = json.load(f)["falas"]
    meta = []
    for i, texto in enumerate(FALAS[args.video]):
        if so and i + 1 not in so:
            meta.append(antigo[i])
            continue
        mp3 = os.path.join(args.dir, f"fala_{i + 1}.mp3")
        if isinstance(texto, list):      # frases separadas, unidas com pausa
            palavras = await frases(texto, mp3, args.rate, pausas=PAUSAS.get(args.video))
            meta.append({"texto": " ".join(texto), "arquivo": os.path.basename(mp3), "duracao": duracao(mp3),
                         "palavras": palavras})
            print(f"{i + 1}: {meta[-1]['duracao']:.2f}s  {len(palavras)} palavras ({len(texto)} frases)")
            continue
        # o edge-tts às vezes corta o fim do áudio (na maquininha, "opções" saiu "ops": o arquivo acabava 0,4 s antes do
        # fim da última palavra). Confere e gera de novo; se não resolver, para
        for tent in range(6):
            palavras = await sintetizar(texto, mp3, args.rate)
            if duracao(mp3) >= palavras[-1]["fim"] + 0.1:
                break
            print(f"{i + 1}: áudio cortado ({duracao(mp3):.2f}s < fim da última palavra {palavras[-1]['fim']:.2f}s), "
                  f"gerando de novo")
        else:
            raise SystemExit(f"fala {i + 1} continua cortada: mude o texto (ex.: termine com outra palavra)")
        meta.append({"texto": texto, "arquivo": os.path.basename(mp3), "duracao": duracao(mp3), "palavras": palavras})
        print(f"{i + 1}: {meta[-1]['duracao']:.2f}s  {len(palavras)} palavras")
    with open(os.path.join(args.dir, "narracao.json"), "w", encoding="utf-8") as f:
        json.dump({"voz": VOZ, "rate": args.rate, "falas": meta}, f, ensure_ascii=False, indent=1)
    print("total falado:", round(sum(m["duracao"] for m in meta), 2), "s")


if __name__ == "__main__":
    asyncio.run(main())
