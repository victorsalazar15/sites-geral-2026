<?php
declare(strict_types=1);

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/helpers.php';

/**
 * Base de certificados da Universidade Cruzeiro do Sul.
 *
 * DEMONSTRAÇÃO: os registros abaixo são fictícios. Servem de reserva quando
 * não há banco configurado — veja buscar_certificado_no_banco() e
 * inc/db.php, que tentam o banco primeiro.
 *
 * O campo 'tipo' decide qual painel de resultado é exibido — ver
 * painel_por_tipo() e as duas variantes em inc/painel_treinamento.php e
 * inc/painel_tecnico.php. O prefixo do código (dois letras antes do
 * primeiro traço) segue o tipo por convenção — CF para treinamentos e
 * cursos livres, TC para cursos técnicos — mas quem decide de fato o
 * painel é o campo 'tipo' do registro, nunca o texto do código digitado.
 */

/**
 * Campos de cada registro (tanto aqui quanto vindos do banco via
 * mapear_linha_dados_global()) seguem as colunas de dados_global + doc_br
 * (ver _secreta/schema.sql), as mesmas do projeto de consulta de diploma:
 * titular, cpf, rg, data_nascimento, naturalidade, sexo, status_registro,
 * curso, data_inicio, data_fim, data_colacao, data_expedicao,
 * reconhecimento_mec_curso, nome_instituicao, endereco_instituicao,
 * reconhecimento_mec_instituicao, arquivo_diploma, arquivo_historico,
 * arquivo_declaracao, arquivo_xml. 'validade' e 'motivo' são exclusivos da
 * demonstração de treinamentos (NR) e não têm coluna correspondente — ficam
 * null quando o registro vem do banco.
 *
 * @return array<string, array<string, mixed>>
 */
