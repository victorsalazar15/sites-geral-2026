<?php
declare(strict_types=1);

/**
 * Camada de proteção contra abuso automatizado.
 *
 * Importante: essa camada só decide se a requisição é ATENDIDA ou BLOQUEADA.
 * Nunca existem duas versões de conteúdo — quem passa aqui vê exatamente a
 * mesma página de consulta que qualquer outra pessoa; quem é bloqueado
 * recebe uma resposta de erro honesta (403/429), nunca uma página disfarçada
 * de resultado. Isso não é ocultação de conteúdo de verificadores — é
 * controle de acesso comum, o mesmo tipo de proteção usado contra scanners
 * e scraping em qualquer formulário público.
 */

const PROTECAO_PADROES_SCANNER = [
    'nmap', 'nikto', 'sqlmap', 'acunetix', 'nessus', 'openvas', 'qualys',
    'masscan', 'zgrab', 'zmap', 'censys', 'shodan', 'wpscan',
];

const PROTECAO_PADROES_AUTOMACAO = [
    'curl', 'wget', 'python-requests', 'python-urllib', 'scrapy', 'libcurl',
    'okhttp', 'go-http-client', 'axios', 'node-fetch', 'httpclient', 'httpx',
    'headless', 'phantomjs', 'selenium', 'puppeteer', 'playwright',
    'chromedriver', 'geckodriver', 'mechanize',
];

/**
 * Buscadores, redes sociais e ferramentas de SEO. A página de consulta
 * expõe nome e curso de gente de verdade (CPF já vem mascarado) — não tem
 * por que ficar indexada nem raspada por essas ferramentas, então bloquear
 * é proteção de privacidade, não só anti-abuso. As entradas genéricas
 * ('bot', 'crawler', 'spider', 'scanner') pegam o resto; por isso só contam
 * quando o user-agent não parece também um navegador de verdade — um Chrome
 * de verdade não deve cair aqui por acidente.
 */
const PROTECAO_PADROES_CRAWLER = [
    'googlebot', 'googleother', 'adsbot-google', 'mediapartners-google',
    'bingbot', 'msnbot', 'adidxbot', 'slurp', 'duckduckbot', 'baiduspider', 'yandex',
    'facebookexternalhit', 'facebot', 'fbav', 'fban', 'fb_iab',
    'ahrefsbot', 'semrushbot', 'mj12bot', 'dotbot', 'rogerbot', 'blexbot',
    'petalbot', 'sogou', 'exabot', 'ia_archiver', 'archive.org_bot',
    'bot', 'crawler', 'spider', 'scanner',
];

/**
 * Números de ASN de provedores de nuvem/hospedagem. Uma pessoa consultando
 * um certificado normalmente está numa rede residencial ou móvel — tráfego
 * saindo direto de AWS/GCP/Azure/OVH/Hetzner/etc. é sinal forte de script
 * rodando em servidor, não visitante humano.
 *
 * Atenção ao publicar atrás de um proxy (Cloudflare, por exemplo): o IP que
 * chega em ip_cliente() precisa ser o do visitante, não o do proxy — senão
 * essa checagem classifica o próprio proxy como datacenter e bloqueia todo
 * mundo. Ver o comentário de ip_cliente().
 */
const PROTECAO_ASNS_DATACENTER = [
    16509, // Amazon AWS
    14618, // Amazon AWS
    15169, // Google Cloud
    8075,  // Microsoft Azure
    14061, // DigitalOcean
    16276, // OVH
    24940, // Hetzner
    20473, // Vultr / Choopa
    13335, // Cloudflare
    63949, // Linode / Akamai
];

/** Nome do campo-armadilha do formulário: invisível para gente, tentador para robôs. */
const PROTECAO_CAMPO_HONEYPOT = 'empresa';

/**
 * IP do visitante. Cabeçalhos de proxy (X-Forwarded-For etc.) são
 * informados pelo próprio cliente e podem ser falsificados — só confie
 * neles quando o site estiver mesmo atrás de um proxy conhecido (ex.:
 * Cloudflare). Em desenvolvimento local, fica em REMOTE_ADDR.
 */
function ip_cliente(): string
{
    return $_SERVER['REMOTE_ADDR'] ?? '0.0.0.0';
}

function user_agent_cliente(): string
{
    return strtolower((string) ($_SERVER['HTTP_USER_AGENT'] ?? ''));
}

/** @param string[] $padroes */
function primeiro_padrao_encontrado(string $agenteUsuario, array $padroes): ?string
{
    foreach ($padroes as $padrao) {
        if (str_contains($agenteUsuario, $padrao)) {
            return $padrao;
        }
    }

    return null;
}

