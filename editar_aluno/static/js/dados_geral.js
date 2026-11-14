    // Datas em DD/MM/AAAA (edição) -> converte pro campo oculto em ISO (banco) --------------------------
(function setupDatasBR() {
  function maskDataBR(el) {
    let v = el.value.replace(/\D/g, "").slice(0, 8);
    if (v.length >= 5) v = v.slice(0, 2) + "/" + v.slice(2, 4) + "/" + v.slice(4);
    else if (v.length >= 3) v = v.slice(0, 2) + "/" + v.slice(2);
    el.value = v;
  }

  function dataBrParaIso(v) {
    const m = v.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    return m ? `${m[3]}-${m[2]}-${m[1]}` : "";
  }

  document.querySelectorAll(".date-br-input").forEach(function (input) {
    const hidden = document.querySelector('input[type="hidden"][name="' + input.dataset.target + '"]');
    if (!hidden) return;
    input.addEventListener("input", function () {
      maskDataBR(input);
      hidden.value = dataBrParaIso(input.value);
    });
  });
})();

// ====================== Sincronizar Datas (Colação / Registro a partir da Conclusão) ======================
// Toggle começa ATIVO. Enquanto ativo, mudar a Data de Conclusão recalcula automaticamente
// Data da Colação e Data de Registro (que também representa a Data de Expedição).
// Desativar o toggle permite editar as 3 datas livremente, sem recálculo automático.
// Reativar o toggle NÃO recalcula nada retroativamente: só passa a agir na próxima
// alteração manual da Data de Conclusão.
(function setupSyncDatasToggle() {
  const chk = document.getElementById("syncDatasToggle");
  const label = document.getElementById("syncDatasLabel");
  if (!chk || !label) return;

  function render() {
    label.textContent = chk.checked ? "ATIVA" : "INATIVA";
  }
  chk.addEventListener("change", render);
  render();
  window.syncDatasAtiva = () => chk.checked;
})();

function _calcularColacaoRegistro(dataConclusaoIso) {
  const m = String(dataConclusaoIso).match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return null;

  const conclusao = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));

  // Colação: ~2 meses após a conclusão, sempre numa sexta-feira, depois do dia 20 do mês
  const colacao = new Date(conclusao);
  colacao.setUTCDate(colacao.getUTCDate() + 60);
  while (colacao.getUTCDay() !== 5 || colacao.getUTCDate() <= 20) {
    colacao.setUTCDate(colacao.getUTCDate() + 1);
  }

  // Registro/Expedição: como a colação cai sempre numa sexta, +12 dias cai sempre
  // numa quarta-feira (meio da semana, nunca sexta ou fim de semana)
  const registro = new Date(colacao);
  registro.setUTCDate(registro.getUTCDate() + 12);

  const toIso = (d) =>
    `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}-${String(d.getUTCDate()).padStart(2, "0")}`;

  return { colacao: toIso(colacao), registro: toIso(registro) };
}

function _setDataBrInput(targetName, isoValue) {
  const input = document.querySelector('.date-br-input[data-target="' + targetName + '"]');
  const hidden = document.querySelector('input[type="hidden"][name="' + targetName + '"]');
  if (!input || !hidden) return;
  const m = String(isoValue).match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return;
  input.value = `${m[3]}/${m[2]}/${m[1]}`;
  hidden.value = isoValue;
}

(function setupSyncDatasListener() {
  const conclusaoInput = document.querySelector('.date-br-input[data-target="data_conclusao_superior"]');
  if (!conclusaoInput) return;

  conclusaoInput.addEventListener("input", function () {
    if (typeof window.syncDatasAtiva === "function" && !window.syncDatasAtiva()) return;
    if (!/^\d{2}\/\d{2}\/\d{4}$/.test(conclusaoInput.value)) return;

    const partes = conclusaoInput.value.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    const iso = `${partes[3]}-${partes[2]}-${partes[1]}`;

    const calc = _calcularColacaoRegistro(iso);
    if (!calc) return;

    _setDataBrInput("data_colacao", calc.colacao);
    _setDataBrInput("data_registro_diploma", calc.registro);
  });
})();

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
            error: function(jqXHR) {
                var msg = (jqXHR.responseText || "").trim();
                showNotification(msg || "Erro ao salvar as alterações.", "error");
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
                _adicionarOpcaoNovaCidade(cidadeSelect);
                cidadeSelect.dataset.ultimoValor = "";
            })
            .catch(err => {
                console.error("Erro ao carregar cidades:", err);
                cidadeSelect.innerHTML = '<option value="">Erro ao carregar</option>';
                _adicionarOpcaoNovaCidade(cidadeSelect);
            });
        });
    }

