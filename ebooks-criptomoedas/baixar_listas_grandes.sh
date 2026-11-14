#!/bin/bash
# baixar_listas_grandes.sh - baixa listas publicas (SecLists) pro corpus de
# brainwallet do seed1 (~30M candidatos). Roda DENTRO de /opt/seed.voraxus.com/.
# Fonte: github.com/danielmiessler/SecLists. Listas grandes de terceiros, NAO
# versionadas - rode isto pra recriar.
set -e
cd "$(dirname "$0")/fontes_brain"
B=https://raw.githubusercontent.com/danielmiessler/SecLists/master
L=$B/Passwords/Common-Credentials/Language-Specific

# --- universal (espinha dorsal: senhas usadas em TODO idioma) ---
curl -sL "$B/Passwords/Common-Credentials/Pwdb_top-1000000.txt"                         -o senhas_universais.txt

# --- portugues (Brasil) ---
curl -sL "$B/Usernames/Names/names-brazil-top100000.txt"                               -o pt_nomes_br.txt
curl -sL "$B/Miscellaneous/lang-portuguese.txt"                                        -o pt_dicionario.txt
curl -sL "$L/Portugese_Pwdb_common-password-list-top-150.txt"                          -o pt_senhas_pwdb.txt

# --- espanhol ---
curl -sL "$B/Miscellaneous/Words/real_academia_espanola_RAE_spanish_105582_words.txt"  -o es_dicionario_rae.txt
curl -sL "$B/Miscellaneous/lang-spanish.txt"                                           -o es_palabras_lang.txt
curl -sL "$L/Spanish_common-usernames-and-passwords.txt"                               -o es_senhas_lang.txt

# --- menos varridos (o diferencial: terreno menos lotado) ---
curl -sL "$L/Russian_Pwdb_common-password-list-top-150.txt"                            -o ru_senhas.txt
curl -sL "$L/Turkish_Pwdb_common-password-list-top-150.txt"                            -o tr_senhas.txt
curl -sL "$L/Indonesian_Pwdb_common-password-list-top-150.txt"                         -o id_senhas.txt
curl -sL "$L/Arabic_common-password-list-top-487.txt"                                  -o ar_senhas.txt

# --- volume (Europa: mais varrido, mas cobertura) ---
curl -sL "$L/German_common-password-list-top-100000.txt"                               -o de_senhas.txt
curl -sL "$L/French-common-password-list-top-20000.txt"                                -o fr_senhas.txt
curl -sL "$B/Miscellaneous/lang-german.txt"                                            -o de_dicionario.txt
curl -sL "$B/Miscellaneous/lang-french-full.txt"                                       -o fr_dicionario.txt

echo "listas baixadas. seed1 (modo brainwallet) le todas automaticamente."
cd .. && venv/bin/python -c 'import seed1_core as C; print("candidatos:", sum(1 for _ in C.candidatos_brain("fontes_brain")))' 2>/dev/null || true
