const qrCanvas=document.getElementById("qrPreview")
const linkInput=document.getElementById("link")
const corInput=document.getElementById("cor")
const fundoInput=document.getElementById("fundo")
const logoInput=document.getElementById("logo")
const previewImage=document.getElementById("previewImage")

let logoImg=null

function calcularTamanhoLogo(img,porcentagem,canvasSize){
const max=canvasSize*porcentagem
const ratio=img.width/img.height
let largura,altura
if(ratio>=1){
largura=max
altura=largura/ratio
}else{
altura=max
largura=altura*ratio
}
return{largura,altura}
}

function desenharQR(){
if(!qrCanvas)return

const valor=linkInput?.value||"https://example.com"
const cor=corInput?.value||"#000000"
const fundo=fundoInput?.value||"#ffffff"

QRCode.toCanvas(qrCanvas,valor,{
width:280,
margin:1,
color:{dark:cor,light:fundo}
},function(){

if(!logoImg)return

const ctx=qrCanvas.getContext("2d")

const{largura,altura}=calcularTamanhoLogo(logoImg,0.20,qrCanvas.width)

const x=(qrCanvas.width-largura)/2
const y=(qrCanvas.height-altura)/2

const borda=8

ctx.fillStyle="#ffffff"
ctx.fillRect(x-borda,y-borda,largura+borda*2,altura+borda*2)

ctx.drawImage(logoImg,x,y,largura,altura)

})
}

function carregarLogo(file){

const reader=new FileReader()

reader.onload=function(e){

logoImg=new Image()

logoImg.onload=desenharQR

logoImg.src=e.target.result

if(previewImage){
previewImage.src=e.target.result
previewImage.style.display="block"
}

}

reader.readAsDataURL(file)

}

function removerLogoPreview(){

logoImg=null

if(previewImage){
previewImage.style.display="none"
}

desenharQR()

}

if(linkInput)linkInput.addEventListener("input",desenharQR)
if(corInput)corInput.addEventListener("input",desenharQR)
if(fundoInput)fundoInput.addEventListener("input",desenharQR)

if(logoInput){

logoInput.addEventListener("change",()=>{

const file=logoInput.files[0]

if(file){
carregarLogo(file)
}else{
removerLogoPreview()
}

})

}

window.addEventListener("DOMContentLoaded",()=>{

if(typeof imagemAntigaURL!=="undefined"&&imagemAntigaURL){

logoImg=new Image()

logoImg.onload=desenharQR

logoImg.src=imagemAntigaURL

if(previewImage){
previewImage.src=imagemAntigaURL
previewImage.style.display="block"
}

}

desenharQR()

})