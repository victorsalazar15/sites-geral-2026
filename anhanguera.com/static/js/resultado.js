document.addEventListener("DOMContentLoaded", function(){

    const botoes = document.querySelectorAll(".xml-button, .rvdd-button");

    botoes.forEach(botao => {

        botao.addEventListener("click", async function(e){

            const url = this.getAttribute("href");

            if(!url || url === "null"){
                e.preventDefault();
                mostrarMensagemIndisponivel(this);
                return;
            }

            try{

                const resposta = await fetch(url, { method: "HEAD" });

                if(!resposta.ok){
                    e.preventDefault();
                    mostrarMensagemIndisponivel(this);
                }

            }catch(err){

                e.preventDefault();
                mostrarMensagemIndisponivel(this);

            }

        });

    });

});


function mostrarMensagemIndisponivel(botao){

    if(botao.nextElementSibling &&
       botao.nextElementSibling.classList.contains("doc-indisponivel")){
        return;
    }

    const aviso = document.createElement("div");

    aviso.className = "doc-indisponivel";
    aviso.innerText = "Documento ainda não disponível.";

    botao.insertAdjacentElement("afterend", aviso);

    // remover após 3 segundos com animação
    setTimeout(() => {

        aviso.classList.add("sumindo");

        setTimeout(() => {
            aviso.remove();
        }, 400);

    }, 3000);

}