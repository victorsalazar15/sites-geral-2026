(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);

  /* ===================== SANITIZAÇÃO ===================== */
  const S = (v) => {
    if (v == null) return '';
    const s = String(v).trim();
    return (s === 'None' || s === 'null') ? '' : s;
  };

  /* ===================== DATA ===================== */
  const fmtDate = (s) => {
    if (!s) return '';
    try {
      const t = String(s).split('T')[0];
      const [y,m,d] = t.split('-');
      if (!y || !m || !d) return s;
      return `${d}/${m}/${y}`;
    } catch {
      return s;
    }
  };

  /* ===================== ARTIGO CORRETO ===================== */
  function artigoInstituicao(nome) {

    if (!nome) return "na";

    let normalizado = String(nome)
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "") // remove acento
      .toLowerCase()
      .trim();

    // remove espaços duplicados
    normalizado = normalizado.replace(/\s+/g, " ");

    // 🔥 REGRA PRINCIPAL (FORÇADA)
    if (normalizado.startsWith("centro")) {
      return "no";
    }

    // padrão
    return "na";
  }

  /* ===================== TEXTO ===================== */
  function montarTexto(d) {

    const nome = S(d.nome);
    const matricula = S(d.codigo_consulta);
    const cpf = S(d.cpf);
    const curso = S(d.curso_superior);
    const instituicao = S(d.instituicao);

    const artigo = artigoInstituicao(instituicao);

    const modalidade = S(d.modalidade_curso);
    const inicio = d.data_inicio_curso ? fmtDate(d.data_inicio_curso) : '';
    const fim = fmtDate(d.data_conclusao_superior || d.data_colacao);

    const carga = d.carga_horaria
      ? `, com carga horária de ${d.carga_horaria} horas`
      : '';

    const modalidadeTxt = modalidade
      ? `, na modalidade ${modalidade}`
      : '';

    return `
      <p>
        Declaramos que <b>${nome}</b>,
        matrícula ${matricula},
        CPF ${cpf},
        concluiu o curso de <b>${curso}</b>,
        ${artigo} ${instituicao}${modalidadeTxt}.
      </p>

      <p>
        O curso ${inicio ? `teve início em ${inicio} e ` : ''}
        término em ${fim}
        ${carga}.
      </p>

      <div class="mec">
        ${S(d.reconhecimento_mec).replace(/\n/g, "<br>")}
      </div>

      <p class="lei">
        Art. 35 Decreto 5.773/06 (Redação dada pelo Art.2 Decreto 6.303/07).
      </p>

      <p>
        Por ser verdade, firmamos a presente.
      </p>
    `;
  }

  /* ===================== BIND ===================== */
  function fill(d) {

    $("instituicao").textContent = S(d.instituicao);
    $("endereco_universidade").textContent = S(d.endereco_universidade);

    $("texto_principal").innerHTML = montarTexto(d);

    const cidade = S(d.cidade_conclusao_superior);
    const estado = S(d.estado_sigla);
    const data = fmtDate(d.data_registro_diploma);

    $("local_data").textContent =
      `${cidade}${estado ? ' - ' + estado : ''}, ${data}`;

    $("codigo_consulta").textContent = S(d.codigo_consulta);

    const qr =
      S(d.url_validacao_qr_img_local) ||
      S(d.url_validacao_qr_proxy);

    if (qr) {
      $("qr_img").src = qr + `?v=${Date.now()}`;
    }

    if (d.logo_ies && $("logo_ies")) {
      $("logo_ies").src = d.logo_ies;
    }
  }

  /* ===================== API ===================== */
  async function loadData(userId) {
    try {
      const res = await fetch(`/aluno/declaracoes/api/data?user_id=${userId}`);
      if (!res.ok) throw new Error("Erro HTTP");

      const json = await res.json();

      if (!json.success) {
        alert("Erro ao carregar dados");
        return;
      }

      fill(json.data);

    } catch (err) {
      console.error(err);
      alert("Falha ao carregar dados");
    }
  }

  /* ===================== PDF ===================== */
  async function gerarPDF(userId) {
    try {
      const res = await fetch("/aluno/declaracoes/api/pdf_static", {
        method: "POST",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded"
        },
        body: new URLSearchParams({ user_id: userId })
      });

      const data = await res.json();

      if (!data.success) {
        alert("Erro ao gerar PDF");
        return;
      }

      alert("Declaração gerada com sucesso");

      if (data.pdf) {
        window.open(data.pdf, "_blank");
      }

    } catch (err) {
      console.error(err);
      alert("Erro na geração do PDF");
    }
  }

  /* ===================== BOOT ===================== */
  document.addEventListener("DOMContentLoaded", () => {

    const doc = document.getElementById("doc");
    const userId = doc?.dataset?.userId;

    if (!userId) {
      alert("user_id não encontrado");
      return;
    }

    loadData(userId);

    const btnVoltar = $("btnVoltar");
    if (btnVoltar) {
      btnVoltar.onclick = () => history.back();
    }

    const btnUpload = $("btnUpload");
    if (btnUpload) {
      btnUpload.onclick = () => gerarPDF(userId);
    }

  });

})();