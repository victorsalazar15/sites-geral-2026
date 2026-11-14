    // Toggle de senha
    const toggle = document.getElementById('toggle-pass');
    const senha  = document.getElementById('senha');
    toggle?.addEventListener('click', () => {
      const is = senha.type === 'password';
      senha.type = is ? 'text' : 'password';
      toggle.innerHTML = `<i class="ph ${is ? 'ph-eye-slash' : 'ph-eye'}"></i>`;
    });

    // Toast utilitário
    function toast(msg="Ação executada.") {
      const el = document.getElementById('toast');
      const txt = document.getElementById('toast-text');
      txt.textContent = msg;
      el.style.transform = 'translateX(-50%) translateY(0%)';
      clearTimeout(window.__t);
      window.__t = setTimeout(()=> {
        el.style.transform = 'translateX(-50%) translateY(120%)';
      }, 2600);
    }

    // Tema dinâmico: alterna matiz/cores em runtime (efeito visual)
    function prefersAltTheme(){
      const r = document.documentElement;
      const p = getComputedStyle(r).getPropertyValue('--primary').trim();
      r.style.setProperty('--primary', p === '#7c3aed' ? '#10b981' : '#7c3aed'); // roxo <-> verde
      r.style.setProperty('--primary-2', p === '#7c3aed' ? '#60a5fa' : '#22d3ee'); // ciano <-> azul claro
      toast('Tema atualizado.');
    }

    // Acessibilidade: Enter no botão ghost não submete o form
    document.querySelectorAll('.btn.ghost').forEach(b=>{
      b.addEventListener('keydown', (e)=>{ if(e.key==='Enter'){ e.preventDefault(); b.click(); } });
    });

    // Peq. validação visual no submit (não bloqueia backend)
    document.querySelector('form')?.addEventListener('submit', (e)=>{
      const email = document.getElementById('email');
      const pass  = document.getElementById('senha');
      if(!email.value || !pass.value){
        e.preventDefault();
        toast('Preencha e-mail e senha.');
      }
    });