// Adicionar cidade nova (vinculada ao Estado já selecionado) ----------------------------------------------------------------
function _adicionarOpcaoNovaCidade(select) {
    const opt = document.createElement("option");
    opt.value = "__nova__";
    opt.textContent = "+ Adicionar cidade nova...";
    select.appendChild(opt);
}

(function () {
    const cidadeSelect = document.querySelector('select[name="cidade_conclusao_superior"]');
    const estadoSelect = document.querySelector('select[name="estado"]');
    const novaWrap = document.getElementById("nova-cidade-wrap");
    const novaInput = document.getElementById("nova-cidade-input");
    const btnSalvar = document.getElementById("btnSalvarNovaCidade");
    const btnCancelar = document.getElementById("btnCancelarNovaCidade");
    if (!cidadeSelect || !estadoSelect || !novaWrap || !novaInput || !btnSalvar || !btnCancelar) return;

    cidadeSelect.dataset.ultimoValor = cidadeSelect.value;

    cidadeSelect.addEventListener("change", function () {
        if (this.value === "__nova__") {
            novaWrap.classList.remove("hidden");
            novaInput.value = "";
            novaInput.focus();
        } else {
            novaWrap.classList.add("hidden");
            cidadeSelect.dataset.ultimoValor = this.value;
        }
    });

    btnCancelar.addEventListener("click", () => {
        novaWrap.classList.add("hidden");
        cidadeSelect.value = cidadeSelect.dataset.ultimoValor || "";
    });

    btnSalvar.addEventListener("click", async () => {
        const nome = novaInput.value.trim();
        const estadoId = estadoSelect.value;
        if (!nome) {
            showNotification("Digite o nome da cidade.", "error", true);
            return;
        }
        if (!estadoId) {
            showNotification("Selecione o Estado antes de adicionar a cidade.", "error", true);
            return;
        }

        btnSalvar.disabled = true;
        try {
            const res = await fetch("/adicionar_cidade", {
                method: "POST",
                headers: { "Content-Type": "application/x-www-form-urlencoded" },
                body: `nome=${encodeURIComponent(nome)}&estado_id=${encodeURIComponent(estadoId)}`,
            });
            const data = await res.json();
            if (!data.success) throw new Error(data.message || "Erro ao adicionar cidade.");

            let opt = cidadeSelect.querySelector(`option[value="${CSS.escape(data.nome)}"]`);
            if (!opt) {
                opt = document.createElement("option");
                opt.value = data.nome;
                opt.textContent = data.nome;
                cidadeSelect.insertBefore(opt, cidadeSelect.querySelector('option[value="__nova__"]'));
            }
            cidadeSelect.value = data.nome;
            cidadeSelect.dataset.ultimoValor = data.nome;
            novaWrap.classList.add("hidden");

            showNotification(
                data.ja_existia ? "Essa cidade já existia — selecionada." : "Cidade adicionada com sucesso!",
                "success",
                true
            );
        } catch (err) {
            console.error(err);
            showNotification("Erro ao adicionar cidade: " + err.message, "error", true);
        } finally {
            btnSalvar.disabled = false;
        }
    });
})();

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
function _slugifyModeloHistorico(s) {
  const semAcentos = (s || "").toString().trim().normalize("NFD").replace(/[̀-ͯ]/g, "");
  return semAcentos.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
}

