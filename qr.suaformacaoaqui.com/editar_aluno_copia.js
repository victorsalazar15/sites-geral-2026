    // PopUp SIM ou NÃO ---------------------------------------------------------------------------------
$(document).ready(function() {
    $('#editBtn').click(function() {
        $('.field-value').hide();
        $('.edit-field').removeClass('hidden');
        $('#editBtn').hide();
        $('#saveChanges').removeClass('hidden');
    });

    $('#saveChanges').click(function() {
        $('#confirmPopup').removeClass('hidden');
        $('#popupOverlay').removeClass('hidden');
        $('#confirmCode').val('');
        $('#confirmYes').attr('disabled', true).removeClass('active');
    });

    $('#confirmCode').on('input', function() {
        if ($(this).val() === '1234') {
            $('#confirmYes').attr('disabled', false).addClass('active');
        } else {
            $('#confirmYes').attr('disabled', true).removeClass('active');
        }
    });

    $('#confirmNo, #popupOverlay').click(function() {
        $('#confirmPopup').addClass('hidden');
        $('#popupOverlay').addClass('hidden');
    });

    $('#confirmYes').click(function() {
        $('#confirmPopup').addClass('hidden');
        $('#popupOverlay').addClass('hidden');

        var formData = new FormData($('#editUserForm')[0]);

        $.ajax({
            url: '/aluno/salvar_detalhes',
            type: 'POST',
            data: formData,
            processData: false,
            contentType: false,
            success: function(response) {
                showNotification("Alterações salvas com sucesso!", "success");
                setTimeout(function() {
                    location.reload();
                }, 3000); // Aguarda 3 segundos para atualizar a página
            },
            error: function() {
                showNotification("Erro ao salvar as alterações.", "error");
            }
        });
    });
});


// Salvar botão -----------------------------------------------------------------------------------------------------------
function uploadDocumento(user_id, documento) {
    var formData = new FormData();
    var fileInput = document.getElementById(documento + "-file");

    if (fileInput.files.length === 0) {
        showNotification("Selecione um arquivo antes de enviar.", "error", true);
        return;
    }

    formData.append("user_id", user_id);
    formData.append("documento", documento);
    formData.append(documento, fileInput.files[0]);

    $.ajax({
        url: '/aluno/upload_documentos', 
        type: 'POST',
        data: formData,
        processData: false,
        contentType: false,
        success: function(response) {
            console.log("Resposta do servidor:", response);
            
            if (response.includes("sucesso")) {
                showNotification("Documento enviado com sucesso!", "success", true);
            } else {
                showNotification("Erro ao enviar o documento: " + response, "error", true);
            }
            location.reload();
        },
        error: function(xhr, status, error) {
            console.error("Erro AJAX:", xhr.responseText);
            showNotification("Erro no envio: " + xhr.responseText, "error", true);
            location.reload();
        }
    });
}

// Função para ativar ou desativar documentos (mover entre colunas ativas e inativas)
function alterarStatusDocumento(user_id, documento, acao) {
    $.ajax({
        url: '/aluno/alterar_status_documento', // Certifique-se de que este caminho está correto
        type: 'POST',
        data: {
            user_id: user_id,
            documento: documento,
            acao: acao
        },
        success: function(response) {
            if (response.includes("sucesso")) {
                let mensagem = acao === "ativar" 
                    ? `O documento ${documento} foi ativado com sucesso!` 
                    : `O documento ${documento} foi desativado com sucesso!`;
                showNotification(mensagem, "success", true);
            } else {
                showNotification("Erro ao atualizar status: " + response, "error", true);
            }
            location.reload();
        },
        error: function(xhr, status, error) {
            console.error("Erro ao alterar status do documento:", error);
            showNotification("Erro ao alterar status do documento.", "error", true);
            location.reload();
        }
    });
}

