    function toggleCard(id) {
        var cardBody = document.getElementById("cardBody" + id);
        cardBody.style.display = (cardBody.style.display === "none" || cardBody.style.display === "") ? "block" : "none";
    }

    function confirmDelete(id) {
        $("#confirmDeleteBtn").attr("href", "delete.php?id=" + id);
        $("#confirmDeleteModal").modal("show");
    }

    // Pesquisa dinâmica
    $(document).ready(function() {
        $("#search").on("keyup", function() {
            var value = $(this).val().toLowerCase();
            $(".aluno").filter(function() {
                $(this).toggle($(this).text().toLowerCase().indexOf(value) > -1);
            });
        });

        // Limpar parâmetros da URL após ação
        if (window.location.href.indexOf("?") > -1) {
            window.history.replaceState({}, document.title, window.location.pathname);
        }
    });
