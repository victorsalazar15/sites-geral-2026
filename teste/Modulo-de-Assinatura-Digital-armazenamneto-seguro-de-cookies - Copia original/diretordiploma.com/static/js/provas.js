/* =========================================================
   SISTEMA DE PROVAS SOCIAIS
========================================================= */

document.addEventListener("DOMContentLoaded", iniciarSistema);


/* =========================================================
   INICIALIZAÇÃO
========================================================= */

function iniciarSistema(){

    viewer = document.getElementById("mediaViewer");
    viewerMedia = document.getElementById("viewerMedia");
    btnPrev = document.getElementById("viewerPrev");
    btnNext = document.getElementById("viewerNext");
    btnClose = document.getElementById("viewerClose");

    carregarProvas();
    protegerInterface();
    configurarViewer();

}


function configurarViewer(){

if(!viewer) return;

btnNext?.addEventListener("click", proximo);
btnPrev?.addEventListener("click", anterior);
btnClose?.addEventListener("click", fecharViewer);

viewer.addEventListener("click", e=>{
if(e.target.classList.contains("viewer-overlay")){
fecharViewer();
}
});

}


/* =========================================================
   CARREGAR PROVAS DO BACKEND
========================================================= */

async function carregarProvas(){

    const container = document.getElementById("provasContainer");
    if(!container) return;

    try{

        const resposta = await fetch("/privado/tokens",{cache:"no-store"});
        if(!resposta.ok) throw new Error();

        const data = await resposta.json();

        let html = "";

        /* =================================================
           FORMATO NOVO (AGRUPADO POR TÍTULO)
        ================================================= */

        if(!data.imagens && !data.videos){

            for(const coluna in data){

                const itens = data[coluna];
                if(!Array.isArray(itens) || !itens.length) continue;

                html += criarBlocoColuna(coluna,itens);

            }

        }

        /* =================================================
           FORMATO ANTIGO (COMPATIBILIDADE)
        ================================================= */

        else{

            if(data.imagens?.length){

                html += `<div class="linha-coluna">`;

                data.imagens.forEach(token=>{
                    if(!tokenValido(token)) return;
                    html += criarImagem(token);
                });

                html += `</div>`;
            }

            if(data.videos?.length){

                html += `<div class="linha-coluna">`;

                data.videos.forEach(token=>{
                    if(!tokenValido(token)) return;
                    html += criarVideo(token);
                });

                html += `</div>`;
            }

        }

        container.innerHTML = html;

        configurarPlayers();
        configurarScroll();

    }
    catch(e){

        console.error(e);
        container.innerHTML = "Erro ao carregar provas.";

    }

}


/* =========================================================
   CRIAR BLOCO DE COLUNA
========================================================= */

function criarBlocoColuna(titulo,itens){

    let html = `
    <div class="bloco-coluna">

        <div class="seta-scroll seta-esquerda" data-dir="left">
            <span>‹</span>
        </div>

        <div class="seta-scroll seta-direita" data-dir="right">
            <span>›</span>
        </div>

        <h2 class="titulo-coluna">${escapeHTML(titulo)}</h2>

        <div class="linha-coluna">
    `;

    itens.forEach(item=>{

        const token = item.token;
        const tipo  = item.tipo;

        if(!tokenValido(token)) return;

        if(tipo === "img"){
            html += criarImagem(token);
        }

        if(tipo === "video"){
            html += criarVideo(token);
        }

    });

    html += `
        </div>
    </div>
    `;

    return html;

}


/* =========================================================
   TEMPLATE IMAGEM
========================================================= */

function criarImagem(token){

return `
<div class="card">

<img
src="/privado/media/${token}"
loading="lazy"
>

</div>
`;

}


/* =========================================================
   TEMPLATE VIDEO
========================================================= */

function criarVideo(token){

return `
<div class="card">

<video
autoplay
muted
loop
controls
playsinline
preload="metadata"
controlslist="nodownload"
disablePictureInPicture
data-token="${token}"
>

<source src="/privado/media/${token}" type="video/mp4">

</video>

</div>
`;

}


/* =========================================================
   CONFIGURAR PLAYER DE VIDEO
========================================================= */

function configurarPlayers(){

document.querySelectorAll("video").forEach(video=>{

video.addEventListener("click",()=>{

if(video.muted) video.muted = false;

});

video.addEventListener("contextmenu",e=>{
e.preventDefault();
});

});

}


/* =========================================================
   CONTROLE DE SCROLL (SETAS)
========================================================= */

function configurarScroll(){

document.querySelectorAll(".seta-scroll").forEach(seta=>{

seta.addEventListener("click",function(){

const bloco = this.closest(".bloco-coluna");
const linha = bloco.querySelector(".linha-coluna");

const dir = this.dataset.dir;

const distancia = 300;

if(dir==="left"){
linha.scrollBy({left:-distancia,behavior:"smooth"});
}

if(dir==="right"){
linha.scrollBy({left:distancia,behavior:"smooth"});
}

});

});

}


/* =========================================================
   VALIDAR TOKEN
========================================================= */

function tokenValido(token){

return /^[a-f0-9]{8,64}$/i.test(token);

}


/* =========================================================
   ESCAPAR HTML
========================================================= */

