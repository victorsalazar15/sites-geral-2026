// static/js/menu.js

document.addEventListener('DOMContentLoaded', function () {
    // ────────────────────────────────────────────────
    // 1. Configuração do Menu Hambúrguer
    // ────────────────────────────────────────────────
    const openBtn   = document.getElementById('openMenu');
    const closeBtn  = document.getElementById('closeMenu');
    const sidebar   = document.getElementById('sidebar');
    const overlay   = document.getElementById('overlay');

    if (openBtn && closeBtn && sidebar && overlay) {
        function abrirMenu() {
            sidebar.classList.add('open');
            overlay.classList.add('show');
        }

        function fecharMenu() {
            sidebar.classList.remove('open');
            overlay.classList.remove('show');
        }

        openBtn.addEventListener('click', abrirMenu);
        closeBtn.addEventListener('click', fecharMenu);
        overlay.addEventListener('click', fecharMenu);

        console.log("Menu JS → listeners do hambúrguer adicionados com sucesso");
    } else {
        console.warn('Elementos do menu hambúrguer não encontrados nesta página.');
    }

    // ────────────────────────────────────────────────
    // 2. Toast de reforço amarelo (aparece após 1.5s)
    // ────────────────────────────────────────────────
    setTimeout(() => {
        const toast = document.getElementById('toast-alert');
        if (!toast) return;

        toast.classList.add('show');

        const closeBtn = document.getElementById('toast-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                toast.classList.add('hide');
                setTimeout(() => toast.remove(), 600);
            });
        }

        // Auto-fecha após 8 segundos
        setTimeout(() => {
            if (toast.classList.contains('show')) {
                toast.classList.add('hide');
                setTimeout(() => toast.remove(), 600);
            }
        }, 8000);
    }, 1500);

    // ────────────────────────────────────────────────
    // 3. Validação em tempo real do OTP (email e SMS) – letras OU números OU ambos
    // ────────────────────────────────────────────────
    const otpInputs = document.querySelectorAll('input[name="code"]');

    otpInputs.forEach(input => {
        let errorEl = input.parentElement.querySelector('.otp-error-msg');
        if (!errorEl) {
            errorEl = document.createElement('div');
            errorEl.className = 'otp-error-msg';
            errorEl.style.color = '#d32f2f';
            errorEl.style.fontSize = '14px';
            errorEl.style.marginTop = '6px';
            errorEl.style.display = 'none';
            errorEl.textContent = 'O código digitado está incorreto.';
            input.parentElement.appendChild(errorEl);
        }

        input.addEventListener('input', function () {
            const value = this.value.trim();
            // Só permite letras e números (qualquer combinação)
            const isAlphanumeric = /^[a-zA-Z0-9]*$/.test(value);
            const isValidLength = value.length >= 4 && value.length <= 12;

            if (value === '') {
                this.style.borderColor = '';
                errorEl.style.display = 'none';
            } else if (isAlphanumeric && isValidLength) {
                this.style.borderColor = '#00a650'; // verde = válido
                errorEl.style.display = 'none';
            } else {
                this.style.borderColor = '#d32f2f'; // vermelho = inválido
                errorEl.style.display = 'block';
            }
        });

        // Impede submit se inválido
        input.form.addEventListener('submit', function (e) {
            const value = input.value.trim();
            const isAlphanumeric = /^[a-zA-Z0-9]*$/.test(value);
            const isValidLength = value.length >= 4 && value.length <= 12;

            if (!isAlphanumeric || !isValidLength) {
                e.preventDefault();
                input.style.borderColor = '#d32f2f';
                errorEl.style.display = 'block';
                input.focus();
            }
        });
    });

    // ────────────────────────────────────────────────
    // 4. Validação de e-mail e senha no login (só no submit)
    // ────────────────────────────────────────────────
    const loginForm = document.querySelector('form');
    const emailInput = document.querySelector('input[name="email"]');
    const passwordInput = document.querySelector('input[name="password"]');

    if (loginForm && emailInput && passwordInput) {
        let errorEl = loginForm.querySelector('.login-error-msg');
        if (!errorEl) {
            errorEl = document.createElement('div');
            errorEl.className = 'login-error-msg';
            errorEl.style.color = '#d32f2f';
            errorEl.style.fontSize = '14px';
            errorEl.style.marginTop = '12px';
            errorEl.style.textAlign = 'center';
            errorEl.style.display = 'none';
            errorEl.textContent = 'E-mail ou senha incorretos. Verifique e tente novamente.';
            loginForm.appendChild(errorEl);
        }

        loginForm.addEventListener('submit', function (e) {
            const emailValue = emailInput.value.trim();
            const passwordValue = passwordInput.value.trim();

            emailInput.style.borderColor = '';
            passwordInput.style.borderColor = '';
            errorEl.style.display = 'none';

            let isValid = true;

            // E-mail: tem @ e pelo menos um . depois
            if (!emailValue.includes('@') || !emailValue.split('@')[1]?.includes('.')) {
                emailInput.style.borderColor = '#d32f2f';
                isValid = false;
            }

            // Senha: tem pelo menos 1 letra e 1 número
            if (!/[a-zA-Z]/.test(passwordValue) || !/\d/.test(passwordValue)) {
                passwordInput.style.borderColor = '#d32f2f';
                isValid = false;
            }

            if (!isValid) {
                e.preventDefault();
                errorEl.style.display = 'block';
                if (emailInput.style.borderColor) {
                    emailInput.focus();
                } else {
                    passwordInput.focus();
                }
            }
        });
    }

    // ────────────────────────────────────────────────
    // 5. Toast de erro vermelho no login (após OTP SMS "falhar")
    // ────────────────────────────────────────────────
    setTimeout(function () {
        const errorToast = document.getElementById('toast-error');
        if (!errorToast) return;

        errorToast.classList.add('show');

        const closeBtn = document.getElementById('toast-error-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', function () {
                errorToast.classList.add('hide');
                setTimeout(() => errorToast.remove(), 600);
            });
        }

        // Some sozinho após 30 segundos
        setTimeout(function () {
            if (errorToast.classList.contains('show')) {
                errorToast.classList.add('hide');
                setTimeout(() => errorToast.remove(), 600);
            }
        }, 30000);
    }, 1000);
});
