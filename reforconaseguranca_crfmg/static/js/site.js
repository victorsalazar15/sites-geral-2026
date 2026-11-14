                const btnTopo = document.getElementById('btnTopo');
                const topoContainer = document.querySelector('.btn-topo-container');

                // aparece ao descer
                window.addEventListener('scroll', () => {
                    if (window.scrollY > 300) {
                        topoContainer.classList.add('visivel');
                    } else {
                        topoContainer.classList.remove('visivel');
                    }
                });

                // sobe a página
                btnTopo.addEventListener('click', () => {
                    window.scrollTo({
                        top: 0,
                        behavior: 'smooth'
                    });
                });
            

/* ---- next block ---- */

function showToast(title = 'Atenção!', text = '-', type = 'default') {
    if (type === 'danger') type = 'error';
    if (type === 'success') type = 'notice';

    $.growl({
        title: title,
        message: text,
        style: type,
    });
}

// Exibe o toast se houver dados na sessão

/* ---- next block ---- */

$(function(){
   'use strict'

    
});

/* ---- next block ---- */

        /* =========================================================
        SUBMENU HEADER (DESKTOP + MOBILE)
        ========================================================= */
        (function() {
            const cookieName = 'crfmg_cookie_consent';
            const banner = document.getElementById('cookieConsent');
            const button = document.getElementById('cookieConsentOk');

            if (!banner || !button) {
                return;
            }

            const hasConsent = document.cookie
                .split(';')
                .some(function(cookie) {
                    return cookie.trim().indexOf(cookieName + '=ok') === 0;
                });

            if (!hasConsent) {
                banner.classList.add('is-visible');
            }

            button.addEventListener('click', function() {
                document.cookie = cookieName + '=ok; max-age=31536000; path=/; SameSite=Lax';
                banner.classList.remove('is-visible');
            });
        })();

        (function() {
            const desktopMenu = document.querySelector('.header-desktop .menu-principal');

            if (!desktopMenu) {
                return;
            }

            const closeDesktopSubmenus = function(exceptItem) {
                desktopMenu.querySelectorAll('.menu-item.has-submenu.is-open').forEach(function(item) {
                    if (item !== exceptItem) {
                        item.classList.remove('is-open');
                        const link = item.querySelector(':scope > .menu-link');
                        if (link) {
                            link.setAttribute('aria-expanded', 'false');
                        }
                    }
                });
            };

            desktopMenu.querySelectorAll('.menu-item.has-submenu > .menu-link').forEach(function(link) {
                link.addEventListener('click', function(e) {
                    e.preventDefault();

                    const item = this.closest('.menu-item.has-submenu');
                    const willOpen = !item.classList.contains('is-open');

                    closeDesktopSubmenus(item);
                    item.classList.toggle('is-open', willOpen);
                    this.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
                });
            });

            document.addEventListener('click', function(e) {
                if (!e.target.closest('.header-desktop .menu-principal')) {
                    closeDesktopSubmenus();
                }
            });

            document.addEventListener('keydown', function(e) {
                if (e.key === 'Escape') {
                    closeDesktopSubmenus();
                }
            });
        })();

        (function() {
            document.querySelectorAll('[data-submenu-toggle]').forEach(function(link) {
                link.addEventListener('click', function(e) {
                    if (window.innerWidth < 992) {
                        e.preventDefault();
                        var item = this.closest('.nav-item.dropdown-hover');
                        var sub = item.querySelector('.header-submenu');
                        var open = sub.classList.contains('show');

                        document.querySelectorAll('.header-submenu.show').forEach(function(s) {
                            s.classList.remove('show');
                        });
                        document.querySelectorAll('.nav-item.dropdown-hover.show').forEach(function(i) {
                            i.classList.remove('show');
                        });

                        if (!open) {
                            sub.classList.add('show');
                            item.classList.add('show');
                        }
                    }
                });
            });

            document.addEventListener('click', function(e) {
                if (window.innerWidth < 992 && !e.target.closest('.header-nav-wrap')) {
                    document.querySelectorAll('.header-submenu.show, .nav-item.dropdown-hover.show').forEach(function(el) {
                        el.classList.remove('show');
                    });
                }
            });
        })();


        /* =========================================================
           MENU LATERAL MOBILE + ACORDEÃO
        ========================================================= */
        const btnMenu = document.getElementById('btnMenu');
        const menuLateral = document.getElementById('menuLateral');
        const overlay = document.getElementById('overlay');
        const menuSocial = document.getElementById('menuSocial');

        // Abrir/fechar menu
        btnMenu.addEventListener('click', () => {
            btnMenu.classList.toggle('active');
            menuLateral.classList.toggle('active');
            overlay.classList.toggle('active');
            menuSocial.classList.toggle('active');
        });

        overlay.addEventListener('click', () => {
            btnMenu.classList.remove('active');
            menuLateral.classList.remove('active');
            overlay.classList.remove('active');
            menuSocial.classList.remove('active');
        });

        // Acordeão submenus
        document.querySelectorAll('.mega-toggle').forEach(toggle => {
            toggle.addEventListener('click', () => {
                const group = toggle.closest('.mobile-mega-group');

                document.querySelectorAll('.mobile-mega-group').forEach(item => {
                    if (item !== group) item.classList.remove('active');
                });

                group.classList.toggle('active');
            });
        });

        // Funções auxiliares
        function openMenu() {
            menuLateral.classList.add('active');
            overlay.classList.add('active');
            menuSocial.classList.add('active');
        }

        function closeMenu() {
            menuLateral.classList.remove('active');
            overlay.classList.remove('active');
            menuSocial.classList.remove('active');
        }


        /* =========================================================
           HEADER DESKTOP + MOBILE – SCROLL INTELIGENTE
        ========================================================= */
        (function() {
            const headerDesktop = document.querySelector('.header-desktop');
            const headerMobile = document.querySelector('.header-mobile');

            let lastScrollY = window.scrollY;

            const SCROLL_OFFSET = 10;
            const SCROLLED_TRIGGER = 60;

            window.addEventListener('scroll', () => {
                const currentScrollY = window.scrollY;
                const delta = currentScrollY - lastScrollY;

                // estado "scrolled"
                if (currentScrollY > SCROLLED_TRIGGER) {
                    headerDesktop?.classList.add('header-scrolled');
                    headerMobile?.classList.add('scrolled');
                } else {
                    headerDesktop?.classList.remove('header-scrolled');
                    headerMobile?.classList.remove('scrolled');
                }

                // comportamento mobile
                if (window.innerWidth <= 768 && Math.abs(delta) > SCROLL_OFFSET) {
                    if (delta > 0) {
                        headerMobile?.classList.add('header-hidden');
                    } else {
                        headerMobile?.classList.remove('header-hidden');
                    }
                }

                // topo sempre visível
                if (currentScrollY <= 0) {
                    headerDesktop?.classList.remove('header-hidden');
                    headerMobile?.classList.remove('header-hidden');
                    headerDesktop.style.transform = 'translateY(0)';
                }

                lastScrollY = currentScrollY;
            });
        })();


        /* =========================================================
           MEGA CARD INTERAÇÃO
        ========================================================= */
        const cards = document.querySelectorAll('.mega-card');
        let expandedCard = null;

        cards.forEach(card => {
            card.addEventListener('click', function(e) {

                const url = card.getAttribute('href');

                if (url && url !== '#' && !card.classList.contains('disabled')) {
                    return;
                }

                e.preventDefault();

                const desc = card.querySelector('.mega-desc');
                const icon = card.querySelector('i.fa-arrow-right');

                if (expandedCard && expandedCard !== card) {
                    const prevDesc = expandedCard.querySelector('.mega-desc');
                    const prevIcon = expandedCard.querySelector('i.fa-arrow-down');

                    if (prevDesc) {
                        prevDesc.style.webkitLineClamp = '2';
                        prevDesc.style.overflow = 'hidden';
                    }

                    if (prevIcon) {
                        prevIcon.classList.remove('fa-arrow-down');
                        prevIcon.classList.add('fa-arrow-right');
                    }

                    expandedCard = null;
                }

                if (expandedCard === card) {
                    return;
                } else {
                    if (desc) {
                        desc.style.webkitLineClamp = 'unset';
                        desc.style.overflow = 'visible';
                    }

                    if (icon) {
                        icon.classList.remove('fa-arrow-right');
                        icon.classList.add('fa-arrow-down');
                    }

                    expandedCard = card;
                }
            });
        });


        /* =========================================================
           FOOTER TOGGLE
        ========================================================= */
        document.querySelectorAll(".footer-toggle").forEach(toggle => {
            toggle.addEventListener("click", () => {
                const content = toggle.nextElementSibling;

                toggle.classList.toggle("active");
                content.classList.toggle("active");
            });
        });
    

/* ---- next block ---- */

        const observer = new IntersectionObserver((entries) => {

            entries.forEach((entry) => {

                if (entry.isIntersecting) {

                    entry.target.classList.add('active');

                    observer.unobserve(entry.target);
                }

            });

        }, {
            threshold: 0.08,
            rootMargin: "0px 0px -60px 0px"
        });

        document.querySelectorAll('.reveal').forEach((el) => {
            observer.observe(el);
        });
    