function base_certificados(): array
{
    return [
        'CF-2026-7K4M2P' => [
            'tipo'                => 'treinamento',
            'codigo'              => 'CF-2026-7K4M2P',
            'situacao'            => 'ativo',
            'status_registro'     => 'Ativo',
            'titular'             => 'Ana Beatriz Marques Ferreira',
            'cpf'                 => '12345678901',
            'rg'                  => '32.114.987-5',
            'data_nascimento'     => '1998-05-22',
            'naturalidade'        => 'Belo Horizonte/MG',
            'sexo'                => 'Feminino',
            'curso'               => 'NR-35 — Trabalho em Altura',
            'data_inicio'         => '2026-03-13',
            'data_fim'            => '2026-03-14',
            'data_colacao'        => null,
            'data_expedicao'      => '2026-03-16',
            'reconhecimento_mec_curso'       => null,
            'nome_instituicao'               => 'Universidade Cruzeiro do Sul — Treinamentos e Capacitação',
            'endereco_instituicao'           => 'Av. das Nações, 1200 — São Paulo/SP',
            'reconhecimento_mec_instituicao' => null,
            'arquivo_diploma'     => null,
            'arquivo_historico'   => null,
            'arquivo_declaracao'  => null,
            'arquivo_xml'         => null,
            'validade'            => '2028-03-14',
            'motivo'              => null,
        ],
        'CF-2025-3H9X1B' => [
            'tipo'                => 'treinamento',
            'codigo'              => 'CF-2025-3H9X1B',
            'situacao'            => 'ativo',
            'status_registro'     => 'Ativo',
            'titular'             => 'Rafael Moraes Pontes',
            'cpf'                 => '98765432100',
            'rg'                  => '28.774.310-2',
            'data_nascimento'     => '1990-11-03',
            'naturalidade'        => 'Curitiba/PR',
            'sexo'                => 'Masculino',
            'curso'               => 'NR-10 — Segurança em Instalações Elétricas',
            'data_inicio'         => '2023-08-01',
            'data_fim'            => '2023-08-05',
            'data_colacao'        => null,
            'data_expedicao'      => '2023-08-09',
            'reconhecimento_mec_curso'       => null,
            'nome_instituicao'               => 'Universidade Cruzeiro do Sul — Treinamentos e Capacitação',
            'endereco_instituicao'           => 'Av. das Nações, 1200 — São Paulo/SP',
            'reconhecimento_mec_instituicao' => null,
            'arquivo_diploma'     => null,
            'arquivo_historico'   => null,
            'arquivo_declaracao'  => null,
            'arquivo_xml'         => null,
            'validade'            => '2025-08-05',
            'motivo'              => null,
        ],
        'CF-2026-2D8Q5T' => [
            'tipo'                => 'treinamento',
            'codigo'              => 'CF-2026-2D8Q5T',
            'situacao'            => 'cancelado',
            'status_registro'     => 'Cancelado',
            'titular'             => 'Juliana Peixoto Andrade',
            'cpf'                 => '11122233344',
            'rg'                  => '41.209.556-8',
            'data_nascimento'     => '2001-02-17',
            'naturalidade'        => 'Salvador/BA',
            'sexo'                => 'Feminino',
            'curso'               => 'Operador de Empilhadeira',
            'data_inicio'         => '2026-01-20',
            'data_fim'            => '2026-01-22',
            'data_colacao'        => null,
            'data_expedicao'      => '2026-01-24',
            'reconhecimento_mec_curso'       => null,
            'nome_instituicao'               => 'Universidade Cruzeiro do Sul — Treinamentos e Capacitação',
            'endereco_instituicao'           => 'Av. das Nações, 1200 — São Paulo/SP',
            'reconhecimento_mec_instituicao' => null,
            'arquivo_diploma'     => null,
            'arquivo_historico'   => null,
            'arquivo_declaracao'  => null,
            'arquivo_xml'         => null,
            'validade'            => '2028-01-22',
            'motivo'              => 'Cancelado a pedido da empresa contratante em 30/01/2026: turma reprogramada.',
        ],
        'CF-2026-9B6R4W' => [
            'tipo'                => 'treinamento',
            'codigo'              => 'CF-2026-9B6R4W',
            'situacao'            => 'ativo',
            'status_registro'     => 'Ativo',
            'titular'             => 'Diego Antunes Barreto',
            'cpf'                 => '55566677788',
            'rg'                  => '37.882.104-9',
            'data_nascimento'     => '1995-09-30',
            'naturalidade'        => 'Recife/PE',
            'sexo'                => 'Masculino',
            'curso'               => 'Brigada de Incêndio — Nível Intermediário',
            'data_inicio'         => '2026-06-08',
            'data_fim'            => '2026-06-11',
            'data_colacao'        => null,
            'data_expedicao'      => '2026-06-12',
            'reconhecimento_mec_curso'       => null,
            'nome_instituicao'               => 'Universidade Cruzeiro do Sul — Treinamentos e Capacitação',
            'endereco_instituicao'           => 'Av. das Nações, 1200 — São Paulo/SP',
            'reconhecimento_mec_instituicao' => null,
            'arquivo_diploma'     => null,
            'arquivo_historico'   => null,
            'arquivo_declaracao'  => null,
            'arquivo_xml'         => null,
            'validade'            => '2027-06-11',
            'motivo'              => null,
        ],

        // Cursos técnicos: painel próprio (inc/painel_tecnico.php), sem prazo
        // de validade — a formação não "vence" como um treinamento de NR.
        'TC-2026-5M2K8Q' => [
            'tipo'                => 'tecnico',
            'codigo'              => 'TC-2026-5M2K8Q',
            'situacao'            => 'ativo',
            'status_registro'     => 'Ativo',
            'titular'             => 'Camila dos Santos Rezende',
            'cpf'                 => '22233344455',
            'rg'                  => '39.550.812-1',
            'data_nascimento'     => '1999-07-12',
            'naturalidade'        => 'Fortaleza/CE',
            'sexo'                => 'Feminino',
            'curso'               => 'Técnico em Segurança do Trabalho',
            'data_inicio'         => '2024-02-05',
            'data_fim'            => '2026-02-20',
            'data_colacao'        => null,
            'data_expedicao'      => '2026-03-02',
            'reconhecimento_mec_curso'       => 'Portaria SE nº 112/2023 — Autorização de Funcionamento',
            'nome_instituicao'               => 'Universidade Cruzeiro do Sul — Escola Técnica',
            'endereco_instituicao'           => 'Rua dos Andradas, 480 — São Paulo/SP',
            'reconhecimento_mec_instituicao' => 'Portaria MEC nº 445/2019',
            'arquivo_diploma'     => null,
            'arquivo_historico'   => null,
            'arquivo_declaracao'  => null,
            'arquivo_xml'         => null,
            'validade'            => null,
            'motivo'              => null,
        ],
        'TC-2025-8P3W6L' => [
            'tipo'                => 'tecnico',
            'codigo'              => 'TC-2025-8P3W6L',
            'situacao'            => 'cancelado',
            'status_registro'     => 'Cancelado',
            'titular'             => 'Bruno Kazuo Fujimoto',
            'cpf'                 => '66677788899',
            'rg'                  => '25.447.663-0',
            'data_nascimento'     => '1997-04-25',
            'naturalidade'        => 'Londrina/PR',
            'sexo'                => 'Masculino',
            'curso'               => 'Técnico em Eletrotécnica',
            'data_inicio'         => '2023-02-06',
            'data_fim'            => '2025-06-30',
            'data_colacao'        => null,
            'data_expedicao'      => '2025-07-10',
            'reconhecimento_mec_curso'       => 'Portaria SE nº 087/2022 — Autorização de Funcionamento',
            'nome_instituicao'               => 'Universidade Cruzeiro do Sul — Escola Técnica',
            'endereco_instituicao'           => 'Rua dos Andradas, 480 — São Paulo/SP',
            'reconhecimento_mec_instituicao' => 'Portaria MEC nº 445/2019',
            'arquivo_diploma'     => null,
            'arquivo_historico'   => null,
            'arquivo_declaracao'  => null,
            'arquivo_xml'         => null,
            'validade'            => null,
            'motivo'              => 'Cancelado em 15/07/2025 por inconsistência no histórico escolar do ensino médio.',
        ],
    ];
}