// Convenção oficial de nome de arquivo: "<prefixo-do-tipo>_<nome-do-curso>" (ex.:
// curso "Bacharelado - Farmácia" -> arquivo "bacharel_farmacia.pdf"). Mesmo
// mapeamento do backend (utils/historico_generator.py::TIPO_CURSO_PREFIXO) — só
// precisa cobrir os TIPOS (Bacharelado/Tecnólogo/...), não cada curso; curso novo
// funciona sozinho desde que o tipo dele já esteja aqui.
const _TIPO_CURSO_PREFIXO = {
  bacharelado: "bacharel",
  licenciatura: "licenciatura",
  tecnologo: "tecnologo",
  mestrado: "mestrado",
  doutorado: "doutorado",
  mba: "mba",
  especializacao: "especializacao",
  pos_graduacao: "pos",
};

// palavras de grau/modalidade que variam entre o curso no banco e o nome do
// arquivo-modelo — usadas só no fallback por "núcleo" (modelos antigos sem
// prefixo nenhum, ex.: "biomedicina.pdf"). Mesma lista do backend.
const _PALAVRAS_GRAU_CURSO = new Set([
  "bacharelado", "bacharel", "licenciatura", "licenciado", "tecnologia",
  "tecnologo", "tecnologico", "mestrado", "doutorado", "mba", "pos",
  "graduacao", "especializacao", "curso", "superior", "grau", "de", "em",
  "do", "da", "e", "a", "o",
]);

function _slugNucleoModeloHistorico(slug) {
  return (slug || "").split("_").filter((p) => p && !_PALAVRAS_GRAU_CURSO.has(p)).join("_");
}

// Quebra "Tipo - Nome" (formato salvo em curso_superior) em [tipo, nome]
function _parseCursoSuperior(cursoSuperior) {
  const partes = (cursoSuperior || "").split(" - ");
  if (partes.length >= 2) {
    return [partes[0].trim(), partes.slice(1).join(" - ").trim()];
  }
  return ["", (cursoSuperior || "").trim()];
}

// Lista cresce com o tempo (um PDF-modelo por curso) — mostrar tudo sem limite
// quebraria a tela. Só exibe os N primeiros que baterem com a busca; o modelo
// detectado automático pro curso do aluno sempre aparece, mesmo fora do limite.
const MAX_OPCOES_MODELO_HISTORICO = 10;
let _modelosHistoricoCache = [];
let _modeloAutoHistoricoCache = null;

function _renderOpcoesModeloHistorico(filtroTexto) {
  const select = document.getElementById("historico-modelo-select");
  if (!select) return;

  while (select.options.length > 1) select.remove(1);

  const termo = _slugifyModeloHistorico(filtroTexto || "");
  let lista = _modelosHistoricoCache;
  if (termo) {
    lista = lista.filter((m) => m.curso_slug.includes(termo));
  }

  let visiveis = lista.slice(0, MAX_OPCOES_MODELO_HISTORICO);
  const auto = _modeloAutoHistoricoCache;
  if (auto && !visiveis.some((m) => m.arquivo === auto.arquivo) && lista.some((m) => m.arquivo === auto.arquivo)) {
    visiveis = [auto, ...visiveis.slice(0, MAX_OPCOES_MODELO_HISTORICO - 1)];
  }

  for (const m of visiveis) {
    const opt = document.createElement("option");
    opt.value = m.arquivo;
    opt.textContent = m.curso_nome + (m.tem_senha ? " 🔒" : "");
    select.appendChild(opt);
  }

  if (auto) {
    const optAuto = select.querySelector(`option[value="${CSS.escape(auto.arquivo)}"]`);
    if (optAuto) optAuto.selected = true;
  }

  const restantes = lista.length - visiveis.length;
  if (restantes > 0) {
    const optMais = document.createElement("option");
    optMais.disabled = true;
    optMais.textContent = `… mais ${restantes} modelo(s) — refine a busca acima`;
    select.appendChild(optMais);
  }
}

