<?php
declare(strict_types=1);

/**
 * Funções utilitárias da central de validação.
 */

/** Escapa texto para saída em HTML. */
function e(?string $valor): string
{
    return htmlspecialchars((string) $valor, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

/**
 * Normaliza o código digitado pelo usuário.
 * Aceita "cf 2026 7k4m2p", "CF20267K4M2P" ou "cf-2026-7k4m2p"
 * e devolve sempre "CF-2026-7K4M2P".
 */
function normalizar_codigo(string $entrada): string
{
    $limpo = strtoupper(preg_replace('/[^A-Za-z0-9]/', '', $entrada) ?? '');

    if (preg_match('/^([A-Z]{2})(\d{4})([A-Z0-9]{6})$/', $limpo, $partes) === 1) {
        return $partes[1] . '-' . $partes[2] . '-' . $partes[3];
    }

    return $limpo;
}

/** Mantém apenas os dígitos de um CPF informado. */
function somente_digitos(string $entrada): string
{
    return preg_replace('/\D/', '', $entrada) ?? '';
}

/** Exibe o CPF parcialmente oculto: 123.456.789-01 vira ***.456.789-**. */
function mascarar_cpf(string $cpf): string
{
    $cpf = somente_digitos($cpf);

    if (strlen($cpf) !== 11) {
        return '---';
    }

    return '***.' . substr($cpf, 3, 3) . '.' . substr($cpf, 6, 3) . '-**';
}

/** Converte uma data ISO (AAAA-MM-DD) para o formato brasileiro. */
function data_br(?string $iso): string
{
    if ($iso === null || $iso === '') {
        return 'Não se aplica';
    }

    $data = DateTimeImmutable::createFromFormat('!Y-m-d', $iso);

    return $data instanceof DateTimeImmutable ? $data->format('d/m/Y') : 'Data inválida';
}

/** Formata a carga horária em horas. */
function carga_horaria(int $horas): string
{
    return $horas . ($horas === 1 ? ' hora' : ' horas');
}

/**
 * Protocolo da consulta: identifica o atendimento sem expor o código completo.
 * Serve como referência caso o usuário precise falar com a secretaria.
 */
function gerar_protocolo(string $codigo, DateTimeImmutable $momento): string
{
    $resumo = strtoupper(substr(hash('sha256', $codigo . $momento->format('YmdHi')), 0, 8));

    return $momento->format('Ymd') . '-' . $resumo;
}

/**
 * Limitador simples de consultas por sessão.
 * Códigos de validação são curtos, então a página não pode servir
 * de oráculo para tentativa e erro em massa.
 */
function consulta_permitida(int $limite = 12, int $janelaSegundos = 60): bool
{
    $agora = time();
    $historico = $_SESSION['consultas'] ?? [];

    $historico = array_values(array_filter(
        $historico,
        static fn (int $momento): bool => $momento > $agora - $janelaSegundos
    ));

    if (count($historico) >= $limite) {
        $_SESSION['consultas'] = $historico;
        return false;
    }

    $historico[] = $agora;
    $_SESSION['consultas'] = $historico;

    return true;
}
