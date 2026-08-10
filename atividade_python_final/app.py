from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
import sqlite3
from pathlib import Path
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from urllib.request import urlopen, Request
import json
import os

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "tarefas.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "chave-dev-altere-em-producao")
app.config["DEBUG"] = False


def get_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tarefas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            descricao TEXT,
            status TEXT NOT NULL DEFAULT 'Pendente'
                CHECK(status IN ('Pendente', 'Em andamento', 'Concluída')),
            usuario_id INTEGER NOT NULL,
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Faça login para acessar essa página.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


@app.context_processor
def inject_user():
    return {"usuario_logado": session.get("usuario_nome")}


@app.route("/")
def index():
    if "usuario_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/registro", methods=["GET", "POST"])
def registro():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")

        if not nome or not email or not senha:
            flash("Preencha todos os campos.", "danger")
            return render_template("registro.html")

        if len(senha) < 4:
            flash("A senha deve ter pelo menos 4 caracteres.", "danger")
            return render_template("registro.html")

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO usuarios (nome, email, senha) VALUES (?, ?, ?)",
                (nome, email, generate_password_hash(senha))
            )
            conn.commit()
            flash("Cadastro realizado! Agora faça login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Este e-mail já está cadastrado.", "danger")
        finally:
            conn.close()

    return render_template("registro.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")

        conn = get_db()
        usuario = conn.execute(
            "SELECT * FROM usuarios WHERE email = ?", (email,)
        ).fetchone()
        conn.close()

        if usuario and check_password_hash(usuario["senha"], senha):
            session.clear()
            session["usuario_id"] = usuario["id"]
            session["usuario_nome"] = usuario["nome"]
            flash("Login realizado com sucesso!", "success")
            return redirect(url_for("dashboard"))

        flash("E-mail ou senha inválidos.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Você saiu da conta.", "info")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    tarefas = conn.execute(
        "SELECT * FROM tarefas WHERE usuario_id = ? ORDER BY id DESC",
        (session["usuario_id"],)
    ).fetchall()
    conn.close()
    return render_template("dashboard.html", tarefas=tarefas)


@app.route("/nova_tarefa", methods=["GET", "POST"])
@login_required
def nova_tarefa():
    if request.method == "POST":
        titulo = request.form.get("titulo", "").strip()
        descricao = request.form.get("descricao", "").strip()
        status = request.form.get("status", "Pendente")

        if not titulo:
            flash("O título é obrigatório.", "danger")
            return render_template("tarefa_form.html", tarefa=None)

        if status not in ("Pendente", "Em andamento", "Concluída"):
            status = "Pendente"

        conn = get_db()
        conn.execute(
            "INSERT INTO tarefas (titulo, descricao, status, usuario_id) VALUES (?, ?, ?, ?)",
            (titulo, descricao, status, session["usuario_id"])
        )
        conn.commit()
        conn.close()
        flash("Tarefa criada com sucesso!", "success")
        return redirect(url_for("dashboard"))

    return render_template("tarefa_form.html", tarefa=None)


