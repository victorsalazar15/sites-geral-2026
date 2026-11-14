# -*- coding: utf-8 -*-
"""
gerar_fontes_brain.py - Monta o corpus de brainwallet em PORTUGUES (fontes_brain/).

O motor (seed1) le TODO .txt dessa pasta, uma linha por candidato, e aplica
mutacoes (maiusc/minusc, sem espaco, sem acento, com numeros). Entao pra ampliar
e so jogar mais arquivos .txt aqui - inclusive de OUTROS idiomas (es_, hi_, ...).

Nao contem credencial real de ninguem: sao palavras, nomes, frases e senhas
comuns. Pra escala de verdade (milhoes), adicione listas publicas grandes
(dicionario pt-BR, lista de senhas comuns) nesta mesma pasta.
"""
import os

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fontes_brain")
os.makedirs(DIR, exist_ok=True)

palavras = """
amor deus jesus cristo fe esperanca familia saude dinheiro trabalho casa carro
futebol praia sol lua estrela flor rosa cafe brasil samba carnaval festa vida
liberdade paz guerra forca coragem vitoria sonho destino anjo diabo ceu inferno
agua fogo terra vento mar rio montanha cidade campo noite dia manha tarde
cachorro gato cavalo passaro peixe leao tigre lobo coelho tartaruga aguia
vermelho azul verde amarelo preto branco roxo laranja cinza dourado prata
segunda terca quarta quinta sexta sabado domingo verao inverno outono primavera
coracao alma espirito gloria graca bencao milagre profeta reino trono coroa
rei rainha principe princesa guerreiro heroi vilao dragao fenix unicornio
estrada caminho ponte porto farol horizonte aurora eclipse cometa galaxia
musica cancao melodia ritmo poesia versos danca teatro cinema arte pintura
chuva trovao relampago neve gelo nuvem arco iris tempestade furacao terremoto
ouro prata bronze diamante rubi esmeralda safira perola cristal pedra
tempo relogio segundo minuto hora semana mes ano seculo eternidade momento
mae pai filho filha irmao irma avo neto amigo amiga namorado namorada esposa
""".split()

nomes_m = """
joao jose carlos paulo pedro lucas marcos mateus tiago antonio francisco
luiz rafael daniel bruno felipe gustavo rodrigo leonardo gabriel vitor
fernando ricardo eduardo roberto marcelo andre fabio sergio alexandre thiago
diego mauricio renato vinicius caio igor murilo otavio enzo davi miguel
""".split()
nomes_f = """
maria ana juliana fernanda patricia aline camila bruna larissa jessica amanda
leticia gabriela beatriz mariana carolina isabela rafaela vanessa priscila
sabrina luana natalia daniela simone cristiane viviane renata adriana sandra
helena laura sofia alice valentina manuela cecilia clara yasmin bianca
""".split()
sobrenomes = """
silva santos oliveira souza rodrigues ferreira alves pereira lima gomes costa
ribeiro martins carvalho almeida lopes soares fernandes vieira barbosa rocha
dias nascimento andrade moreira nunes marques machado mendes freitas cardoso
""".split()

times_cidades = """
flamengo corinthians palmeiras saopaulo vasco botafogo fluminense gremio
internacional cruzeiro atletico santos bahia sport fortaleza ceara vitoria
riodejaneiro beilohorizonte salvador brasilia curitiba recife manaus goiania
belem portoalegre guarulhos campinas natal maceio joaopessoa teresina
""".split()

frases = [
    "deus e fiel", "deus e bom", "jesus te ama", "jesus cristo", "so por hoje",
    "eu te amo", "amor eterno", "familia e tudo", "fe em deus", "deus no comando",
    "um dia de cada vez", "tudo passa", "seja forte", "nunca desista",
    "foco forca e fe", "gratidao sempre", "deus provera", "a vida e bela",
    "feliz para sempre", "melhor amigo", "paz e amor", "viva a vida",
    "mil grau", "ta tranquilo ta favoravel", "acredite em voce",
    "o show tem que continuar", "so quero ser feliz", "vai dar tudo certo",
    "deus esta no controle", "entrega nas maos de deus", "confie no processo",
    "a fe move montanhas", "tudo tem seu tempo", "nada e por acaso",
    "o impossivel e so questao de opiniao", "sonhe grande", "nunca e tarde",
    "o importante e nunca parar", "quem persevera sempre alcanca",
    "a vida continua", "siga em frente", "um passo de cada vez",
    "amor de mae", "pai eterno", "jesus e o caminho", "cristo vive",
    "brasil acima de tudo", "deus acima de todos", "ordem e progresso",
]

senhas = """
senha123 123456 1234567 12345678 123456789 bitcoin2024 bitcoin2025 brasil2014
brasil2022 brasil2026 mudar123 admin123 teste123 flamengo123 corinthians1910
deus123 amor123 qwerty123 102030 112233 abcd1234 master123 password123
familia123 jesus123 brasil123 futebol123 saopaulo1930 palmeiras1914 vasco123
senha1234 102030405060 abc123 abcdef senhaforte123 minhasenha euamovoce
naoseiasenha trocar123 novasenha senha2025 brasiliano123
""".split()

# combinacoes realistas (padrao de senha que gente usa de verdade): nome + numero
sufixos = ([str(a) for a in range(1960, 2013)]
           + ["123", "1234", "12345", "01", "00", "10", "99", "07", "77",
              "22", "21", "13", "11", "69", "2010", "2020", "2024", "2025"])
nomes = nomes_m + nomes_f
nome_numero = [n + s for n in nomes for s in sufixos]

arquivos = {
    "pt_palavras.txt":     sorted(set(palavras)),
    "pt_nomes.txt":        sorted(set(nomes)),
    "pt_sobrenomes.txt":   sorted(set(sobrenomes)),
    "pt_nome_numero.txt":  nome_numero,
    "pt_times_cidades.txt": sorted(set(times_cidades)),
    "pt_frases.txt":       frases,
    "pt_senhas.txt":       sorted(set(senhas)),
    "_demo.txt":           ["correct horse battery staple", "seed1 saldo demo"],
}

# remove os arquivos antigos (sem prefixo) se existirem, pra nao duplicar
for antigo in ("palavras_pt.txt", "nomes.txt", "times_cidades.txt", "frases.txt", "senhas_comuns.txt"):
    p = os.path.join(DIR, antigo)
    if os.path.exists(p):
        os.remove(p)

total = 0
for nome, linhas in arquivos.items():
    with open(os.path.join(DIR, nome), "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
    total += len(linhas)
    print("%-22s %6d linhas" % (nome, len(linhas)))

print("\ntotal base PT:", total, "linhas em", DIR)
print("Pra ampliar: jogue mais .txt aqui (dicionario pt-BR, senhas comuns).")
print("Pra outro idioma: mesma coisa com prefixo (es_*.txt, hi_*.txt, ru_*.txt).")
