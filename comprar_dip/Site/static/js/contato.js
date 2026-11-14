document.addEventListener("DOMContentLoaded", function () {

    fetch("/especialista_rr")
        .then(response => response.json())
        .then(data => {

            if (!data || !data.nome) {
                return;
            }

            const nome = data.nome || "Especialista";
            const foto = data.foto ? data.foto : "/static/img/avatar-placeholder.webp";
            const whatsapp = data.whatsapp || "";
            const telegram = data.telegram || "";
            const email = data.email || "";

            document.getElementById("espNome").textContent = nome;
            document.getElementById("espFoto").src = foto;

            // WhatsApp
            if (whatsapp) {
                const numero = whatsapp.replace(/\D/g, '');
                document.getElementById("btnWhats").href =
                    "https://wa.me/" + numero + "?text=Olá, gostaria de mais informações.";
            } else {
                document.getElementById("btnWhats").style.display = "none";
            }

            // Telegram
            if (telegram) {
                const username = telegram.replace("@", "");
                document.getElementById("btnTelegram").href =
                    "https://t.me/" + username;
            } else {
                document.getElementById("btnTelegram").style.display = "none";
            }

            // Email
            if (email) {
                document.getElementById("btnEmail").href =
                    "mailto:" + email;
            } else {
                document.getElementById("btnEmail").style.display = "none";
            }

        })
        .catch(error => {
            console.error("Erro ao carregar especialista:", error);
        });

});
