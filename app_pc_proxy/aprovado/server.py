# api.py - API Flask para gerenciamento remoto de redirecionamentos
# Armazena pares origin -> destination em SQLite
# Painel web protegido por senha via header Bearer
# Endpoint GET /redirects público para o app Windows consultar

import sqlite3
import os
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

app = Flask(__name__, template_folder='templates')
CORS(app)  # Permite requisições cross-origin (ajuste em produção se necessário)

# Configurações
DB_FILE = 'redirects.db'
ADMIN_PASSWORD = 'Scorpion@247866'  # Hardcoded para simplicidade - em produção use variável de ambiente ou secrets
PORT = 6363

# Inicializa o banco de dados na primeira execução
def init_db():
    if os.path.exists(DB_FILE):
        return
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE redirects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            origin TEXT UNIQUE NOT NULL,
            destination TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# Função auxiliar para verificar autenticação via header Authorization: Bearer <senha>
def is_authorized():
    auth_header = request.headers.get('Authorization')
    return auth_header == f'Bearer {ADMIN_PASSWORD}'

# Rota raiz: serve o painel web (index.html deve estar em templates/)
@app.route('/', methods=['GET'])
def serve_panel():
    return render_template('index.html')

# Endpoint público: retorna todos os redirecionamentos para o app Windows
@app.route('/api/redirects', methods=['GET'])
def get_redirects():
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT origin, destination FROM redirects')
        rows = cursor.fetchall()
    return jsonify([{'origin': origin, 'destination': destination} for origin, destination in rows])

# Endpoint protegido: adiciona novo redirecionamento
@app.route('/api/redirects', methods=['POST'])
def add_redirect():
    if not is_authorized():
        return jsonify({'error': 'Acesso não autorizado'}), 401

    data = request.get_json(silent=True)

    if not data:
        data = request.form.to_dict()

    if not data:
        return jsonify({'error': 'Nenhum dado recebido'}), 400

    origin = data.get('origin')
    destination = data.get('destination')

    if not origin or not destination:
        return jsonify({'error': 'origin e destination são obrigatórios'}), 400

    origin = origin.strip().lower()
    destination = destination.strip()

    try:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO redirects (origin, destination) VALUES (?, ?)',
                (origin, destination)
            )
            conn.commit()

        return jsonify({'message': 'Redirecionamento adicionado'}), 201

    except sqlite3.IntegrityError:
        return jsonify({'error': 'Este origin já existe'}), 409

    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Endpoint protegido: atualiza destino de um origin existente
@app.route('/api/redirects/<origin>', methods=['PUT'])
def update_redirect(origin):
    if not is_authorized():
        return jsonify({'error': 'Acesso não autorizado'}), 401

    data = request.get_json()
    destination = data.get('destination')

    if not destination:
        return jsonify({'error': 'destination é obrigatório'}), 400

    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'UPDATE redirects SET destination = ? WHERE origin = ?',
            (destination, origin)
        )
        if cursor.rowcount == 0:
            return jsonify({'error': 'Origin não encontrado'}), 404
        conn.commit()

    return jsonify({'message': 'Redirecionamento atualizado'})

# Endpoint protegido: remove um redirecionamento
@app.route('/api/redirects/<origin>', methods=['DELETE'])
def delete_redirect(origin):
    if not is_authorized():
        return jsonify({'error': 'Acesso não autorizado'}), 401

    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM redirects WHERE origin = ?', (origin,))
        if cursor.rowcount == 0:
            return jsonify({'error': 'Origin não encontrado'}), 404
        conn.commit()

    return jsonify({'message': 'Redirecionamento deletado'})

# Endpoint de teste para validar autenticação (útil para o frontend)
@app.route('/auth-test', methods=['GET'])
def auth_test():
    if is_authorized():
        return jsonify({'status': 'autenticado'}), 200
    return jsonify({'error': 'Acesso não autorizado'}), 401

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=PORT, debug=False)