function honeypot_preenchido(): bool
{
    return trim((string) ($_POST[PROTECAO_CAMPO_HONEYPOT] ?? '')) !== '';
}

/** Evita que os padrões genéricos de crawler ('bot', 'spider'...) peguem um navegador de verdade. */
function parece_navegador_de_verdade(string $agenteUsuario): bool
{
    return primeiro_padrao_encontrado($agenteUsuario, ['chrome', 'safari', 'firefox', 'edg/']) !== null;
}

/**
 * IP é local ou de rede privada — nunca faz sentido consultar ASN pra ele
 * (localhost nos testes, rede interna atrás de outro proxy etc.).
 */
function ip_privado_ou_local(string $ip): bool
{
    return filter_var(
        $ip,
        FILTER_VALIDATE_IP,
        FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE
    ) === false;
}

/**
 * Descobre o ASN do IP via ip-api.com (gratuito, sem chave) e diz se está
 * na lista de datacenters. Guarda o resultado em cache por 24h em
 * _secreta/estado/asn/ pra não bater na API de novo a cada requisição do
 * mesmo IP, e falha aberto: qualquer problema (rede fora, timeout, resposta
 * estranha) e a checagem simplesmente não conta ponto nenhum — uma consulta
 * de terceiro instável nunca deve travar a página.
 */
function asn_de_datacenter(string $ip): bool
{
    if (ip_privado_ou_local($ip)) {
        return false;
    }

    $dir = protecao_diretorio_estado() . '/asn';

    if (!is_dir($dir)) {
        @mkdir($dir, 0700, true);
    }

    $arquivo    = $dir . '/' . hash('sha256', $ip) . '.json';
    $ttlSegundos = 86400;

    $cache = @file_get_contents($arquivo);

    if ($cache !== false) {
        $dados = json_decode($cache, true);

        if (is_array($dados) && isset($dados['quando'], $dados['datacenter'])
            && time() - (int) $dados['quando'] < $ttlSegundos) {
            return (bool) $dados['datacenter'];
        }
    }

    $datacenter = null;

    try {
        $contexto = stream_context_create(['http' => ['timeout' => 2]]);
        $resposta = @file_get_contents(
            'http://ip-api.com/json/' . urlencode($ip) . '?fields=status,as',
            false,
            $contexto
        );

        if ($resposta !== false) {
            $json = json_decode($resposta, true);

            if (is_array($json) && ($json['status'] ?? '') === 'success' && isset($json['as'])) {
                // Formato "AS16509 Amazon.com, Inc." — pega só o número.
                if (preg_match('/^AS(\d+)/', (string) $json['as'], $m) === 1) {
                    $datacenter = in_array((int) $m[1], PROTECAO_ASNS_DATACENTER, true);
                }
            }
        }
    } catch (Throwable $erro) {
        error_log('[cruzeiro-forte] falha ao consultar ASN: ' . $erro->getMessage());
    }

    if ($datacenter === null) {
        // Não deu pra descobrir: não pontua, mas também não grava cache —
        // tenta de novo na próxima requisição em vez de fixar um "não sei".
        return false;
    }

    @file_put_contents($arquivo, json_encode(['quando' => time(), 'datacenter' => $datacenter]), LOCK_EX);

    return $datacenter;
}

/**
 * Diretório de estado interno (contadores de limite, log de acesso).
 * Fica dentro de _secreta/, já bloqueado por .htaccess.
 */
function protecao_diretorio_estado(): string
{
    $dir = __DIR__ . '/../_secreta/estado';

    if (!is_dir($dir)) {
        @mkdir($dir, 0700, true);
    }

    return $dir;
}

/**
 * Limite de requisições por IP, independente de sessão/cookies — usa um
 * arquivo por IP com trava (flock) para não perder contagem em requisições
 * simultâneas. Se o armazenamento falhar por qualquer motivo, a consulta
 * segue liberada: um problema de disco nunca deve travar a página inteira.
 */
