/* =========================================================
   ELEMENTOS DO DOM
========================================================= */

const formUpload      = document.getElementById("uploadForm");
const statusBox       = document.getElementById("uploadStatus");
const listaArquivos   = document.getElementById("listaArquivos");
const btnRefresh      = document.getElementById("refreshBtn");
const boxVendedores   = document.getElementById("listaVendedores");


/* =========================================================
   INICIAR PAINEL
========================================================= */

function iniciarPainel(){

configurarUpload();
configurarBotaoAtualizar();

carregarArquivos();
carregarVendedores();

}


/* =========================================================
   UPLOAD
========================================================= */

function configurarUpload(){

if(!formUpload) return;

formUpload.addEventListener("submit", async function(e){

e.preventDefault();

const formData = new FormData(formUpload);
const botao = formUpload.querySelector("button");

if(botao) botao.disabled = true;

statusBox.innerText = "Enviando arquivo...";

try{

const resposta = await fetch("/privado/upload",{
method:"POST",
body:formData
});

const json = await resposta.json();

if(json.sucesso){

statusBox.innerText = "Upload realizado com sucesso.";

formUpload.reset();

carregarArquivos();

}else{

statusBox.innerText = json.erro || "Erro no upload.";

}

}catch(err){

statusBox.innerText = "Erro de conexão com o servidor.";

}

if(botao) botao.disabled = false;

});

}


/* =========================================================
   BOTÃO ATUALIZAR
========================================================= */

function configurarBotaoAtualizar(){

if(!btnRefresh) return;

btnRefresh.addEventListener("click", ()=>{

carregarArquivos();
carregarVendedores();

});

}


/* =========================================================
   LISTAR ARQUIVOS ORGANIZADOS POR TITULO
========================================================= */

async function carregarArquivos(){

if(!listaArquivos) return;

listaArquivos.innerHTML = "Carregando arquivos...";

try{

const r = await fetch("/privado/listar",{cache:"no-store"});

if(!r.ok) throw new Error();

const data = await r.json();

if(!Array.isArray(data) || !data.length){
listaArquivos.innerHTML = "Nenhum arquivo enviado.";
return;
}

/* =========================================================
   AGRUPAR POR TITULO
========================================================= */

const grupos = {};

data.forEach(item=>{

const titulo = item.titulo || "Sem título";

if(!grupos[titulo]) grupos[titulo] = [];

grupos[titulo].push(item);

});


let html = "";


/* =========================================================
   GERAR HTML
========================================================= */

for(const titulo in grupos){

html += `
<div class="grupo-arquivos">

<h3 class="titulo-grupo">
${escapeHTML(titulo)}
</h3>

<div class="grid">
`;

grupos[titulo].forEach(arq=>{

const arquivo = arq.arquivo;
const tipo = arq.tipo;

if(tipo === "img"){

html += `
<div class="card arquivo-item">

<img src="/privado/img/${encodeURIComponent(arquivo)}" loading="lazy">

<div class="nome">${escapeHTML(arquivo)}</div>

<button
class="btn-apagar"
data-arquivo="${escapeHTML(arquivo)}"
data-tipo="${tipo}"
>
Apagar
</button>

</div>
`;

}

else if(tipo === "video"){

html += `
<div class="card arquivo-item">

<video controls preload="metadata">
<source src="/privado/video/${encodeURIComponent(arquivo)}">
</video>

<div class="nome">${escapeHTML(arquivo)}</div>

<button
class="btn-apagar"
data-arquivo="${escapeHTML(arquivo)}"
data-tipo="${tipo}"
>
Apagar
</button>

</div>
`;

}

});

html += `
</div>
</div>
`;

}

listaArquivos.innerHTML = html;

}catch(err){

listaArquivos.innerHTML = "Erro ao carregar arquivos.";

}

}


/* =========================================================
   CARREGAR VENDEDORES
========================================================= */

async function carregarVendedores(){

if(!boxVendedores) return;

boxVendedores.innerHTML = "Carregando colaboradores...";

try{

const r = await fetch("/privado/vendedores",{cache:"no-store"});

if(!r.ok) throw new Error();

const vendedores = await r.json();

if(!Array.isArray(vendedores) || !vendedores.length){

boxVendedores.innerHTML = "Nenhum colaborador encontrado.";
return;

}

let html = "";

vendedores.forEach(v=>{

html += `
<div class="vendedor">

<div class="nome">${escapeHTML(v.nome)}</div>

<input
type="text"
value="${escapeHTML(v.link)}"
readonly
id="link_${v.id}"
>

<button onclick="copiarLink('link_${v.id}')">
Copiar link
</button>

</div>
`;

});

boxVendedores.innerHTML = html;

}catch(err){

boxVendedores.innerHTML = "Erro ao carregar colaboradores.";

}

}


/* =========================================================
   COPIAR LINK
========================================================= */

function copiarLink(id){

const input = document.getElementById(id);

if(!input) return;

navigator.clipboard.writeText(input.value)
.then(()=>{

alert("Link copiado");

})
.catch(()=>{

input.select();
document.execCommand("copy");

});

}


/* =========================================================
   SANITIZAÇÃO
========================================================= */

function escapeHTML(text){

if(!text) return "";

return text
.replace(/&/g,"&amp;")
.replace(/</g,"&lt;")
.replace(/>/g,"&gt;")
.replace(/"/g,"&quot;")
.replace(/'/g,"&#039;");

}



/* =========================================================
   APAGAR ARQUIVO
========================================================= */

document.addEventListener("click", async function(e){

const btn = e.target.closest(".btn-apagar");
if(!btn) return;

const arquivo = btn.dataset.arquivo;
const tipo = btn.dataset.tipo;

if(!confirm("Deseja realmente apagar este arquivo?")) return;

try{

const r = await fetch("/privado/apagar",{
method:"POST",
headers:{
"Content-Type":"application/json"
},
body:JSON.stringify({
arquivo,
tipo
})
});

if(!r.ok) throw new Error();

btn.closest(".arquivo-item").remove();

}catch(err){

alert("Erro ao apagar arquivo");

}

});


/* =========================================================
   START
========================================================= */

document.addEventListener("DOMContentLoaded", iniciarPainel);