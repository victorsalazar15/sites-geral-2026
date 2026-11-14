(function () {
    var board = document.querySelector('[data-services-menu]');
    if (!board) {
        return;
    }

    var input = board.querySelector('[data-services-input]');
    var options = board.querySelector('[data-services-options]');
    var button = board.querySelector('[data-services-button]');
    var clearButton = board.querySelector('[data-services-clear]');
    var empty = board.querySelector('[data-services-empty]');
    var search = board.querySelector('.restrito-search');
    var cards = Array.prototype.slice.call(board.querySelectorAll('.restrito-card')).map(function (card) {
        var title = card.querySelector('.restrito-card__titulo');
        var description = card.querySelector('.restrito-card__desc');
        var titleText = title ? title.textContent.replace(/\s+/g, ' ').trim() : '';
        var descriptionText = description ? description.textContent.replace(/\s+/g, ' ').trim() : '';
        var text = [titleText, descriptionText].join(' ').replace(/\s+/g, ' ').trim();

        return {
            card: card,
            row: card.closest('.restrito-cards-row'),
            title: titleText || text,
            description: descriptionText,
            text: text.toLocaleLowerCase('pt-BR'),
            active: card.dataset.serviceActive === '1'
        };
    }).filter(function (item) {
        return item.row && item.active;
    });

    function closeAutocomplete() {
        options.hidden = true;
    }

    function renderAutocomplete() {
        var query = input.value.replace(/\s+/g, ' ').trim().toLocaleLowerCase('pt-BR');
        var matches = cards.filter(function (item) {
            return !query || item.text.indexOf(query) !== -1;
        });

        options.innerHTML = '';
        if (!matches.length) {
            closeAutocomplete();
            return;
        }

        matches.forEach(function (item) {
            var suggestion = document.createElement('button');
            suggestion.type = 'button';
            suggestion.className = 'restrito-autocomplete__item';
            suggestion.innerHTML = '<strong></strong><small></small>';
            suggestion.querySelector('strong').textContent = item.title;
            suggestion.querySelector('small').textContent = item.description || 'Acessar serviço';
            suggestion.addEventListener('click', function () {
                input.value = item.title;
                closeAutocomplete();
                filterServices(true);
            });
            options.appendChild(suggestion);
        });

        options.hidden = false;
    }

    function updateSections(hasQuery) {
        Array.prototype.slice.call(board.querySelectorAll(':scope > .restrito-cards-row')).forEach(function (row) {
            if (row.classList.contains('d-none')) {
                return;
            }

            var visibleCards = cards.some(function (item) {
                return item.row === row && !item.card.classList.contains('restrito-filtro-oculto');
            });
            row.classList.toggle('restrito-filtro-oculto', hasQuery && !visibleCards);

            var title = row.previousElementSibling;
            if (title && title.classList.contains('restrito-section-title') && !title.classList.contains('d-none')) {
                title.classList.toggle('restrito-filtro-oculto', hasQuery && !visibleCards);
            }
        });
    }

    function filterServices(shouldFocus) {
        var query = input.value.replace(/\s+/g, ' ').trim().toLocaleLowerCase('pt-BR');
        var firstMatch = null;
        var total = 0;

        cards.forEach(function (item) {
            var isMatch = !query || item.text.indexOf(query) !== -1;
            item.card.classList.toggle('restrito-filtro-oculto', !isMatch);
            item.card.classList.remove('is-focus');

            if (isMatch) {
                total++;
                firstMatch = firstMatch || item;
            }
        });

        updateSections(Boolean(query));
        empty.hidden = !query || total > 0;
        clearButton.hidden = !query;

        if (shouldFocus && firstMatch) {
            firstMatch.card.classList.add('is-focus');
            firstMatch.card.scrollIntoView({ behavior: 'smooth', block: 'center' });
            window.setTimeout(function () {
                firstMatch.card.classList.remove('is-focus');
            }, 1600);
        }
    }

    input.addEventListener('input', function () {
        filterServices(false);
        renderAutocomplete();
    });

    input.addEventListener('focus', function () {
        renderAutocomplete();
    });

    input.addEventListener('keydown', function (event) {
        if (event.key === 'Enter') {
            event.preventDefault();
            closeAutocomplete();
            filterServices(true);
        }
        if (event.key === 'Escape') {
            closeAutocomplete();
        }
    });

    button.addEventListener('click', function () {
        if (!input.value.trim()) {
            input.focus();
            return;
        }
        filterServices(true);
    });

    clearButton.addEventListener('click', function () {
        input.value = '';
        filterServices(false);
        closeAutocomplete();
        input.focus();
    });

    document.addEventListener('click', function (event) {
        if (!search.contains(event.target)) {
            closeAutocomplete();
        }
    });
})();