@app.route("/editar/<int:id>", methods=["GET", "POST"])
@login_required
def editar(id):
    conn = get_db()
    tarefa = conn.execute(
        "SELECT * FROM tarefas WHERE id = ? AND usuario_id = ?",
        (id, session["usuario_id"])
    ).fetchone()

    if tarefa is None:
        conn.close()
        flash("Tarefa não encontrada.", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        titulo = request.form.get("titulo", "").strip()
        descricao = request.form.get("descricao", "").strip()
        status = request.form.get("status", "Pendente")

        if not titulo:
            flash("O título é obrigatório.", "danger")
            conn.close()
            return render_template("tarefa_form.html", tarefa=tarefa)

        if status not in ("Pendente", "Em andamento", "Concluída"):
            status = "Pendente"

        conn.execute(
            """UPDATE tarefas
               SET titulo = ?, descricao = ?, status = ?
               WHERE id = ? AND usuario_id = ?""",
            (titulo, descricao, status, id, session["usuario_id"])
        )
        conn.commit()
        conn.close()
        flash("Tarefa atualizada!", "success")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template("tarefa_form.html", tarefa=tarefa)


@app.route("/excluir/<int:id>", methods=["POST", "GET"])
@login_required
def excluir(id):
    conn = get_db()
    conn.execute(
        "DELETE FROM tarefas WHERE id = ? AND usuario_id = ?",
        (id, session["usuario_id"])
    )
    conn.commit()
    conn.close()
    flash("Tarefa excluída.", "info")
    return redirect(url_for("dashboard"))

@app.route("/api/tarefas")
@login_required
def api_tarefas():
    status = request.args.get("status", "").strip()

    conn = get_db()
    if status in ("Pendente", "Em andamento", "Concluída"):
        tarefas = conn.execute(
            "SELECT id, titulo, descricao, status FROM tarefas "
            "WHERE usuario_id = ? AND status = ? ORDER BY id DESC",
            (session["usuario_id"], status)
        ).fetchall()
    else:
        tarefas = conn.execute(
            "SELECT id, titulo, descricao, status FROM tarefas "
            "WHERE usuario_id = ? ORDER BY id DESC",
            (session["usuario_id"],)
        ).fetchall()
    conn.close()

    return jsonify([dict(t) for t in tarefas])


@app.route("/api/progresso")
@login_required
def api_progresso():
    conn = get_db()
    rows = conn.execute(
        """SELECT status, COUNT(*) AS quantidade
           FROM tarefas
           WHERE usuario_id = ?
           GROUP BY status""",
        (session["usuario_id"],)
    ).fetchall()
    conn.close()

    dados = {"Pendente": 0, "Em andamento": 0, "Concluída": 0}
    for row in rows:
        dados[row["status"]] = row["quantidade"]

    return jsonify(dados)

@app.route("/api/frase")
@login_required
def api_frase():
    try:
        req = Request(
            "https://api.adviceslip.com/advice",
            headers={"User-Agent": "PainelTarefas/1.0"}
        )
        with urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
        return jsonify({"advice": data["slip"]["advice"]})
    except Exception:
        return jsonify({
            "advice": "Pequenos passos todos os dias geram grandes resultados."
        })


@app.route("/dashboard/progresso")
@login_required
def progresso():
    return render_template("progresso.html")

@app.route("/api/rest/tarefas", methods=["GET"])
@login_required
def rest_listar():
    conn = get_db()
    tarefas = conn.execute(
        "SELECT id, titulo, descricao, status FROM tarefas "
        "WHERE usuario_id = ? ORDER BY id DESC",
        (session["usuario_id"],)
    ).fetchall()
    conn.close()
    return jsonify([dict(t) for t in tarefas])


@app.route("/api/rest/tarefas/<int:id>", methods=["GET", "PUT", "DELETE"])
@login_required
def rest_tarefa(id):
    conn = get_db()
    tarefa = conn.execute(
        "SELECT * FROM tarefas WHERE id = ? AND usuario_id = ?",
        (id, session["usuario_id"])
    ).fetchone()

    if tarefa is None:
        conn.close()
        return jsonify({"erro": "Tarefa não encontrada."}), 404

    if request.method == "GET":
        resultado = dict(tarefa)
        resultado.pop("usuario_id", None)
        conn.close()
        return jsonify(resultado)

    if request.method == "DELETE":
        conn.execute(
            "DELETE FROM tarefas WHERE id = ? AND usuario_id = ?",
            (id, session["usuario_id"])
        )
        conn.commit()
        conn.close()
        return jsonify({"mensagem": "Tarefa excluída."})

    dados = request.get_json(silent=True) or {}
    titulo = str(dados.get("titulo", tarefa["titulo"])).strip()
    descricao = str(dados.get("descricao", tarefa["descricao"] or "")).strip()
    status = dados.get("status", tarefa["status"])

    if not titulo or status not in ("Pendente", "Em andamento", "Concluída"):
        conn.close()
        return jsonify({"erro": "Dados inválidos."}), 400

    conn.execute(
        """UPDATE tarefas
           SET titulo = ?, descricao = ?, status = ?
           WHERE id = ? AND usuario_id = ?""",
        (titulo, descricao, status, id, session["usuario_id"])
    )
    conn.commit()
    conn.close()

    return jsonify({
        "id": id,
        "titulo": titulo,
        "descricao": descricao,
        "status": status
    })


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
