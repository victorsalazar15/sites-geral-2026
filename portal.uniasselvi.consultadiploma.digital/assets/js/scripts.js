document.getElementById("form_registro").addEventListener("submit", function (e) {
    e.preventDefault(); // Impede o envio para o site da Uniasselvi

    const codigo = document.getElementById("id").value.trim(); // valor do input
    const resultadoDiv = document.getElementById("resultado"); // opcional, se quiser mostrar erro ali

    if (codigo === "") {
        if (resultadoDiv) {
            resultadoDiv.innerHTML = "<p style='color: red;'>Por favor, digite um código válido.</p>";
        } else {
            alert("Por favor, digite um código válido.");
        }
        return;
    }

    fetch(`resultado/index.php?codigo=${codigo}&verificar=true`)
        .then(response => response.text())
        .then(data => {
            if (data.includes("Código de consulta não encontrado")) {
                if (resultadoDiv) {
                    resultadoDiv.innerHTML = "<p style='color: red;'>Nenhum registro encontrado para esse código.</p>";
                } else {
                    alert("Código não encontrado.");
                }
            } else {
                window.location.href = `resultado/index.php?codigo=${codigo}`;
            }
        })
        .catch(error => {
            console.error("Erro na requisição:", error);
            if (resultadoDiv) {
                resultadoDiv.innerHTML = "<p style='color: red;'>Erro ao buscar os dados.</p>";
            } else {
                alert("Erro ao buscar os dados.");
            }
        });
});
