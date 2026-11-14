(function () {
  "use strict";

  /* ===============================
     UTIL
  ================================= */

  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => scope.querySelectorAll(selector);

  /* ===============================
     MENU MOBILE
  ================================= */

  const nav = $(".df-nav");
  const toggle = $(".df-nav__toggle");

  if (nav && toggle) {
    toggle.addEventListener("click", function (e) {
      e.stopPropagation();

      nav.classList.toggle("is-open");
      toggle.classList.toggle("is-active");

      const isOpen = nav.classList.contains("is-open");
      toggle.setAttribute("aria-expanded", isOpen);
      document.body.classList.toggle("nav-open", isOpen);
    });

    // Fecha ao clicar em link
    $$(".df-nav a").forEach(link => {
      link.addEventListener("click", () => {
        nav.classList.remove("is-open");
        toggle.classList.remove("is-active");
        document.body.classList.remove("nav-open");
      });
    });

    // Fecha ao clicar fora
    document.addEventListener("click", function (e) {
      if (!nav.contains(e.target) && !toggle.contains(e.target)) {
        nav.classList.remove("is-open");
        toggle.classList.remove("is-active");
        document.body.classList.remove("nav-open");
      }
    });

    // Fecha com ESC
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        nav.classList.remove("is-open");
        toggle.classList.remove("is-active");
        document.body.classList.remove("nav-open");
      }
    });
  }

  /* ===============================
     SCROLL SUAVE
  ================================= */

  $$('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener("click", function (e) {
      const target = document.querySelector(this.getAttribute("href"));
      if (target) {
        e.preventDefault();
        target.scrollIntoView({
          behavior: "smooth",
          block: "start"
        });
      }
    });
  });

  /* ===============================
     HEADER SCROLL EFFECT
  ================================= */

  const header = $(".df-header");

  if (header) {
    window.addEventListener("scroll", function () {
      if (window.scrollY > 30) {
        header.classList.add("is-scrolled");
      } else {
        header.classList.remove("is-scrolled");
      }
    });
  }

  /* ===============================
     FAQ AUTO-ANIMATION
  ================================= */

  const faqItems = $$(".df-faq__item");

  faqItems.forEach(item => {
    item.addEventListener("toggle", function () {
      if (item.open) {
        faqItems.forEach(other => {
          if (other !== item) other.removeAttribute("open");
        });
      }
    });
  });

  /* ===============================
     ANIMAÇÃO SUAVE AO ENTRAR NA TELA
  ================================= */

  const animatedElements = $$(".df-card, .df-step, .df-highlight");

  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      entries => {
        entries.forEach(entry => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.15 }
    );

    animatedElements.forEach(el => observer.observe(el));
  }

})();


/* ===============================
   ESCONDER TRUST STRIP NO SCROLL (MOBILE)
=================================*/

(function () {

  const header = document.querySelector(".df-header");
  let lastScroll = 0;

  if (!header) return;

  window.addEventListener("scroll", function () {

    if (window.innerWidth > 768) return;

    const currentScroll = window.scrollY;

    if (currentScroll > 50) {
      header.classList.add("hide-trust");
    } else {
      header.classList.remove("hide-trust");
    }

    lastScroll = currentScroll;

  });

})();