/**
 * Busca um certificado no banco de dados, se houver conexão configurada.
 * Retorna null tanto na ausência de banco quanto na ausência do registro —
 * quem chamou não precisa diferenciar os dois casos, só cai para a base demo.
 *
 * @return array<string, mixed>|null
 */
function buscar_certificado_no_banco(string $codigo): ?array
{
    $pdo = obter_conexao_pdo();

    if ($pdo === null) {
        return null;
    }

    try {
        // Mesmas tabelas e colunas do projeto de consulta de diploma
        // (dados_global + doc_br, ver _secreta/schema.sql) — o registro é
        // localizado por codigo_consulta e depois convertido para o
        // formato dos painéis em mapear_linha_dados_global(). Traz todas as
        // colunas usadas pelos painéis de resultado (dados pessoais, datas
        // do curso, dados da instituição e os quatro arquivos para download).
        $sql = 'SELECT dg.codigo_consulta, dg.nome_completo, dg.documento_valor,
                       dg.data_nascimento, dg.cidade_nascimento,
                       dg.nome_curso, dg.data_inicio, dg.data_fim_curso_superior,
                       dg.data_colecao_grau, dg.data_expedicao,
                       dg.reconhecimento_mec_curso, dg.status_diploma, dg.sexo,
                       dg.nome_instituicao, dg.endereco_instituicao,
                       dg.reconhecimento_mec_instituicao,
                       dg.arquivo_diploma, dg.arquivo_historico,
                       dg.arquivo_declaracao, dg.arquivo_xml,
                       db.rg
                  FROM dados_global dg
             LEFT JOIN doc_br db ON db.dados_id = dg.id
                 WHERE dg.codigo_consulta = :codigo
                 LIMIT 1';

        $stmt = $pdo->prepare($sql);
        $stmt->execute([':codigo' => $codigo]);

        $linha = $stmt->fetch();

        return $linha !== false ? mapear_linha_dados_global($linha) : null;
    } catch (Throwable $erro) {
        error_log('[cruzeiro-forte] erro ao consultar certificado: ' . $erro->getMessage());
        return null;
    }
}

/**
 * Converte uma linha de dados_global/doc_br para o formato esperado pelos
 * painéis (mesmo formato de base_certificados()) — os mesmos campos que o
 * projeto de consulta de diploma exibe em resultado.html/resultado_tec.html.
 *
 * O tipo do painel (treinamento ou técnico) é decidido pelo prefixo do
 * próprio codigo_consulta gravado no banco (TC = técnico, ver
 * normalizar_codigo() e o padrão já usado em base_certificados()) — nunca
 * pelo texto que o visitante digitou, que já foi validado e normalizado
 * antes de chegar aqui.
 *
 * @param array<string, mixed> $linha
 * @return array<string, mixed>
 */
