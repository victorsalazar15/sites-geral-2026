# -*- coding: utf-8 -*-
"""gerar_fontes_es.py - corpus de brainwallet em ESPANHOL (es_*.txt em fontes_brain/).
Mesmo motor do portugues: so mais arquivos .txt na mesma pasta."""
import os

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fontes_brain")
os.makedirs(DIR, exist_ok=True)

palabras = """
amor dios vida familia dinero trabajo casa coche futbol playa sol luna estrella
flor rosa cafe fiesta libertad paz guerra fuerza coraje victoria sueno destino
angel cielo infierno agua fuego tierra viento mar rio montana ciudad campo noche
dia manana tarde perro gato caballo pajaro pez leon tigre lobo conejo aguila
rojo azul verde amarillo negro blanco dorado plata corazon alma espiritu gloria
gracia bendicion milagro rey reina principe princesa guerrero heroe dragon fenix
camino puente faro horizonte aurora eclipse galaxia musica cancion ritmo poesia
baile arte lluvia trueno nieve hielo nube tormenta terremoto oro diamante perla
tiempo reloj segundo minuto hora semana mes ano siglo eternidad momento madre
padre hijo hija hermano hermana abuelo amigo esposa esposo novia novio beso
esperanza fe salud suerte felicidad verdad mentira miedo valor justicia
""".split()

nombres = """
jose juan antonio francisco manuel david javier daniel carlos jesus alejandro
miguel rafael pedro angel pablo sergio fernando jorge alberto luis alvaro adrian
diego raul ruben oscar ivan mario marcos victor hugo gabriel alex andres
maria carmen ana isabel dolores pilar teresa rosa cristina francisca laura elena
marta lucia paula raquel sara andrea patricia sandra monica beatriz rocio alba
claudia julia sofia natalia irene noelia veronica silvia eva
""".split()
apellidos = """
garcia rodriguez gonzalez fernandez lopez martinez sanchez perez gomez martin
jimenez ruiz hernandez diaz moreno munoz alvarez romero alonso gutierrez navarro
torres dominguez vazquez ramos gil ramirez serrano blanco molina morales ortega
""".split()

frases = [
    "dios es bueno", "dios es amor", "te amo", "la vida es bella", "dios mio",
    "viva espana", "dios esta conmigo", "nunca te rindas", "un dia a la vez",
    "todo pasa", "se fuerte", "ten fe", "dios proveera", "amor eterno",
    "la familia es todo", "dios en el control", "cree en ti", "sigue adelante",
    "paso a paso", "nada es imposible", "la fe mueve montanas", "vive la vida",
    "solo por hoy", "manos a la obra", "con dios todo", "sin dios nada",
    "madre no hay mas que una", "el amor todo lo puede", "hasta siempre",
    "que sera sera", "todo saldra bien", "confia en el proceso",
    "jesus te ama", "cristo vive", "dios es fiel", "gracias a dios",
    "feliz para siempre", "amor de madre", "fuerza y honor", "nunca es tarde",
]

contrasenas = """
contrasena123 123456 12345678 espana2024 espana2025 barcelona realmadrid
hola123 amor123 dios123 password123 qwerty123 futbol123 mexico2024 argentina
colombia123 madrid2024 messi10 cristiano7 clave123 micontrasena teamo123
contrasena1234 123456789 abc123 admin123 holamundo nuevaclave
""".split()

sufijos = ([str(a) for a in range(1960, 2013)]
           + ["123", "1234", "12345", "01", "00", "10", "99", "07", "77",
              "2010", "2020", "2024", "2025"])
nombre_numero = [n + s for n in nombres for s in sufijos]

arquivos = {
    "es_palabras.txt":      sorted(set(palabras)),
    "es_nombres.txt":       sorted(set(nombres)),
    "es_apellidos.txt":     sorted(set(apellidos)),
    "es_nombre_numero.txt": nombre_numero,
    "es_frases.txt":        frases,
    "es_contrasenas.txt":   sorted(set(contrasenas)),
}
total = 0
for nome, linhas in arquivos.items():
    with open(os.path.join(DIR, nome), "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
    total += len(linhas)
    print("%-22s %6d linhas" % (nome, len(linhas)))
print("\ntotal base ES:", total, "linhas")
