document.getElementById("consultaForm").addEventListener("submit", function (e) {
    e.preventDefault(); // Impede o envio tradicional do formulário

    const codigo = document.getElementById("codigo").value.trim();
    const resultadoDiv = document.getElementById("resultado");

    if (codigo === "") {
        resultadoDiv.innerHTML = "<p style='color: red;'>Por favor, digite um código válido.</p>";
        return;
    }

    fetch(`resultado/index.php?codigo=${codigo}&verificar=true`)
        .then(response => response.text())
        .then(data => {
            if (data.includes("Código de consulta não encontrado")) {
                resultadoDiv.innerHTML = "<p style='color: red;'>Nenhum registro encontrado para esse código.</p>";
            } else {
                // Se encontrou o código, redireciona para a página de resultados
                window.location.href = `resultado/index.php?codigo=${codigo}`;
            }
        })
        .catch(error => {
            console.error("Erro na requisição:", error);
            resultadoDiv.innerHTML = "<p style='color: red;'>Erro ao buscar os dados.</p>";
        });
});