// Notificação personalizada ----------------------------------------------------------------------------------------
function showNotification(message, type, persist = false) {
    let container = document.getElementById("notification-container");

    if (!container) {
        // Se o container não existir, criamos ele
        container = document.createElement("div");
        container.id = "notification-container";
        document.body.appendChild(container);
    }

    let notification = document.createElement("div");
    notification.className = `notification ${type}`;
    notification.innerHTML = `
        <span>${message}</span>
        <span class="close-btn">&times;</span>
    `;

    container.appendChild(notification);

    // Fecha ao clicar no botão de fechar
    notification.querySelector(".close-btn").addEventListener("click", function () {
        notification.classList.add("fade-out");
        setTimeout(() => notification.remove(), 500);
    });

    // Se for uma notificação persistente, salvamos no localStorage
    if (persist) {
        localStorage.setItem("notificationMessage", message);
        localStorage.setItem("notificationType", type);
    }

    // Remove automaticamente após 5 segundos
    setTimeout(() => {
        notification.classList.add("fade-out");
        setTimeout(() => notification.remove(), 500);
        
        // Remove do localStorage quando a notificação desaparecer
        localStorage.removeItem("notificationMessage");
        localStorage.removeItem("notificationType");
    }, 5000);
}

// **Exibir notificação salva ao carregar a página**
document.addEventListener("DOMContentLoaded", function () {
    let savedMessage = localStorage.getItem("notificationMessage");
    let savedType = localStorage.getItem("notificationType");

    if (savedMessage && savedType) {
        showNotification(savedMessage, savedType, false);
    }
});


// Função para abrir imagem em tela cheia ----------------------------------------------------------------------------------
function openFullscreen(imageSrc) {
    document.getElementById("fullscreenImage").src = imageSrc;
    document.getElementById("fullscreenModal").classList.remove("hidden");
}

// Fechar modal ao clicar no "X" ou fora da imagem
function closeFullscreen() {
    document.getElementById("fullscreenModal").classList.add("hidden");
}


// Atualização de estado e de cidade ----------------------------------------------------------------------------------------
    const estadoSelect = document.querySelector('select[name="estado"]');
    const cidadeSelect = document.querySelector('select[name="cidade_conclusao_superior"]');

    if (estadoSelect) {
        estadoSelect.addEventListener('change', function () {
            const estadoId = this.value;
            cidadeSelect.innerHTML = '<option>Carregando...</option>';

            fetch("/carregar_cidades", {
                method: "POST",
                headers: {
                    "Content-Type": "application/x-www-form-urlencoded"
                },
                body: `estado_id=${estadoId}`
            })
            .then(res => res.json())
            .then(cidades => {
                cidadeSelect.innerHTML = '<option value="">Selecione a Cidade</option>';
                cidades.forEach(cidade => {
                    const option = document.createElement("option");
                    option.value = cidade.nome;
                    option.textContent = cidade.nome;
                    cidadeSelect.appendChild(option);
                });
            })
            .catch(err => {
                console.error("Erro ao carregar cidades:", err);
                cidadeSelect.innerHTML = '<option value="">Erro ao carregar</option>';
            });
        });
    }

// Função para gerar XML ----------------------------------------------------------------------------------------
function gerarXml(userId) {
    fetch("/aluno/gerar_xml", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: `user_id=${userId}`
    })
    .then(async res => {
        const text = await res.text();
        if (res.ok) {
            showNotification(text, "success");
            setTimeout(() => location.reload(), 2000);
        } else {
            showNotification(text || "Erro ao gerar XML", "error");
        }
    })
    .catch(err => {
        console.error(err);
        showNotification("Erro ao conectar ao servidor", "error");
    });
}


// === Navegação para rotas do Flask com fallback de dd_token ===
function _hasCookie(name) {
  return document.cookie.split(';').some(c => c.trim().startsWith(name + '='));
}

function _goToPython(nextPath) {
  // 1) Se já tem cookie "dd_token", vai direto
  if (_hasCookie('dd_token')) {
    window.location.href = nextPath;
    return;
  }

  // 2) Sem cookie: tenta pegar do localStorage e mandar via querystring (?dd_token=)
  try {
    const token = localStorage.getItem('dd_token');
    if (!token) {
      window.location.href = '/page_privada/login.php';
      return;
    }
    const sep = nextPath.includes('?') ? '&' : '?';
    window.location.href = `${nextPath}${sep}dd_token=${encodeURIComponent(token)}`;
  } catch (_) {
    window.location.href = '/page_privada/login.php';
  }
}



