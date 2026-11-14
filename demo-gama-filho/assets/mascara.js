/**
 * Máscaras de digitação: CPF (000.000.000-00) e código de validação
 * (XX-AAAA-XXXXXX). As duas usam o mesmo motor genérico em criarMascara() —
 * só muda o alfabeto aceito e os tamanhos dos grupos.
 *
 * Progressivas: os separadores aparecem conforme a pessoa digita, e o cursor
 * é reposicionado pela contagem de caracteres válidos, não pela posição no
 * texto, para editar no meio do valor não jogar o cursor para o fim.
 *
 * A página funciona sem este arquivo: o servidor já normaliza os dois campos
 * (normalizar_codigo(), somente_digitos()) antes de consultar.
 */
(function () {
  'use strict';

  /**
   * Liga a máscara a um campo.
   *
   * @param {string} idCampo
   * @param {{
   *   grupos: number[],
   *   separadores: string[],
   *   ehPermitido: (caractere: string) => boolean,
   *   maiusculas?: boolean,
   * }} opcoes
   */
  function criarMascara(idCampo, opcoes) {
    var campo = document.getElementById(idCampo);

    if (!campo) {
      return;
    }

    var grupos          = opcoes.grupos;
    var separadores     = opcoes.separadores;
    var ehPermitido      = opcoes.ehPermitido;
    var maiusculas       = !!opcoes.maiusculas;
    var maxCaracteres    = grupos.reduce(function (soma, tamanho) { return soma + tamanho; }, 0);

    function normalizarCaractere(caractere) {
      return maiusculas ? caractere.toUpperCase() : caractere;
    }

    /** Mantém só os caracteres válidos do alfabeto do campo, já no limite. */
    function somenteValidos(valor) {
      var resultado = '';

      for (var i = 0; i < valor.length; i++) {
        var caractere = normalizarCaractere(valor[i]);

        if (ehPermitido(caractere)) {
          resultado += caractere;
        }
      }

      return resultado.slice(0, maxCaracteres);
    }

    /** Distribui os caracteres válidos pelos grupos, com separador entre eles. */
    function formatar(caracteres) {
      var texto      = '';
      var consumidos = 0;

      for (var g = 0; g < grupos.length && consumidos < caracteres.length; g++) {
        var parte = caracteres.slice(consumidos, consumidos + grupos[g]);

        if (g > 0 && parte.length > 0) {
          texto += separadores[g - 1];
        }

        texto += parte;
        consumidos += grupos[g];
      }

      return texto;
    }

    /** Quantos caracteres válidos existem antes da posição indicada. */
    function validosAntes(valor, posicao) {
      return somenteValidos(valor.slice(0, posicao)).length;
    }

    /** Posição no texto logo após o enésimo caractere válido. */
    function posicaoApos(valor, quantidade) {
      if (quantidade <= 0) {
        return 0;
      }

      var contados = 0;

      for (var i = 0; i < valor.length; i++) {
        if (ehPermitido(normalizarCaractere(valor[i]))) {
          contados++;
          if (contados === quantidade) {
            return i + 1;
          }
        }
      }

      return valor.length;
    }

    var anterior = campo.value;

    campo.addEventListener('input', function (evento) {
      var cursor     = campo.selectionStart;
      var caracteres = somenteValidos(campo.value);
      var antes      = validosAntes(campo.value, cursor);

      // Backspace sobre um separador: apaga o caractere à esquerda dele,
      // senão o traço/ponto reapareceria e a tecla pareceria não ter efeito.
      if (
        evento.inputType === 'deleteContentBackward' &&
        caracteres === somenteValidos(anterior) &&
        antes > 0
      ) {
        caracteres = caracteres.slice(0, antes - 1) + caracteres.slice(antes);
        antes--;
      }

      campo.value = formatar(caracteres);
      anterior = campo.value;

      var destino = posicaoApos(campo.value, antes);
      campo.setSelectionRange(destino, destino);
    });

    // Valor vindo do servidor após um envio com erro também entra formatado.
    if (campo.value !== '') {
      campo.value = formatar(somenteValidos(campo.value));
      anterior = campo.value;
    }
  }

  function ehDigito(caractere) {
    return caractere >= '0' && caractere <= '9';
  }

  function ehLetraOuDigito(caractere) {
    return (caractere >= 'A' && caractere <= 'Z') || ehDigito(caractere);
  }

  criarMascara('cpf', {
    grupos: [3, 3, 3, 2],
    separadores: ['.', '.', '-'],
    ehPermitido: ehDigito,
  });

  // CF-2026-7K4M2P / TC-2026-5M2K8Q: 2 letras, 4 dígitos, 6 alfanuméricos.
  criarMascara('codigo', {
    grupos: [2, 4, 6],
    separadores: ['-', '-'],
    ehPermitido: ehLetraOuDigito,
    maiusculas: true,
  });
})();