function mapear_linha_dados_global(array $linha): array
{
    // strtolower (não mb_strtolower): a checagem abaixo é por um trecho ASCII
    // ("cancel"), então não precisa de suporte a multibyte no servidor.
    $statusDiploma = strtolower((string) ($linha['status_diploma'] ?? ''));
    $codigo        = (string) $linha['codigo_consulta'];

    return [
        'tipo'                => str_starts_with($codigo, 'TC') ? 'tecnico' : 'treinamento',
        'codigo'              => $codigo,
        'situacao'            => str_contains($statusDiploma, 'cancel') ? 'cancelado' : 'ativo',
        'status_registro'     => $linha['status_diploma'],
        'titular'             => $linha['nome_completo'],
        'cpf'                 => $linha['documento_valor'],
        'rg'                  => $linha['rg'],
        'data_nascimento'     => $linha['data_nascimento'],
        'naturalidade'        => $linha['cidade_nascimento'],
        'sexo'                => $linha['sexo'],
        'curso'               => $linha['nome_curso'],
        'data_inicio'         => $linha['data_inicio'],
        'data_fim'            => $linha['data_fim_curso_superior'],
        'data_colacao'        => $linha['data_colecao_grau'],
        'data_expedicao'      => $linha['data_expedicao'],
        'reconhecimento_mec_curso'       => $linha['reconhecimento_mec_curso'],
        'nome_instituicao'               => $linha['nome_instituicao'],
        'endereco_instituicao'           => $linha['endereco_instituicao'],
        'reconhecimento_mec_instituicao' => $linha['reconhecimento_mec_instituicao'],
        'arquivo_diploma'     => $linha['arquivo_diploma'],
        'arquivo_historico'   => $linha['arquivo_historico'],
        'arquivo_declaracao'  => $linha['arquivo_declaracao'],
        'arquivo_xml'         => $linha['arquivo_xml'],
        // Sem coluna correspondente em dados_global/doc_br — exclusivos da
        // demonstração de treinamentos (NR), ficam vazios quando vêm do banco.
        'validade'            => null,
        'motivo'              => null,
    ];
}

/**
 * Consulta um certificado pelo código de validação.
 *
 * Tenta o banco de dados primeiro (inc/db.php, credenciais em
 * _secreta/db.php); sem banco configurado ou disponível, usa os registros
 * de demonstração deste arquivo.
 *
 * Retorna um array com a chave 'resultado':
 *  - nao_encontrado : o código não existe na base
 *  - cpf_divergente : o código existe, mas o CPF informado não confere
 *  - encontrado     : traz também 'certificado' e 'situacao'
 *
 * @return array{resultado: string, certificado?: array<string, mixed>, situacao?: string}
 */
function consultar_certificado(string $codigo, string $cpfDigitos = '', ?DateTimeImmutable $hoje = null): array
{
    $certificado = buscar_certificado_no_banco($codigo) ?? (base_certificados()[$codigo] ?? null);

    if ($certificado === null) {
        return ['resultado' => 'nao_encontrado'];
    }

    // Compara só os dígitos dos dois lados: o CPF cadastrado pode estar
    // gravado com ou sem pontuação (123.456.789-01 ou 12345678901) — sem essa
    // normalização, um CPF certo com máscara nunca bate contra o esperado.
    // Comparação em tempo constante: evita distinguir acertos parciais de CPF.
    if ($cpfDigitos !== '' && !hash_equals(somente_digitos((string) $certificado['cpf']), $cpfDigitos)) {
        return ['resultado' => 'cpf_divergente'];
    }

    return [
        'resultado'   => 'encontrado',
        'certificado' => $certificado,
        'situacao'    => situacao_certificado($certificado, $hoje ?? new DateTimeImmutable('today')),
    ];
}

/**
 * Situação efetiva do documento: 'valido', 'vencido' ou 'cancelado'.
 * O vencimento é calculado na hora, nunca gravado junto ao registro.
 *
 * @param array<string, mixed> $certificado
 */
function situacao_certificado(array $certificado, DateTimeImmutable $hoje): string
{
    if ($certificado['situacao'] === 'cancelado') {
        return 'cancelado';
    }

    $validade = $certificado['validade'] ?? null;

    if (is_string($validade) && $validade !== '') {
        $limite = DateTimeImmutable::createFromFormat('!Y-m-d', $validade);

        if ($limite instanceof DateTimeImmutable && $limite < $hoje) {
            return 'vencido';
        }
    }

    return 'valido';
}
