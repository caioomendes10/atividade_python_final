function aplicarTema() {
    const escuro = localStorage.getItem("modoEscuro") === "true";
    document.body.classList.toggle("dark-mode", escuro);
}

function alternarTema() {
    const escuro = document.body.classList.toggle("dark-mode");
    localStorage.setItem("modoEscuro", escuro);
}

document.addEventListener("DOMContentLoaded", () => {
    aplicarTema();
    const botao = document.getElementById("darkMode");
    if (botao) botao.addEventListener("click", alternarTema);

    const filtro = document.getElementById("filtroStatus");
    if (filtro) filtro.addEventListener("change", carregarTarefas);
});

async function carregarTarefas() {
    const filtro = document.getElementById("filtroStatus");
    const container = document.getElementById("tarefasContainer");
    if (!filtro || !container) return;

    const status = filtro.value;
    const url = status ? `/api/tarefas?status=${encodeURIComponent(status)}` : "/api/tarefas";

    try {
        const resposta = await fetch(url);
        const tarefas = await resposta.json();

        container.innerHTML = "";
        tarefas.forEach(tarefa => {
            const classe = tarefa.status
                .toLowerCase()
                .replaceAll(" ", "-")
                .replace("ã", "a");

            const badge = tarefa.status === "Pendente"
                ? "text-bg-warning"
                : tarefa.status === "Em andamento"
                    ? "text-bg-primary"
                    : "text-bg-success";

            container.innerHTML += `
                <div class="col-md-6 col-lg-4 tarefa-item">
                    <div class="card task-card h-100 shadow-sm border-0 status-${classe}">
                        <div class="card-body d-flex flex-column">
                            <div class="d-flex justify-content-between gap-2">
                                <h5 class="card-title fw-bold">${escapeHtml(tarefa.titulo)}</h5>
                                <span class="badge ${badge}">${escapeHtml(tarefa.status)}</span>
                            </div>
                            <p class="card-text text-muted flex-grow-1">${escapeHtml(tarefa.descricao || "Sem descrição.")}</p>
                            <div class="d-flex gap-2">
                                <a href="/editar/${tarefa.id}" class="btn btn-outline-primary btn-sm">
                                    <i class="bi bi-pencil"></i> Editar
                                </a>
                                <form method="post" action="/excluir/${tarefa.id}" onsubmit="return confirm('Excluir esta tarefa?')">
                                    <button class="btn btn-outline-danger btn-sm">
                                        <i class="bi bi-trash"></i> Excluir
                                    </button>
                                </form>
                            </div>
                        </div>
                    </div>
                </div>`;
        });

        document.getElementById("contador").textContent = `${tarefas.length} tarefa(s)`;

        if (tarefas.length === 0) {
            container.innerHTML = `
                <div class="col-12">
                    <div class="alert alert-light border text-center py-5">
                        <i class="bi bi-inbox display-5"></i>
                        <h4 class="mt-3">Nenhuma tarefa encontrada</h4>
                    </div>
                </div>`;
        }
    } catch (erro) {
        console.error("Erro ao carregar tarefas:", erro);
    }
}

function escapeHtml(texto) {
    const div = document.createElement("div");
    div.textContent = texto;
    return div.innerHTML;
}