// === Botões novos (usados no HTML) — ATENÇÃO aos paths corretos ===
// Seus blueprints estão em /aluno/diplomas, /aluno/historicos, /aluno/declaracoes
function gerarDiploma(userId) {
  _goToPython(`/aluno/diplomas/view?user_id=${encodeURIComponent(userId)}`);
}
function gerarHistorico(userId) {
  _goToPython(`/aluno/historicos/view?user_id=${encodeURIComponent(userId)}`);
}
function gerarDeclaracaoConclusao(userId) {
  _goToPython(`/aluno/declaracoes/view?user_id=${encodeURIComponent(userId)}`);
}

// Expor para os onclicks do HTML
window.gerarDiploma = gerarDiploma;
window.gerarHistorico = gerarHistorico;
window.gerarDeclaracaoConclusao = gerarDeclaracaoConclusao;




// ====================== Formatação de texto MEC (DOU = última data) ======================
function formatarReconhecimentoAutomaticamente(textoBruto) {
  const S = v => (v == null ? "" : String(v));
  const linhas = S(textoBruto).split(/\r?\n/);

  // Regras
  const BAD_LINE_RE = /\b(aumento|redu[cç][aã]o)\s+de\s+vagas\b/i;                  // remove linha inteira
  const REMOVE_TOKENS_RE = /\b(Vinculado ao Ciclo Avaliativo|Anterior|Pr[oó]ximo)\b/gi;
  const EAD_RE = /[\(\[]?\s*\bE\.?\s*A\.?\s*D\b\s*[\)\]]?/gi;
  const DATE_RE = /(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})/g;

  const SPACES = s => S(s)
    .replace(/\s{2,}/g,' ')
    .replace(/\s+,/g, ',')
    .replace(/,\s*/g, ', ')
    .replace(/\s*-\s*/g, ' - ')
    .trim();

  function normalizarData(d) {
    d = S(d).replace(/[^\d/.-]/g, '').trim();
    const m = d.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$/);
    if (!m) return d;
    const y = m[3].length === 2 ? '20' + m[3] : m[3];
    return `${m[1].padStart(2,'0')}/${m[2].padStart(2,'0')}/${y}`;
  }

  function extrairDatas(texto) {
    return (S(texto).match(DATE_RE) || []).map(normalizarData);
  }

function properTipo(texto) {
  const t = S(texto).toLowerCase();

  if (/\brenova(ç|c)[aã]o\s+de\s+reconhecimento\b/.test(t))
    return 'Renovação de Reconhecimento de Curso';
  if (/\breconhecimento\b/.test(t))
    return 'Reconhecimento de Curso';
  if (/\bautoriza(ç|c)[aã]o\b/.test(t))
    return 'Autorização de Curso';
  if (/\brecredenciamento\b/.test(t))
    return 'Recredenciamento da Instituição';
  if (/\bcredenciamento\b/.test(t))
    return 'Credenciamento da Instituição';
  if (/\bcria(ç|c)[aã]o(\s+de\s+curso)?\b/.test(t))
    return 'Criação de Curso';

  return '';
}