function escapeHTML(text){

return text
.replace(/&/g,"&amp;")
.replace(/</g,"&lt;")
.replace(/>/g,"&gt;")
.replace(/"/g,"&quot;")
.replace(/'/g,"&#039;");

}


/* =========================================================
   PROTEÇÕES FRONTEND
========================================================= */

function protegerInterface(){

document.addEventListener("keydown",e=>{

const tecla = e.key.toLowerCase();

if(
e.key==="PrintScreen" ||
(e.ctrlKey && ["s","u","p","a"].includes(tecla)) ||
(e.ctrlKey && e.shiftKey && ["i","j","c"].includes(tecla)) ||
(e.key==="F12")
){
e.preventDefault();
}

});

}


/* =========================================================
   MEDIA VIEWER
========================================================= */

let medias = [];
let indiceAtual = 0;

let viewer;
let viewerMedia;
let btnPrev;
let btnNext;
let btnClose;


/* =========================================================
   COLETAR MIDIAS
========================================================= */

function atualizarListaMidias(){

medias = [];

document.querySelectorAll("#provasContainer img, #provasContainer video")
.forEach(el=>{

medias.push({
tipo: el.tagName.toLowerCase(),
element: el
});

});

}


/* =========================================================
   ABRIR VIEWER
========================================================= */

function abrirViewer(index){

indiceAtual = index;

renderViewer();

viewer.classList.remove("hidden");

}


/* =========================================================
   FECHAR VIEWER
========================================================= */

function fecharViewer(){

const media = medias[indiceAtual];

if(media && media.element && media.element.__parent){

media.element.__parent.appendChild(media.element);

}

viewer.classList.add("hidden");
viewerMedia.innerHTML = "";

}


/* =========================================================
   RENDER MEDIA
========================================================= */

function renderViewer(){

const media = medias[indiceAtual];
if(!media) return;

viewerMedia.innerHTML = "";

/* move o elemento original */
const element = media.element;

/* guarda o card original */
element.__parent = element.parentNode;

/* remove do card */
element.__parent.removeChild(element);

/* ajusta comportamento no modal */

if(element.tagName === "VIDEO"){
element.controls = true;
element.muted = false;
element.autoplay = true;
}

/* adiciona no viewer */

viewerMedia.appendChild(element);

}

/* =========================================================
   NAVEGAÇÃO
========================================================= */

function proximo(){

indiceAtual++;

if(indiceAtual >= medias.length){
indiceAtual = 0;
}

renderViewer();

}

function anterior(){

indiceAtual--;

if(indiceAtual < 0){
indiceAtual = medias.length - 1;
}

renderViewer();

}


/* =========================================================
   EVENTOS DO VIEWER
========================================================= */

function configurarViewer(){

if(!viewer) return;

btnNext?.addEventListener("click", proximo);
btnPrev?.addEventListener("click", anterior);
btnClose?.addEventListener("click", fecharViewer);

viewer.addEventListener("click", e=>{
if(e.target.classList.contains("viewer-overlay")){
fecharViewer();
}
});

/* swipe mobile */

let startX = 0;

viewer.addEventListener("touchstart", e=>{
startX = e.touches[0].clientX;
});

viewer.addEventListener("touchend", e=>{

const endX = e.changedTouches[0].clientX;
const diff = startX - endX;

if(Math.abs(diff) < 50) return;

diff > 0 ? proximo() : anterior();

});

}


/* =========================================================
   SWIPE MOBILE
========================================================= */

let startX = 0;

if(viewer){

viewer.addEventListener("touchstart", e=>{
startX = e.touches[0].clientX;
});

viewer.addEventListener("touchend", e=>{

let endX = e.changedTouches[0].clientX;

let diff = startX - endX;

if(Math.abs(diff) < 50) return;

if(diff > 0){
proximo();
}else{
anterior();
}

});

}


/* =========================================================
   CLICK NAS MIDIAS (CORRIGIDO)
========================================================= */

document.addEventListener("click", function(e){

const card = e.target.closest(".card");
if(!card) return;

/* pega a mídia do card */

const media = card.querySelector("img,video");
if(!media) return;

/* atualiza lista */

atualizarListaMidias();

/* pega todas as mídias */

const lista = document.querySelectorAll("#provasContainer img, #provasContainer video");

/* encontra índice */

const index = Array.prototype.indexOf.call(lista, media);

if(index >= 0){
abrirViewer(index);
}

});


/* =========================================================
   MENSAGEM AUTOMÁTICA WHATSAPP / TELEGRAM
========================================================= */

document.addEventListener("DOMContentLoaded", function(){

const mensagem = encodeURIComponent(
"Olá, acabei de ver as provas sociais e fiquei confiante no processo. Podemos dar continuidade?"
);

/* WhatsApp */

document.querySelectorAll(".btn.whatsapp").forEach(btn=>{

const numero = btn.getAttribute("href").replace("https://wa.me/","");

btn.href = `https://wa.me/${numero}?text=${mensagem}`;

});

/* Telegram */

document.querySelectorAll(".btn.telegram").forEach(btn=>{

const usuario = btn.getAttribute("href").replace("https://t.me/","");

btn.href = `https://t.me/${usuario}?text=${mensagem}`;

});

});