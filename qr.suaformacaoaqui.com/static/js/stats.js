function copiar(texto){

navigator.clipboard.writeText(texto)

}

function copiarLinha(btn){

const row = btn.closest("tr")

let texto=""

row.querySelectorAll("td").forEach(td=>{

texto += td.innerText.trim()+" | "

})

navigator.clipboard.writeText(texto)

}

function copiarTabela(){

let texto=""

document.querySelectorAll("#statsTable tr").forEach(row=>{

row.querySelectorAll("th,td").forEach(cell=>{

texto+=cell.innerText.trim()+"\t"

})

texto+="\n"

})

navigator.clipboard.writeText(texto)

}

function exportarCSV(){

let csv=[]

document.querySelectorAll("#statsTable tr").forEach(row=>{

let linha=[]

row.querySelectorAll("th,td").forEach(cell=>{

linha.push(cell.innerText.replace(/,/g,""))

})

csv.push(linha.join(","))

})

let blob = new Blob([csv.join("\n")],{type:"text/csv"})

let url = window.URL.createObjectURL(blob)

let a=document.createElement("a")

a.href=url

a.download="estatisticas_qr.csv"

a.click()

}