async function carregarModelosHistorico() {
  const select = document.getElementById("historico-modelo-select");
  if (!select) return;
  const uploadWrap = document.getElementById("historico-upload-modelo-wrap");
  const buscaInput = document.getElementById("historico-modelo-busca");
  try {
    const res = await fetch("/aluno/historico_gerar/api/modelos", { credentials: "same-origin" });
    const data = await res.json();
    if (!data.success) return;

    _modelosHistoricoCache = data.modelos || [];

    const cursoSuperior = select.dataset.curso || "";
    const [tipoDisplay, nomeDisplay] = _parseCursoSuperior(cursoSuperior);
    const cursoAluno = _slugifyModeloHistorico(cursoSuperior);
    const nucleoAluno = _slugNucleoModeloHistorico(cursoAluno);

    let slugEsperado = "";
    if (tipoDisplay) {
      const slugTipo = _slugifyModeloHistorico(tipoDisplay);
      const prefixo = _TIPO_CURSO_PREFIXO[slugTipo] || slugTipo;
      slugEsperado = `${prefixo}_${_slugifyModeloHistorico(nomeDisplay)}`;
    }

    // 1ª tentativa: convenção "prefixo_nome". 2ª: slug completo igual. 3ª:
    // núcleo igual (sem palavras de grau/modalidade) — mesma ordem do backend
    let modeloAuto = slugEsperado ? _modelosHistoricoCache.find((m) => m.curso_slug === slugEsperado) : null;
    if (!modeloAuto && cursoAluno) {
      modeloAuto = _modelosHistoricoCache.find((m) => m.curso_slug === cursoAluno);
    }
    if (!modeloAuto && nucleoAluno) {
      modeloAuto = _modelosHistoricoCache.find((m) => _slugNucleoModeloHistorico(m.curso_slug) === nucleoAluno);
    }
    _modeloAutoHistoricoCache = modeloAuto || null;

    if (buscaInput) buscaInput.value = "";
    _renderOpcoesModeloHistorico("");

    const uploadBtn = document.getElementById("btnUploadModeloHistorico");
    if (modeloAuto) {
      select.options[0].textContent = "Detectar pelo curso (automático)";
      // continua visível de propósito: se o modelo enviado estiver errado, dá
      // pra enviar outro por cima (com confirmação) sem precisar mexer na VPS
      if (uploadWrap) {
        uploadWrap.classList.remove("hidden");
        uploadWrap.dataset.modeloExistente = modeloAuto.curso_nome;
      }
      if (uploadBtn) {
        const label = uploadBtn.querySelector(".btn-label");
        if (label) label.textContent = "Substituir PDF-modelo deste curso";
      }
    } else {
      select.options[0].textContent = "Detectar pelo curso... (nenhum modelo bate com o curso atual)";
      if (uploadWrap) {
        uploadWrap.classList.remove("hidden");
        uploadWrap.dataset.modeloExistente = "";
      }
      if (uploadBtn) {
        const label = uploadBtn.querySelector(".btn-label");
        if (label) label.textContent = "Enviar PDF-modelo deste curso";
      }
    }
  } catch (err) {
    console.error("Falha ao carregar modelos de histórico:", err);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  carregarModelosHistorico();
  const busca = document.getElementById("historico-modelo-busca");
  if (busca) {
    busca.addEventListener("input", () => _renderOpcoesModeloHistorico(busca.value));
  }
});

function _setBotaoUploadModeloCarregando(carregando) {
  const btn = document.getElementById("btnUploadModeloHistorico");
  if (!btn) return;
  btn.disabled = carregando;
  btn.classList.toggle("enviando", carregando);
  const label = btn.querySelector(".btn-label");
  if (!label) return;
  if (carregando) {
    btn.dataset.labelAnterior = label.textContent;
    label.textContent = "Enviando...";
  } else if (btn.dataset.labelAnterior) {
    label.textContent = btn.dataset.labelAnterior;
  }
}

