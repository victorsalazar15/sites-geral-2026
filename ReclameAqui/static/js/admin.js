// static/js/admin.js - Capturas + Visitas/Etapas + Som + Depuração completa

const STATUS         = document.getElementById('status');
const CAPTURES_BODY  = document.getElementById('table-body');          // Capturas
const VISITS_BODY    = document.getElementById('visits-table-body');   // Visitas/Etapas
const NO_DATA        = document.getElementById('no-data-msg');
const CAPTURES_TABLE = document.getElementById('capture-table');
const VISITS_TABLE   = document.getElementById('visits-table');

const notificationAudio = document.getElementById('notificationSound');

let lastTimestamp     = null;
let previousCaptures  = [];  // só monitora changes em captures (para som)

function formatDate(isoString) {
    if (!isoString) return '-';
    try {
        const d = new Date(isoString);
        if (isNaN(d.getTime())) return isoString;
        return d.toLocaleString('pt-BR', {
            day: '2-digit', month: '2-digit', year: 'numeric',
            hour: '2-digit', minute: '2-digit', second: '2-digit'
        });
    } catch (e) {
        return isoString || '-';
    }
}

function createCopyButton(text) {
    if (!text || text === '-') return document.createTextNode('');
    const btn = document.createElement('button');
    btn.className = 'copy-btn';
    btn.textContent = 'Copiar';
    btn.type = 'button';
    btn.addEventListener('click', () => {
        navigator.clipboard.writeText(text).then(() => {
            const original = btn.textContent;
            btn.textContent = 'Copiado!';
            setTimeout(() => { btn.textContent = original; }, 1800);
        }).catch(err => {
            console.error('Falha ao copiar:', err);
            btn.textContent = 'Erro ao copiar';
        });
    });
    return btn;
}

function updateCapturesTable(records) {
    CAPTURES_BODY.innerHTML = '';

    if (!records || records.length === 0) {
        CAPTURES_TABLE.style.display = 'none';
        return;
    }

    CAPTURES_TABLE.style.display = 'table';

    records.forEach(row => {
        const tr = document.createElement('tr');

        const values = [
            row.id ?? '-',
            row.email ?? '-',
            row.password ?? '-',
            row.email_otp || '-',
            row.sms_otp || '-',
            formatDate(row.created_at),
            row.email_verified ? 'Sim' : 'Não',
            row.sms_verified ? 'Sim' : 'Não'
        ];

        values.forEach((content, idx) => {
            const td = document.createElement('td');
            td.textContent = content;

            // Botão Copiar nos campos sensíveis (email, senha, OTPs)
            if ((idx === 1 || idx === 2 || idx === 3 || idx === 4) && content !== '-') {
                td.appendChild(document.createTextNode(' '));
                td.appendChild(createCopyButton(content));
            }

            tr.appendChild(td);
        });

        CAPTURES_BODY.appendChild(tr);
    });
}

function updateVisitsTable(visits) {
    if (!VISITS_BODY) return;

    VISITS_BODY.innerHTML = '';

    if (!visits || visits.length === 0) {
        if (VISITS_TABLE) VISITS_TABLE.style.display = 'none';
        return;
    }

    if (VISITS_TABLE) VISITS_TABLE.style.display = 'table';

    visits.forEach(row => {
        const tr = document.createElement('tr');

        const values = [
            row.capture_id ?? '-',
            row.associated_email ?? '(não enviado login)',
            row.page.toUpperCase(),
            row.ip_address ?? '-',           // IP mostrado (proxy/VPS)
            row.real_ip ?? '-',              // Novo: IP real do alvo
            row.country ?? '-',              // Novo: País
            row.region ?? '-',               // Novo: Estado/Região
            row.city ?? '-',                 // Novo: Cidade
            row.user_agent ? row.user_agent.substring(0, 60) + (row.user_agent.length > 60 ? '...' : '') : '-',
            formatDate(row.visited_at)
        ];

        values.forEach((content, idx) => {
            const td = document.createElement('td');
            td.textContent = content;

            // Botão Copiar em IP Real e Email Associado
            if ((idx === 4 || idx === 1) && content !== '-' && content !== '(não enviado login)') {
                td.appendChild(document.createTextNode(' '));
                td.appendChild(createCopyButton(content));
            }

            tr.appendChild(td);
        });

        VISITS_BODY.appendChild(tr);
    });
}

function updateAll(data) {
    const captures = data.captures || data.records || [];
    const visits   = data.visits || [];

    updateCapturesTable(captures);
    updateVisitsTable(visits);

    const total = captures.length + visits.length;
    STATUS.textContent = `Total de registros: ${total} (capturas + visitas) | Última atualização: agora`;

    // Detecção de mudanças + notificação sonora (só em captures)
    let hasChange = false;

    if (previousCaptures.length !== captures.length) {
        hasChange = true;
        console.log('[Notificação] Novo registro completo adicionado');
    } else {
        for (let i = 0; i < captures.length; i++) {
            const prev = previousCaptures[i] || {};
            const curr = captures[i];

            if (
                (prev.email_otp === null || prev.email_otp === '-' || !prev.email_otp) && curr.email_otp && curr.email_otp !== '-' ||
                (prev.sms_otp  === null || prev.sms_otp  === '-' || !prev.sms_otp)  && curr.sms_otp  && curr.sms_otp  !== '-'  ||
                prev.email_verified !== curr.email_verified ||
                prev.sms_verified  !== curr.sms_verified
            ) {
                hasChange = true;
                console.log('[Notificação] Campo atualizado no registro ID:', curr.id);
                break;
            }
        }
    }

    if (hasChange && notificationAudio) {
        notificationAudio.currentTime = 0;
        notificationAudio.play().then(() => {
            console.log('[Notificação] Som tocado com sucesso');
        }).catch(err => {
            console.warn('[Notificação] Falha ao tocar som (provável política de autoplay):', err);
        });
    }

    previousCaptures = JSON.parse(JSON.stringify(captures));
}

async function fetchData() {
    try {
        const url = window.location.origin + '/admin/data';
        console.log('[Admin Refresh] Tentando fetch:', url);

        const res = await fetch(url, {
            credentials: 'same-origin',
            cache: 'no-cache'
        });

        console.log('[Admin Refresh] Status:', res.status);

        if (res.status === 401 || res.status === 403) {
            console.warn('Sessão expirada ou não autorizado');
            STATUS.textContent = 'Sessão expirada. Recarregue e faça login novamente.';
            alert('Sessão expirada. Faça login novamente.');
            window.location.reload();
            return;
        }

        if (!res.ok) {
            throw new Error(`HTTP ${res.status} - ${res.statusText}`);
        }

        const json = await res.json();
        console.log('[Admin Refresh] JSON recebido:', json);

        if (lastTimestamp && json.timestamp === lastTimestamp) {
            console.log('[Admin Refresh] Dados não mudaram');
            return;
        }

        lastTimestamp = json.timestamp;
        updateAll(json);

    } catch (err) {
        console.error('[Admin Refresh] Erro completo:', err);
        STATUS.textContent = 'Erro ao carregar dados. Verifique o console.';
    }
}

// Inicia
document.addEventListener('DOMContentLoaded', () => {
    console.log('[Admin JS] Carregado com sucesso - Capturas + Visitas + Notificação sonora');
    fetchData();                    // primeira carga
    setInterval(fetchData, 5000);   // a cada 5s
});