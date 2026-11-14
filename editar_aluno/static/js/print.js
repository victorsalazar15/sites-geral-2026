(function () {
  // =================== CONFIG ===================
  // Mapeie seu path de FS para esta URL pública:
  // /home/paineldiretor/arquivos_privados/editar_aluno/static/img -> /aluno/static/img
  const WM_BASE_URL = '/aluno/static/img';

  // Candidatos de arquivo para cada orientação (tenta na ordem)
  const WM_CANDIDATES = {
    horizontal: ['marca_dagua_horizontal.png', 'marca_dagua_horizontal.webp', 'assin_reitor.webp'],
    vertical:   ['marca_dagua_vertical.png',   'marca_dagua_vertical.webp',   'assin_reitor.webp'],
  };

  // Resolução alvo do lado MAIOR (px) por tipo/orientação
  // (mais alto = mais nítido, mas consome mais memória em celulares)
  const LONG_SIDE_BY_ORIENT = {
    horizontal: 2600, // diploma
    vertical:   3000, // histórico/declaração
  };

  // Opacidade da marca d'água (0 = invisível, 1 = opaca)
  const WATERMARK_ALPHA = 0.10; // ~90% transparente

  // =================== CSS do POPOVER (injeta uma vez) ===================
  (function injectPopoverCss() {
    if (document.getElementById('page-popover-css')) return;
    const css = `
      .page-popover {
        position: absolute; z-index: 9999; background: #fff; border: 1px solid #ddd; border-radius: 8px;
        box-shadow: 0 8px 24px rgba(0,0,0,.12); padding: 8px; min-width: 220px;
      }
      .page-popover h4 { margin: 6px 8px 8px; font-size: 14px; font-weight: 600; }
      .page-popover .page-list { list-style: none; margin: 0; padding: 0; max-height: 260px; overflow: auto; }
      .page-popover .page-list li { margin: 0; }
      .page-popover .page-list button {
        width: 100%; text-align: left; padding: 8px 10px; border: 0; background: #fafafa;
        border-radius: 6px; margin: 4px 0; cursor: pointer; font-size: 14px;
      }
      .page-popover .page-list button:hover { background: #f0f0f0; }
    `;
    const style = document.createElement('style');
    style.id = 'page-popover-css';
    style.textContent = css;
    document.head.appendChild(style);
  })();

  // =================== HELPERS ===================

  // Carrega PDF e retorna instância + número de páginas
  async function getPdfAndPages(pdfUrl) {
    const loadingTask = pdfjsLib.getDocument({ url: pdfUrl });
    const pdf = await loadingTask.promise;
    return { pdf, numPages: pdf.numPages };
  }

  // Renderiza uma página para canvas com escala dinâmica (folha inteira)
  async function renderPageToCanvas(pdf, pageNumber, opts = {}) {
    const page = await pdf.getPage(pageNumber);

    // viewport base sem escala
    const v1 = page.getViewport({ scale: 1 });

    // alvo para o lado maior (px)
    const orientation = opts.orientation || 'horizontal';
    const LONG_SIDE_TARGET = opts.longSide || LONG_SIDE_BY_ORIENT[orientation] || 2600;

    // escala base para atingir o alvo no maior lado
    const baseScale = LONG_SIDE_TARGET / Math.max(v1.width, v1.height);

    // nitidez extra em telas retina (limitado a 2x para não explodir memória)
    const DPR = Math.min(window.devicePixelRatio || 1, 2);

    const scale = baseScale * DPR;
    const viewport = page.getViewport({ scale });

    const canvas = document.createElement('canvas');
    canvas.width  = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);

    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    await page.render({ canvasContext: ctx, viewport }).promise;
    return canvas;
  }

  // Carrega <img> como Promise
  function loadImage(src) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.crossOrigin = 'anonymous'; // mesmo domínio ou CORS habilitado
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error('Falha ao carregar imagem: ' + src));
      img.src = src;
    });
  }

  // Tenta várias opções de arquivo para a marca d'água (png/webp/jpg)
  async function loadWmImage(orientation) {
    const list = WM_CANDIDATES[orientation] || WM_CANDIDATES.horizontal || [];
    let lastErr;
    for (const name of list) {
      try {
        // cache-buster simples para evitar cache antigo
        return await loadImage(`${WM_BASE_URL}/${name}?v=1`);
      } catch (e) { lastErr = e; }
    }
    throw lastErr || new Error('Imagem de marca d’água não encontrada.');
  }

  // Aplica a marca d’água (IMAGEM) ocupando 100% do canvas (modo COVER)
  async function applyWatermarkImage(canvas, orientation) {
    const ctx = canvas.getContext('2d');
    const img = await loadWmImage(orientation);

    ctx.save();
    ctx.globalAlpha = WATERMARK_ALPHA;

    const cw = canvas.width, ch = canvas.height;
    const iw = img.naturalWidth || img.width;
    const ih = img.naturalHeight || img.height;

    // COVER: cobre 100% do canvas, mantendo proporção e centralizando
    const canvasAR = cw / ch;
    const imgAR = iw / ih;

    let drawW, drawH, dx, dy;
    if (imgAR > canvasAR) {
      // imagem "mais larga": fixa altura = ch
      drawH = ch;
      drawW = drawH * imgAR;
      dx = (cw - drawW) / 2;
      dy = 0;
    } else {
      // imagem "mais alta": fixa largura = cw
      drawW = cw;
      drawH = drawW / imgAR;
      dx = 0;
      dy = (ch - drawH) / 2;
    }

    ctx.drawImage(img, dx, dy, drawW, drawH);
    ctx.restore();
  }

  function canvasToBlob(canvas) {
    return new Promise(resolve => canvas.toBlob(resolve, 'image/png', 0.92));
  }

  // Copia a imagem pro clipboard; fallback abre em nova aba
  async function copyCanvasToClipboard(canvas) {
    const blob = await canvasToBlob(canvas);
    if (navigator.clipboard && window.ClipboardItem) {
      await navigator.clipboard.write([ new ClipboardItem({ 'image/png': blob }) ]);
      return true;
    }
    const url = URL.createObjectURL(blob);
    window.open(url, '_blank');
    return false;
  }

  // =================== POPOVER (seletor de páginas) ===================
  let currentPopover = null;
  function closePopover() {
    if (currentPopover) {
      currentPopover.remove();
      currentPopover = null;
    }
  }

  function buildLabels(docType, numPages) {
    const labels = [];
    for (let p = 1; p <= numPages; p++) {
      if (docType === 'diploma') {
        labels.push(p === 1 ? 'Frente (pág. 1)' : (p === 2 ? 'Verso (pág. 2)' : `Página ${p}`));
      } else {
        labels.push(`Página ${p}`);
      }
    }
    return labels;
  }

  function openPagePicker(anchorBtn, { docType, orientation, numPages, onPick }) {
    closePopover();

    const rect = anchorBtn.getBoundingClientRect();
    const pop = document.createElement('div');
    pop.className = 'page-popover';
    pop.innerHTML = `
      <h4>Escolha a página</h4>
      <ul class="page-list"></ul>
    `;
    document.body.appendChild(pop);
    currentPopover = pop;

    // posiciona abaixo do botão
    const top = window.scrollY + rect.bottom + 8;
    const left = Math.max(
      8,
      Math.min(window.scrollX + rect.left, window.scrollX + window.innerWidth - pop.offsetWidth - 8)
    );
    pop.style.top = `${top}px`;
    pop.style.left = `${left}px`;

    // cria itens
    const ul = pop.querySelector('.page-list');
    const labels = buildLabels(docType, numPages);
    labels.forEach((label, idx) => {
      const li = document.createElement('li');
      li.innerHTML = `<button type="button" data-page="${idx + 1}">${label}</button>`;
      ul.appendChild(li);
    });

    pop.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-page]');
      if (!b) return;
      const page = parseInt(b.getAttribute('data-page'), 10);
      closePopover();
      onPick(page);
    });

    // fecha ao clicar fora
    const onDocClick = (e) => {
      if (!pop.contains(e.target) && e.target !== anchorBtn) {
        closePopover();
        document.removeEventListener('click', onDocClick);
      }
    };
    setTimeout(() => document.addEventListener('click', onDocClick), 0);
  }

  // =================== HANDLER PRINCIPAL ===================
  document.addEventListener('click', async (ev) => {
    const btn = ev.target.closest('.btn-copiar-imagem');
    if (!btn) return;

    const pdfUrl = btn.getAttribute('data-pdf');
    const docType = btn.getAttribute('data-doc'); // diploma | historico | declaracao_conclusao
    const orientationAttr = btn.getAttribute('data-wm'); // horizontal|vertical
    const orientation = orientationAttr || (docType === 'diploma' ? 'horizontal' : 'vertical');

    const original = btn.textContent;
    btn.disabled = true;
    btn.textContent = 'Carregando páginas…';

    try {
      const { pdf, numPages } = await getPdfAndPages(pdfUrl);

      // abre seletor
      btn.textContent = original;
      btn.disabled = false;
      openPagePicker(btn, {
        docType, orientation, numPages,
        onPick: async (pageNumber) => {
          btn.disabled = true;
          btn.textContent = `Gerando pág. ${pageNumber}…`;
          try {
            const canvas = await renderPageToCanvas(pdf, pageNumber, {
              orientation,
              longSide: LONG_SIDE_BY_ORIENT[orientation]
            });
            await applyWatermarkImage(canvas, orientation);
            const ok = await copyCanvasToClipboard(canvas);
            btn.textContent = ok ? 'Copiado ✅' : 'Aberto em nova aba ✅';
          } catch (e) {
            console.error(e);
            alert('Falha ao gerar/copiar a imagem. Verifique o PDF e a marca d’água.');
            btn.textContent = 'Tentar novamente';
          } finally {
            setTimeout(() => { btn.textContent = original; btn.disabled = false; }, 2200);
          }
        }
      });

    } catch (e) {
      console.error(e);
      alert('Não foi possível carregar o PDF para listar as páginas.');
      btn.textContent = 'Tentar novamente';
      btn.disabled = false;
    }
  });
})();