async function uploadModeloHistorico() {
  const select = document.getElementById("historico-modelo-select");
  const fileInput = document.getElementById("historico-modelo-file");
  const uploadWrap = document.getElementById("historico-upload-modelo-wrap");
  if (!select || !fileInput) return;

  const cursoSuperior = select.dataset.curso || "";
  if (!cursoSuperior) {
    showNotification("Curso do aluno não encontrado.", "error", true);
    return;
  }
  if (!fileInput.files.length) {
    showNotification("Selecione um arquivo PDF antes de enviar.", "error", true);
    return;
  }

  // já existe um modelo pra esse curso — confirma antes de sobrescrever, pra
  // evitar apagar um modelo bom por engano (ex.: clique errado no botão)
  const modeloExistente = uploadWrap ? uploadWrap.dataset.modeloExistente : "";
  if (modeloExistente) {
    const confirmado = confirm(
      `Já existe um modelo para este curso ("${modeloExistente}"). ` +
      `Enviar este arquivo vai APAGAR o modelo atual e colocar o novo no lugar. Confirma a substituição?`
    );
    if (!confirmado) return;
  }

  const formData = new FormData();
  formData.append("curso_superior", cursoSuperior);
  formData.append("modelo_pdf", fileInput.files[0]);

  _setBotaoUploadModeloCarregando(true);
  try {
    const res = await fetch("/aluno/historico_gerar/api/upload_modelo", {
      method: "POST",
      body: formData,
      credentials: "same-origin",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.message || `HTTP ${res.status}`);
    }
    showNotification(`Modelo "${data.arquivo}" enviado e vinculado ao curso.`, "success", true);
    fileInput.value = "";
    await carregarModelosHistorico();
  } catch (err) {
    console.error(err);
    showNotification("Erro ao enviar o modelo: " + (err?.message || String(err)), "error", true);
  } finally {
    _setBotaoUploadModeloCarregando(false);
  }
}

// Mapeia o "campo" citado num aviso (chave interna, ex.: 'uf_escola_medio') pro
// nome real do input/select na página (ex.: 'estado_ensino_medio'), pros casos
// em que os dois nomes divergem. Campo que não tem input editável aqui (ex.:
// 'rg', 'cpf', 'codigo_consulta') fica de fora de propósito — nesse caso o
// aviso aparece só como texto, sem virar link (não tem pra onde levar).
const HISTORICO_CAMPO_PARA_INPUT = {
  uf_escola_medio: "estado_ensino_medio",
  ano_conclusao_medio: "data_conclusao_medio",
  uf_expedidor: "orgao_expedidor",
  curso_grau_texto: "curso_superior",
  instituicao_rodape: "instituicao",
  data_expedicao_diploma: "data_registro_diploma",
  data_ingresso: "data_ingresso_superior",
};

// Tenta descobrir a que campo do formulário um texto de aviso se refere.
// A maioria segue o padrão "campo 'nome_do_campo' não encontrado..." (gerado
// no backend); alguns avisos com texto solto são casos especiais mapeados à mão.
function _campoDoAvisoHistorico(mensagem) {
  const m = mensagem.match(/campo '([a-z_]+)'/i);
  let campo = m ? m[1] : null;

  if (!campo) {
    const msgLower = mensagem.toLowerCase();
    if (msgLower.includes("órgão expedidor") || msgLower.includes("uf expedidor")) {
      campo = "orgao_expedidor";
    } else if (msgLower.includes("ensino médio") && msgLower.includes("estado")) {
      campo = "estado_ensino_medio";
    } else if (msgLower.includes("matrícula ambígua")) {
      campo = "matricula";
    }
  }

  if (!campo) return null;
  const nomeInput = HISTORICO_CAMPO_PARA_INPUT[campo] || campo;
  const el = document.querySelector(`[name="${nomeInput}"]`);
  return el ? nomeInput : null;
}

// Rola até o campo, garante que ele esteja em modo de edição (visível) e pisca
// um contorno vermelho nele por alguns segundos, pra chamar atenção.
function _irParaCampoHistorico(nomeInput) {
  const editBtn = document.getElementById("editBtn");
  if (editBtn && !editBtn.classList.contains("hidden") && editBtn.offsetParent !== null) {
    editBtn.click();
  }

  const el = document.querySelector(`[name="${nomeInput}"]`);
  if (!el) return;
  const alvo = el.closest(".form-group") || el;
  alvo.scrollIntoView({ behavior: "smooth", block: "center" });

  const destacar = el.offsetParent !== null ? el : alvo;
  destacar.classList.add("campo-destacado");
  setTimeout(() => destacar.classList.remove("campo-destacado"), 2500);
  if (typeof el.focus === "function") el.focus();
}

