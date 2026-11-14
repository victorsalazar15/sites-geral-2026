/* ═════════════════════════════════════════════════
   CRBM — Serviços Online | JavaScript
   Máscaras, validações, interações
═════════════════════════════════════════════════ */

document.addEventListener("DOMContentLoaded", () => {

  // ── Menu mobile ─────────────────────────────────
  const hamburger   = document.getElementById("hamburger");
  const mobileMenu  = document.getElementById("mobileMenu");
  if (hamburger && mobileMenu) {
    hamburger.addEventListener("click", () => {
      mobileMenu.classList.toggle("open");
    });
  }

  // ── Máscara CPF/CNPJ ────────────────────────────
  function maskCpfCnpj(el) {
    el.addEventListener("input", () => {
      let v = el.value.replace(/\D/g, "");
      if (v.length <= 11) {
        // CPF: 000.000.000-00
        v = v.replace(/(\d{3})(\d)/, "$1.$2");
        v = v.replace(/(\d{3})(\d)/, "$1.$2");
        v = v.replace(/(\d{3})(\d{1,2})$/, "$1-$2");
      } else {
        // CNPJ: 00.000.000/0000-00
        v = v.replace(/(\d{2})(\d)/, "$1.$2");
        v = v.replace(/(\d{3})(\d)/, "$1.$2");
        v = v.replace(/(\d{3})(\d)/, "$1/$2");
        v = v.replace(/(\d{4})(\d{1,2})$/, "$1-$2");
      }
      el.value = v;
    });
  }

  document.querySelectorAll('[id*="cpf"]').forEach(el => maskCpfCnpj(el));
  const cpfInputs = document.querySelectorAll('input[name="cpf_cnpj"]');
  cpfInputs.forEach(el => maskCpfCnpj(el));

  // ── Máscara Telefone ─────────────────────────────
  const telInput = document.getElementById("cad_tel");
  if (telInput) {
    telInput.addEventListener("input", () => {
      let v = telInput.value.replace(/\D/g, "").slice(0, 11);
      if (v.length > 10) {
        v = v.replace(/(\d{2})(\d{5})(\d{4})/, "($1) $2-$3");
      } else if (v.length > 6) {
        v = v.replace(/(\d{2})(\d{4})(\d{0,4})/, "($1) $2-$3");
      } else if (v.length > 2) {
        v = v.replace(/(\d{2})(\d{0,5})/, "($1) $2");
      }
      telInput.value = v;
    });
  }

  // ── Medidor de força da senha ─────────────────────
  window.checkSenha = function () {
    const senha = document.getElementById("cad_senha")?.value || "";
    const bar   = document.getElementById("senhaBar");
    if (!bar) return;
    let score = 0;
    if (senha.length >= 8)  score++;
    if (/[A-Z]/.test(senha)) score++;
    if (/[0-9]/.test(senha)) score++;
    if (/[^A-Za-z0-9]/.test(senha)) score++;
    const widths = ["0%", "30%", "55%", "75%", "100%"];
    const colors = ["transparent", "#ef4444", "#f59e0b", "#3b82f6", "#22c55e"];
    bar.style.width    = widths[score];
    bar.style.background = colors[score];
  };

  // ── Toggle visibilidade da senha ─────────────────
  window.toggleSenha = function (inputId, btn) {
    const input = document.getElementById(inputId);
    if (!input) return;
    const isPass = input.type === "password";
    input.type = isPass ? "text" : "password";
    btn.style.color = isPass ? "var(--teal)" : "";
  };

  // ── Toggle painel "Esqueci a Senha" ──────────────
  window.toggleEsqueciSenha = function () {
    const panel = document.getElementById("esqueciPanel");
    if (panel) panel.classList.toggle("open");
  };

  // ── Toggle PF/PJ no cadastro ─────────────────────
  window.setTipo = function (tipo) {
    document.getElementById("tipoPessoa").value = tipo;

    const btnPF = document.getElementById("btnPF");
    const btnPJ = document.getElementById("btnPJ");
    const cpfInput = document.getElementById("cad_cpf");

    if (btnPF && btnPJ) {
      btnPF.classList.toggle("tipo-btn--active", tipo === "PF");
      btnPJ.classList.toggle("tipo-btn--active", tipo === "PJ");
    }
    if (cpfInput) {
      cpfInput.placeholder = tipo === "PF" ? "000.000.000-00" : "00.000.000/0000-00";
      cpfInput.value = "";
    }
  };

  // ── Validação do formulário de cadastro ──────────
  const formCadastro = document.getElementById("formCadastro");
  if (formCadastro) {
    formCadastro.addEventListener("submit", (e) => {
      const senha  = document.getElementById("cad_senha")?.value || "";
      const conf   = document.getElementById("cad_conf")?.value || "";
      const tipo   = document.getElementById("tipoPessoa")?.value;
      const cpf    = (document.getElementById("cad_cpf")?.value || "").replace(/\D/g, "");

      if (senha !== conf) {
        e.preventDefault();
        showToast("As senhas não coincidem.", "danger");
        return;
      }
      if (senha.length < 8) {
        e.preventDefault();
        showToast("A senha deve ter ao menos 8 caracteres.", "danger");
        return;
      }
      if (tipo === "PF" && cpf.length !== 11) {
        e.preventDefault();
        showToast("CPF inválido. Informe 11 dígitos.", "danger");
        return;
      }
      if (tipo === "PJ" && cpf.length !== 14) {
        e.preventDefault();
        showToast("CNPJ inválido. Informe 14 dígitos.", "danger");
        return;
      }
    });
  }

  // ── Toast de feedback rápido ──────────────────────
  function showToast(msg, type) {
    const container = document.querySelector(".flash-container") || createFlashContainer();
    const div = document.createElement("div");
    div.className = `flash flash--${type}`;
    div.innerHTML = `<span class="flash-icon">${type === "danger" ? "✕" : "ℹ"}</span>${msg}<button class="flash-close" onclick="this.parentElement.remove()">×</button>`;
    container.prepend(div);
    setTimeout(() => div.remove(), 5000);
  }

  function createFlashContainer() {
    const c = document.createElement("div");
    c.className = "flash-container";
    document.querySelector(".main-area")?.before(c);
    return c;
  }

  // ── Auto-fechar flash após 6s ─────────────────────
  document.querySelectorAll(".flash").forEach(el => {
    setTimeout(() => {
      el.style.transition = "opacity .5s";
      el.style.opacity = "0";
      setTimeout(() => el.remove(), 500);
    }, 6000);
  });

  // ── Animação staggered dos service cards ─────────
  document.querySelectorAll(".service-card").forEach((card, i) => {
    card.style.animationDelay = `${i * 0.06}s`;
    card.style.animation = "fadeUp .4s ease both";
  });

});