function properAto(texto) {
  const t = S(texto).toLowerCase();
  if (/\bportaria\s+normativa\b/.test(t)) return 'Portaria Normativa';
  if (/\bportaria\b/.test(t))            return 'Portaria';
  if (/\bresolu(ç|c)[aã]o\b/.test(t))    return 'Resolução';
  if (/\bdecreto\b/.test(t))             return 'Decreto';
  if (/\bparecer\b/.test(t))             return 'Parecer';
  if (/\bato\b/.test(t))                 return 'Ato';
  return '';
}

  function extrairNumero(texto) {
    let m = S(texto).match(/n[ºo°.\s]*([\d./-]+)/i);
    if (m && m[1]) return m[1];
    m = S(texto).match(/\b(\d{1,6}(?:[./-]\d{1,4})?)\b/);
    return m ? m[1] : '';
  }

  const out = [];

  for (let raw of linhas) {
    let linha = S(raw).trim();
    if (!linha) continue;

    // 1) Descarta Aumento/Redução de vagas
    if (BAD_LINE_RE.test(linha)) continue;

    // 2) Limpa ruídos e EAD
    linha = SPACES(linha.replace(REMOVE_TOKENS_RE, ' ').replace(EAD_RE, ' '));
    if (!linha) continue;

    // 3) Suporta TAB ou texto corrido
    const partes = linha.split('\t').map(SPACES).filter(Boolean);
    let tipo = '', ato = '', numero = '', dataPrincipal = '', dataDou = '';

    if (partes.length >= 3) {
      // Tabulado: [tipo, ato, ...resto]
      tipo = properTipo(partes[0]) || partes[0];
      ato  = properAto(partes[1])  || partes[1];

      const resto = partes.slice(2).join(' ');
      const datas = extrairDatas(resto);

      // *** REGRA NOVA: DOU = ÚLTIMA DATA ***
      if (datas.length >= 1) {
        dataDou = datas[datas.length - 1];     // última = DOU
        dataPrincipal = datas[0] || '';        // primeira = principal
      }

      numero = extrairNumero(resto);
      if (!numero) numero = extrairNumero(partes[2]);

    } else {
      // Texto corrido
      const datas = extrairDatas(linha);

      // *** REGRA NOVA: DOU = ÚLTIMA DATA ***
      if (datas.length >= 1) {
        dataDou = datas[datas.length - 1];
        dataPrincipal = datas[0] || '';
      }

      tipo = properTipo(linha);
      ato  = properAto(linha);
      numero = extrairNumero(linha);
    }

    // fallback leve para tipo (inclui Criação)
    if (!tipo) {
      const m = linha.match(/^(Reconhecimento|Autorização|Renovação de     Reconhecimento|Credenciamento|Recredenciamento|Criação(?:\s+de\s+Curso)?)/i);
      if (m) tipo = m[0];
    }

    tipo = tipo.trim(); ato = ato.trim();
    numero = numero.trim(); dataPrincipal = dataPrincipal.trim(); dataDou = dataDou.trim();

    if (!tipo && !ato && !numero && !dataPrincipal && !dataDou) continue;

    const pedacos = [];
    if (tipo) pedacos.push(tipo);
    if (ato)  pedacos.push(`pela ${ato}`);
    if (numero) pedacos.push(`n° ${numero}`);
    if (dataPrincipal) pedacos.push(`de ${dataPrincipal}`);

    let principal = SPACES(pedacos.join(' '));
    if (!/[.!?]$/.test(principal)) principal += '.';

    out.push(principal);

    // Só imprime "DOU:" se houver pelo menos 2 datas na linha original
    // (se só houver 1, ela representa o ato em si e não precisamos duplicar)
    if (extrairDatas(linha).length >= 2 && dataDou) {
      out.push(`DOU: ${dataDou}`);
    }
  }

  // Dedup conservador
  const vistos = new Set();
  const final = [];
  for (const l of out) {
    if (vistos.has(l)) continue;
    vistos.add(l);
    final.push(l);
  }
  return final.join('\n');
}



// ====================== Auto formatação em tempo real (digitação mais rápida) ======================
let __autoFmtTimer = null;

(function setupAutoEscrita() {
  const el = document.getElementById("inputReconhecimento");
  if (!el) return;

  const DEBOUNCE_MS = 120;   // mais rápido
  const STEP_CHARS  = 3;     // escreve 3 caracteres por frame
  const MAX_MS_BETW = 6;     // intervalo mínimo entre passos

  function typeWrite(target, text) {
    // Cancela uma animação anterior (se houver)
    if (target.__twCancel) target.__twCancel();

    let i = 0;
    let lastTime = 0;
    let rafId = null;
    target.value = "";

    const tick = (t) => {
      if (!lastTime) lastTime = t;
      const dt = t - lastTime;
      if (dt >= MAX_MS_BETW) {
        i = Math.min(text.length, i + STEP_CHARS);
        target.value = text.slice(0, i);
        lastTime = t;
      }
      if (i < text.length) {
        rafId = requestAnimationFrame(tick);
      }
    };
    rafId = requestAnimationFrame(tick);

    target.__twCancel = () => {
      if (rafId) cancelAnimationFrame(rafId);
      target.__twCancel = null;
    };
  }

  el.addEventListener("input", function () {
    const raw = this.value;

    if (__autoFmtTimer) clearTimeout(__autoFmtTimer);
    __autoFmtTimer = setTimeout(() => {
      const formatado = formatarReconhecimentoAutomaticamente(raw);
      typeWrite(this, formatado);
    }, DEBOUNCE_MS);
  });
})();