function _renderAvisosHistorico(avisos) {
  const lista = document.getElementById("historicoAvisosLista");
  lista.innerHTML = "";
  (avisos || []).forEach((mensagem) => {
    const item = document.createElement("div");
    item.className = "aviso-item";
    item.textContent = mensagem;

    const nomeInput = _campoDoAvisoHistorico(mensagem);
    if (nomeInput) {
      item.classList.add("clicavel");
      item.addEventListener("click", () => _irParaCampoHistorico(nomeInput));
    }
    lista.appendChild(item);
  });
}

function _mostrarModalAvisosHistorico(data) {
  const overlay = document.getElementById("historicoAvisosOverlay");
  const modal = document.getElementById("historicoAvisosModal");
  const titulo = document.getElementById("historicoAvisosTitulo");
  const modeloUsado = document.getElementById("historicoAvisosModeloUsado");
  const avisos = data.avisos || [];

  modal.classList.toggle("tem-avisos", avisos.length > 0);
  titulo.textContent = avisos.length
    ? "Histórico gerado com avisos — revise antes de usar"
    : "Histórico gerado com sucesso";
  modeloUsado.textContent = data.modelo_usado ? `Modelo usado: ${data.modelo_usado}` : "";
  _renderAvisosHistorico(avisos);

  overlay.classList.remove("hidden");
  modal.classList.remove("hidden");

  const fechar = () => {
    overlay.classList.add("hidden");
    modal.classList.add("hidden");
  };
  document.getElementById("historicoAvisosCancelar").onclick = fechar;
  document.getElementById("historicoAvisosProsseguir").onclick = () => {
    fechar();
    if (data.pdf) window.open(data.pdf, "_blank");
  };
}

function _setBotaoGerarHistoricoCarregando(carregando) {
  const btn = document.getElementById("btnGerarHistorico");
  if (!btn) return;
  btn.disabled = carregando;
  btn.classList.toggle("gerando", carregando);
  const label = btn.querySelector(".btn-label");
  if (label) label.textContent = carregando ? "Gerando..." : "Gerar Histórico";
}

async function gerarHistorico(userId) {
  if (!userId) { alert("user_id não encontrado."); return; }
  const select = document.getElementById("historico-modelo-select");
  const modeloArquivo = select && select.value ? select.value : "";

  _setBotaoGerarHistoricoCarregando(true);
  try {
    const body = { user_id: userId };
    if (modeloArquivo) body.modelo_arquivo = modeloArquivo;

    const res = await fetch("/aluno/historico_gerar/api/gerar", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams(body),
      credentials: "same-origin",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.message || `HTTP ${res.status}`);
    }
    _mostrarModalAvisosHistorico(data);
  } catch (err) {
    console.error(err);
    alert("Erro ao gerar histórico: " + (err?.message || String(err)));
  } finally {
    _setBotaoGerarHistoricoCarregando(false);
  }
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



// ====================== Toggle de formatação automática (Reconhecimento MEC) ======================
// Liga/desliga a auto-formatação enquanto digita. Começa ATIVA; ao desativar,
// dá pra editar manualmente sem o texto ser reformatado sozinho.
(function setupAutoFmtToggle() {
  const chk = document.getElementById("autoFmtToggle");
  const label = document.getElementById("autoFmtLabel");
  if (!chk || !label) return;

  function render() {
    label.textContent = chk.checked ? "ATIVA" : "INATIVA";
  }

  chk.addEventListener("change", render);

  render();
  window.autoFmtReconhecimentoAtivo = () => chk.checked;
})();

// Botão "Formatar agora" — formata manualmente uma vez, independente do toggle
(function setupFormatarAgora() {
  const btn = document.getElementById("btnFormatarAgora");
  const el = document.getElementById("inputReconhecimento");
  if (!btn || !el) return;

  btn.addEventListener("click", () => {
    el.value = formatarReconhecimentoAutomaticamente(el.value);
  });
})();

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
    // formatação automática desativada -> deixa o texto exatamente como o
    // usuário digitou, sem reescrever nada (edição manual livre)
    if (typeof window.autoFmtReconhecimentoAtivo === "function" && !window.autoFmtReconhecimentoAtivo()) {
      return;
    }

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