function limite_por_ip_excedido(string $ip, int $limite = 30, int $janelaSegundos = 60): bool
{
    $arquivo = protecao_diretorio_estado() . '/' . hash('sha256', $ip) . '.json';

    $identificador = @fopen($arquivo, 'c+');

    if ($identificador === false) {
        return false;
    }

    flock($identificador, LOCK_EX);

    $conteudo  = stream_get_contents($identificador) ?: '';
    $registros = json_decode($conteudo, true);
    $registros = is_array($registros) ? $registros : [];

    $agora     = time();
    $registros = array_values(array_filter(
        $registros,
        static fn ($momento): bool => is_int($momento) && $momento > $agora - $janelaSegundos
    ));

    $excedeu     = count($registros) >= $limite;
    $registros[] = $agora;

    ftruncate($identificador, 0);
    rewind($identificador);
    fwrite($identificador, json_encode($registros));
    fflush($identificador);
    flock($identificador, LOCK_UN);
    fclose($identificador);

    return $excedeu;
}

/** Grava uma linha de auditoria em _secreta/log/acesso.log. */
function registrar_acesso(string $ip, string $agenteUsuario, string $tipo, string $motivo = ''): void
{
    $dir = __DIR__ . '/../_secreta/log';

    if (!is_dir($dir)) {
        @mkdir($dir, 0700, true);
    }

    $linha = sprintf(
        "[%s] ip=%s tipo=%s motivo=%s ua=%s\n",
        (new DateTimeImmutable('now'))->format('Y-m-d H:i:s'),
        $ip,
        $tipo,
        $motivo !== '' ? $motivo : '-',
        substr($agenteUsuario, 0, 140)
    );

    @file_put_contents($dir . '/acesso.log', $linha, FILE_APPEND | LOCK_EX);
}

/**
 * Avalia a requisição atual e decide se ela deve ser bloqueada.
 *
 * A pontuação soma sinais de abuso; a partir de 6 pontos a requisição é
 * recusada. Isso é deliberadamente mais simples que um score de fraude de
 * terceiros: aqui o objetivo é impedir scraping e varredura automatizada
 * do formulário, não classificar quem é humano com precisão.
 *
 * @return array{bloqueado: bool, status: int, motivo: string}
 */
function avaliar_requisicao(): array
{
    $ip            = ip_cliente();
    $agenteUsuario = user_agent_cliente();
    $pontos        = 0;
    $motivos       = [];

    if (honeypot_preenchido()) {
        $pontos += 10;
        $motivos[] = 'honeypot preenchido';
    }

    if ($agenteUsuario === '') {
        $pontos += 5;
        $motivos[] = 'sem user-agent';
    }

    $scanner = primeiro_padrao_encontrado($agenteUsuario, PROTECAO_PADROES_SCANNER);
    if ($scanner !== null) {
        $pontos += 8;
        $motivos[] = "scanner ($scanner)";
    }

    $automacao = primeiro_padrao_encontrado($agenteUsuario, PROTECAO_PADROES_AUTOMACAO);
    if ($automacao !== null) {
        $pontos += 6;
        $motivos[] = "automacao ($automacao)";
    }

    $crawler = primeiro_padrao_encontrado($agenteUsuario, PROTECAO_PADROES_CRAWLER);
    if ($crawler !== null && !parece_navegador_de_verdade($agenteUsuario)) {
        $pontos += 6;
        $motivos[] = "crawler ($crawler)";
    }

    if (asn_de_datacenter($ip)) {
        $pontos += 6;
        $motivos[] = 'asn de datacenter';
    }

    $cabecalhosNavegador = ['HTTP_ACCEPT', 'HTTP_ACCEPT_LANGUAGE', 'HTTP_SEC_FETCH_SITE', 'HTTP_SEC_FETCH_MODE', 'HTTP_SEC_FETCH_DEST'];
    $cabecalhosAusentes  = count(array_filter(
        $cabecalhosNavegador,
        static fn ($chave): bool => !isset($_SERVER[$chave])
    ));

    if ($cabecalhosAusentes >= 3) {
        $pontos += 2;
        $motivos[] = "cabecalhos de navegador ausentes ($cabecalhosAusentes/5)";
    }

    if (in_array($_SERVER['REQUEST_METHOD'] ?? '', ['TRACE', 'CONNECT'], true)) {
        $pontos += 5;
        $motivos[] = 'metodo http suspeito';
    }

    if (limite_por_ip_excedido($ip)) {
        $pontos += 10;
        $motivos[] = 'limite de requisicoes por ip';
    }

    $bloqueado = $pontos >= 6;
    $status    = $bloqueado ? ($pontos >= 10 ? 429 : 403) : 200;
    $motivo    = implode('; ', $motivos);

    registrar_acesso($ip, $agenteUsuario, $bloqueado ? 'BLOQUEADO' : 'OK', $motivo);

    return ['bloqueado' => $bloqueado, 'status' => $status, 'motivo' => $motivo];
}