// Botão de ação fixo na tela ao rolar ----------------------------------------------------------------------------------
const formActions = document.querySelector('.form-actions');
window.addEventListener('scroll', () => {
  const scrollY = window.scrollY;
  const windowHeight = window.innerHeight;
  const pageHeight = document.body.offsetHeight;

  if (scrollY + windowHeight < pageHeight - 100) {
    formActions.classList.add('fixed');
  } else {
    formActions.classList.remove('fixed');
  }
});


// Exibir Modal de Imagem ----------------------------------------------------------------------------------
function abrirImagem(caminho) {
    const modal = document.getElementById("imagemModal");
    const img = document.getElementById("imagemExibida");
    const downloadBtn = document.getElementById("downloadBtn");

    img.src = caminho;
    downloadBtn.href = caminho;

    modal.classList.remove("hidden");
}

function fecharImagem() {
    document.getElementById("imagemModal").classList.add("hidden");
}


// Função para ativar/desativar o botão de upload com base na seleção do arquivo
function ativarBotao(doc) {
    const input = document.getElementById(doc + '-file');
    const botao = document.getElementById('btn-upload-' + doc);
    if (input && botao) {
        botao.disabled = input.files.length === 0;
    }
}


// Arrastar e solta img da assinatura =======================================
(() => {
  const root = document.getElementById('signature-block');
  if (!root) return;

  const dz        = document.getElementById('signDrop');
  const preview   = document.getElementById('signPreview');
  const instr     = dz.querySelector('.dz-instructions');
  const pickBtn   = document.getElementById('signPickBtn');
  const fileInput = document.getElementById('signFile');
  const removeBtn = document.getElementById('signRemoveBtn');
  const msg       = document.getElementById('signMsg');

  const userId    = dz.dataset.userId;
  const UPLOAD_URL= dz.dataset.uploadUrl;
  const DELETE_URL= dz.dataset.deleteUrl;

  const S = v => v == null ? '' : String(v).trim();

  function setPreview(url) {
    if (S(url)) {
      preview.src = url;
      preview.style.display = 'block';
      instr.style.display = 'none';
      removeBtn.disabled = false;
    } else {
      preview.removeAttribute('src');
      preview.style.display = 'none';
      instr.style.display = 'block';
      removeBtn.disabled = true;
    }
  }
  function tell(text, ok=false){ msg.textContent = text || ''; msg.style.color = ok ? '#1a7f37' : '#333'; }

  async function uploadBlob(blob, filename) {
    const fd = new FormData();
    fd.append('user_id', userId);
    fd.append('file', blob, filename || 'assinatura.png');

    tell('Enviando...');
    const res  = await fetch(UPLOAD_URL, { method:'POST', body: fd, credentials:'same-origin' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) throw new Error(data.message || 'Falha no upload');
    setPreview(data.url);
    tell('Assinatura atualizada.', true);
  }

  async function uploadByUrl(url) {
    // envia só a URL pro backend baixar e normalizar
    tell('Baixando imagem remota...');
    const body = new URLSearchParams({ user_id: userId, url });
    const res  = await fetch(UPLOAD_URL, {
      method:'POST',
      headers:{ 'Content-Type':'application/x-www-form-urlencoded' },
      body, credentials:'same-origin'
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) throw new Error(data.message || 'Não foi possível baixar essa imagem.');
    setPreview(data.url);
    tell('Assinatura atualizada.', true);
  }

  async function handleFiles(files) {
    const f = files && files[0];
    if (!f) return;
    if (!/^image\//i.test(f.type)) { tell('Arquivo inválido: selecione uma imagem.'); return; }
    await uploadBlob(f, f.name);
  }

  // Drag & drop
  dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('dragover'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
  dz.addEventListener('drop', async e => {
    e.preventDefault(); dz.classList.remove('dragover');
    try {
      if (e.dataTransfer.files && e.dataTransfer.files.length) {
        await handleFiles(e.dataTransfer.files);
        return;
      }
      // Link arrastado (ex: Google Images)
      const uri = e.dataTransfer.getData('text/uri-list') || e.dataTransfer.getData('text/plain');
      if (S(uri)) { await uploadByUrl(uri); return; }
      // HTML com <img src=...>
      const html = e.dataTransfer.getData('text/html');
      if (S(html)) {
        const m = html.match(/<img[^>]+src=["']([^"']+)["']/i);
        if (m && m[1]) { await uploadByUrl(m[1]); return; }
      }
      tell('Não reconheci o conteúdo arrastado. Tente arrastar o arquivo de imagem.');
    } catch (err) {
      console.error(err);
      tell(err.message || 'Erro ao processar a imagem.');
    }
  });

  // Clique → file picker
  if (pickBtn) pickBtn.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', () => handleFiles(fileInput.files));

  // Colar (Ctrl/Cmd+V) uma imagem da área de transferência
  document.addEventListener('paste', e => {
    const items = e.clipboardData && e.clipboardData.items;
    if (!items) return;
    for (const it of items) {
      if (it.type && it.type.startsWith('image/')) {
        const blob = it.getAsFile();
        uploadBlob(blob, 'clipboard.png').catch(err => tell(err.message || 'Erro ao colar imagem.'));
        break;
      }
    }
  });

  // Remover
  removeBtn.addEventListener('click', async () => {
    if (removeBtn.disabled) return;
    if (!confirm('Remover a assinatura atual?')) return;
    tell('Removendo...');
    const res  = await fetch(DELETE_URL, {
      method:'POST',
      headers:{ 'Content-Type':'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ user_id: userId }),
      credentials:'same-origin'
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) { tell(data.message || 'Falha ao remover.'); return; }
    setPreview('');
    tell('Assinatura removida.', true);
  });
})();



// === Grau conferido automático a partir do tipo do curso ====================
(() => {
  const $selCurso = document.querySelector('select[name="curso_superior"]');
  const $inpGrau  = document.querySelector('input[name="grau_conferido"]');
  // Se existir um campo explícito de tipo do curso, usamos também:
  const $inpTipo  = document.querySelector('input[name="tipo_curso"], select[name="tipo_curso"]');

  if (!$inpGrau) return;

  const rmAcc = (s='') => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const norm  = (s='') => rmAcc(String(s).toLowerCase().trim());

  // 1) Classifica o TIPO (Bacharelado / Licenciatura / Tecnológico) a partir do nome do curso
  function inferirTipoPorNome(nomeCurso='') {
    const n = norm(nomeCurso);
    if (!n) return '';

    if (/\bbacharelado\b/.test(n)) return 'Bacharelado';
    if (/\blicenciatura\b/.test(n)) return 'Licenciatura';
    // cobre "tecnologia em", "curso superior de tecnologia", "tecnólogo"
    if (/\btecnologia\b|\btecnologo\b|\btecnológico\b/.test(n)) return 'Tecnológico';

    // fallback opcional: se começar com "bacharel em", etc.
    if (/^bacharel\b/.test(n))      return 'Bacharelado';
    if (/^licenciado\b/.test(n))    return 'Licenciatura';

    return '';
  }

  // 2) Mapeia TIPO → GRAU
  function tipoParaGrau(tipo='') {
    const t = norm(tipo);
    if (t.includes('bacharel'))     return 'Bacharel';
    if (t.includes('licenci'))      return 'Licenciado';
    if (t.includes('tecnolog'))     return 'Tecnólogo';
    return ''; // sem mudar se não reconhecido
  }

  function pegarTipoCurso() {
    // prioridade: campo dedicado (se existir) → texto da opção do curso
    if ($inpTipo) {
      const val = $inpTipo.tagName === 'SELECT'
        ? $inpTipo.options[$inpTipo.selectedIndex]?.text || $inpTipo.value
        : $inpTipo.value;
      if (val) return val;
    }
    if ($selCurso) {
      // usa o TEXTO visível da opção (contém "Bacharelado / Licenciatura / Tecnologia em")
      const opt = $selCurso.options[$selCurso.selectedIndex];
      if (opt) return inferirTipoPorNome(opt.text || opt.value);
    }
    return '';
  }

  function aplicarGrau() {
    const tipo = pegarTipoCurso();
    const grau = tipoParaGrau(tipo);
    if (grau) $inpGrau.value = grau;
  }

  // Aplica já no carregamento
  document.addEventListener('DOMContentLoaded', aplicarGrau);

  // Aplica quando trocar o curso
  if ($selCurso) $selCurso.addEventListener('change', aplicarGrau);

  // Se existir "tipo_curso" editável, aplica ao mudar
  if ($inpTipo) $inpTipo.addEventListener('change', aplicarGrau);
})();
