# Consulta de certificado — Faculdade de Tecnologia Equipe Darwin

Página em PHP para validação pública de certificados emitidos pela marca
Faculdade de Tecnologia Equipe Darwin. O visitante informa o código impresso no documento e a página
responde se a emissão é autêntica e se o certificado continua no prazo.

Todo visitante que passa pela proteção contra abuso vê exatamente a mesma
página de consulta — não existe uma versão diferente para bot e outra para
humano. Quem é bloqueado recebe uma resposta de erro honesta (403/429), nunca
um resultado disfarçado.

## Arquivos

```
index.php               página e tratamento do formulário
download.php            entrega os arquivos (XML, diploma, histórico, declaração) de uploads/
bloqueado.php           resposta para requisições bloqueadas (403/429)
inc/protecao.php        rate limit por IP, honeypot, bloqueio de scanner/automação
inc/db.php              conexão PDO (MySQL/MariaDB) usando as credenciais de _secreta/db.php
inc/helpers.php         normalização de código, máscara de CPF, datas, limite por sessão
inc/certificados.php    consulta ao banco com fallback para dados de demonstração
inc/painel_treinamento.php  campos do painel de treinamento / curso livre
inc/painel_tecnico.php      campos do painel de curso técnico
inc/.htaccess           bloqueia acesso direto aos arquivos internos
.htaccess               tira o README do alcance público
uploads/                arquivos de diploma/certificado (XML, PDF...), servidos só via download.php
uploads/.htaccess       bloqueia acesso direto à pasta uploads/ na URL
_secreta/db.php          credenciais do banco (fora do repositório)
_secreta/schema.sql      referência das tabelas dados_global/doc_br (não é executado pelo código)
_secreta/.htaccess       bloqueia toda a pasta _secreta/ na URL
_secreta/estado/         contadores de limite por IP (criado em tempo de execução)
_secreta/log/             log de acesso (criado em tempo de execução)
assets/styles.css        estilos, incluindo layout de impressão do comprovante
assets/mascara.js        máscara nos campos de código (XX-AAAA-XXXXXX) e CPF (000.000.000-00)
```

## Como rodar

### No Apache do XAMPP (configurado)

A pasta está ligada ao `htdocs` por uma junction, então o projeto continua em
`Documents\Scorpion\demo-cruzeiro` e o Apache o enxerga em `/cruzeiro`:

```
C:\xampp\htdocs\cruzeiro  ->  C:\Users\Micro\Documents\Scorpion\demo-cruzeiro
```

Endereço: <http://localhost/cruzeiro/>

Editar os arquivos no projeto reflete direto no site — não há cópia a manter em
dia. Para desfazer a ligação: `rmdir C:\xampp\htdocs\cruzeiro` (remove só o
atalho, os arquivos ficam onde estão).

Se o Apache estiver parado, abra o XAMPP Control Panel e clique em **Start** na
linha do Apache.

Pelo celular, na mesma rede: <http://192.168.1.32/cruzeiro/> — útil para testar
o QR Code de verdade. Pode ser necessário liberar a porta 80 no firewall do
Windows.

### Sem Apache, com o PHP embutido

```bash
C:/xampp/php/php.exe -S 127.0.0.1:8000 -t "C:/Users/Micro/Documents/Scorpion/demo-cruzeiro"
```

Depois abra `http://127.0.0.1:8000/index.php`. Atenção: o servidor embutido
ignora `.htaccess`, então `inc/` e `_secreta/` ficam acessíveis pela URL nesse
modo — use-o só para desenvolvimento, nunca para expor a pasta na rede.

Em produção, basta publicar a pasta em qualquer hospedagem com PHP 8.0 ou
superior e MySQL/MariaDB.

## Códigos de demonstração

| Código            | Tipo       | Situação   |
|-------------------|------------|------------|
| `CF-2026-7K4M2P`  | treinamento | válido     |
| `CF-2026-9B6R4W`  | treinamento | válido     |
| `CF-2025-3H9X1B`  | treinamento | vencido (validade expirada) |
| `CF-2026-2D8Q5T`  | treinamento | cancelado  |
| `TC-2026-5M2K8Q`  | técnico     | válido     |
| `TC-2025-8P3W6L`  | técnico     | cancelado  |

O CPF do primeiro registro é `123.456.789-01`, útil para testar a conferência
de titularidade.

## Dois painéis, um por tipo de curso

O prefixo do código indica o tipo de curso — `CF` para treinamentos e cursos
livres, `TC` para cursos técnicos — mas quem decide de fato qual painel a
página mostra é o campo `tipo` do registro (`inc/certificados.php` ou a coluna
`tipo` da tabela), nunca o texto que o visitante digitou. Isso evita que um
código mal formatado acabe puxando o painel errado.

Os dois painéis mostram os mesmos campos do projeto de consulta de diploma
(colunas de `dados_global`/`doc_br` — ver "Banco de dados" abaixo):

- **Treinamento / curso livre** (`inc/painel_treinamento.php`): titular, CPF,
  RG, data de nascimento, naturalidade, sexo, curso, início, conclusão,
  colação, expedição, válido até (só quando há validade cadastrada),
  reconhecimento MEC do curso, dados da instituição emissora, status do
  registro, código de validação, e download de XML/diploma/histórico/declaração
  (só aparecem os que existirem).
- **Curso técnico** (`inc/painel_tecnico.php`): os mesmos campos pessoais e de
  instituição, sem colação nem reconhecimento MEC do curso (a formação técnica
  não tem prazo de validade como um treinamento de NR) e com um único download,
  o certificado.

Para adicionar um terceiro tipo de painel (ex.: pós-graduação, workshop),
crie `inc/painel_<tipo>.php` seguindo o modelo dos dois existentes e acrescente
um `elseif` na escolha de painel em `index.php`.

## Comportamento

- **Código flexível na entrada.** `cf20267k4m2p`, `CF 2026 7K4M2P` e
  `CF-2026-7K4M2P` levam ao mesmo registro.
- **QR Code.** `index.php?codigo=CF-2026-7K4M2P` já abre com o resultado na
  tela, que é o formato para gravar no QR impresso no certificado.
- **Máscara no código e no CPF.** Os dois campos formatam sozinhos enquanto se
  digita — `CF-2026-7K4M2P` / `TC-2026-5M2K8Q` no código, `000.000.000-00` no
  CPF — e maiusculizam o código automaticamente. As duas máscaras usam o mesmo
  motor genérico em `assets/mascara.js` (`criarMascara()`), corta o que passar
  do tamanho, e devolve o cursor pela contagem de caracteres válidos, então
  editar no meio do valor não joga o cursor para o fim. Sem JavaScript a página
  continua funcionando: o servidor normaliza os dois campos antes de consultar
  (`normalizar_codigo()`, `somente_digitos()`).
- **CPF opcional.** Se informado, precisa bater com o titular; a comparação usa
  `hash_equals` para não vazar acerto parcial. O CPF nunca aparece inteiro na
  tela nem trafega pela URL.
- **Vencimento calculado na hora.** A base guarda apenas `situacao` (ativo ou
  cancelado) e a data de validade; "vencido" é derivado da data atual, então
  nenhum registro precisa ser atualizado quando o prazo passa.
- **Limite de consultas por sessão.** Doze por minuto, com mensagem amigável no
  formulário — a primeira linha de defesa contra tentativa e erro sobre
  códigos curtos.
- **Impressão.** O botão gera um comprovante só com o cartão de resultado e o
  protocolo da consulta; cabeçalho, formulário e rodapé saem da folha.

## Proteção contra abuso automatizado

Implementada em `inc/protecao.php` e acionada logo no início de `index.php`,
antes de qualquer processamento do formulário. A cada requisição, soma pontos
por sinal de abuso e bloqueia a partir de 6:

| Sinal                                    | Pontos |
|-------------------------------------------|--------|
| Campo-armadilha (`empresa`) preenchido     | 10     |
| Limite de requisições por IP excedido      | 10     |
| Padrão de scanner no user-agent (`nmap`, `sqlmap`, `nikto`...) | 8 |
| Padrão de automação (`curl`, `python-requests`, `selenium`...) | 6 |
| Padrão de crawler/buscador (`googlebot`, `bingbot`, `ahrefsbot`, `bot`, `spider`...) | 6 |
| IP pertence a ASN de datacenter (AWS, GCP, Azure, OVH...) | 6 |
| Sem user-agent                             | 5      |
| Método HTTP `TRACE`/`CONNECT`              | 5      |
| 3 ou mais dos 5 cabeçalhos de navegador ausentes (`Accept`, `Accept-Language`, `Sec-Fetch-Site/Mode/Dest`) | 2 |

Com 6 pontos ou mais, a requisição recebe **403** (ou **429** a partir de 10,
quando o sinal é rate limit ou honeypot) e o conteúdo de `bloqueado.php` — a
mesma resposta para qualquer visitante que dispare a proteção. Abaixo de 6
pontos, a página de consulta é servida normalmente. Cada sinal novo
(crawler, ASN, automação, scanner) já vale 6 pontos sozinho — cruza o limite
sem precisar somar com outro sinal.

Detalhe de cada mecanismo:

- **Honeypot.** O formulário tem um campo `empresa` fora da tela (não
  `display:none`, que bots simples sabem detectar) — pessoas nunca o veem nem
  preenchem; formulários automáticos costumam preencher todo campo que
  encontram.
- **Limite por IP.** Independente de sessão/cookies: um arquivo por IP em
  `_secreta/estado/`, com trava (`flock`) para não perder contagem em
  requisições simultâneas. Se o disco falhar, a consulta segue liberada — um
  problema de armazenamento nunca deve travar a página inteira.
- **Padrões de user-agent.** Três listas em `inc/protecao.php`
  (`PROTECAO_PADROES_SCANNER`, `PROTECAO_PADROES_AUTOMACAO`,
  `PROTECAO_PADROES_CRAWLER`) — fáceis de editar conforme o que aparecer no
  log. A lista de crawler bloqueia buscadores (Google, Bing, Baidu...), redes
  sociais (Facebook) e ferramentas de SEO (Ahrefs, Semrush...) — a página
  mostra nome de gente de verdade, então não indexar nem deixar raspar é
  proteção de privacidade, não só anti-abuso. As entradas genéricas (`bot`,
  `crawler`, `spider`, `scanner`) só contam quando o user-agent também não
  parece um navegador de verdade (`parece_navegador_de_verdade()`), pra não
  pegar um Chrome de verdade sem querer.
- **ASN de datacenter.** `asn_de_datacenter()` consulta o ASN do IP na
  ip-api.com (gratuita, sem chave) e compara com `PROTECAO_ASNS_DATACENTER`
  (AWS, GCP, Azure, DigitalOcean, OVH, Hetzner, Vultr, Cloudflare, Linode).
  Resultado fica em cache por 24h em `_secreta/estado/asn/`, IP local/privado
  nunca é consultado, e qualquer falha na chamada (rede fora, timeout,
  resposta inesperada) simplesmente não pontua — nunca bloqueia por causa de
  um serviço de terceiro instável. **Atenção ao publicar atrás de um proxy
  (Cloudflare, por exemplo):** `ip_cliente()` precisa resolver o IP real do
  visitante, não o do proxy, senão essa checagem classifica o próprio proxy
  como datacenter e bloqueia todo mundo.
- **Log de auditoria.** Toda requisição grava uma linha em
  `_secreta/log/acesso.log` (IP, tipo, motivo, user-agent) — inclusive as que
  passaram, marcadas como `OK`.

Essa camada é deliberadamente mais simples que um serviço de fraud score de
terceiro: o objetivo é conter scraping e varredura automatizada do
formulário, não classificar quem é humano com precisão. E ela nunca decide
*o que* mostrar — só decide *se* mostra.

## Banco de dados

`inc/certificados.php` tenta o banco primeiro (`buscar_certificado_no_banco()`
em `inc/db.php`) e cai para os registros de demonstração deste arquivo quando
não há conexão — então o site funciona tanto num ambiente novo, sem banco
configurado, quanto já ligado a um MySQL real.

O banco usa as mesmas tabelas e colunas do projeto de consulta de diploma
(`dados_global` + `doc_br`, ver `_secreta/schema.sql`), e a consulta traz as
mesmas colunas que aquele projeto exibe: nome, CPF, RG, data de nascimento,
naturalidade, sexo, status do registro, curso, datas (início, conclusão,
colação, expedição), reconhecimento MEC do curso, dados da instituição emissora
e os quatro arquivos (XML, diploma, histórico, declaração) — ver
`buscar_certificado_no_banco()` em `inc/certificados.php`. O tipo do painel
(treinamento ou técnico) é decidido pelo prefixo do próprio `codigo_consulta`
gravado no banco (`TC` = técnico), igual à convenção já usada nos dados de
demonstração — nunca pelo texto digitado pelo visitante. O esquema não tem
coluna de validade, então "válido até" só aparece nos registros de
demonstração de treinamento; vindo do banco, o campo fica em branco — ver
`mapear_linha_dados_global()` em `inc/certificados.php`.

As credenciais ficam em `_secreta/db.php`, fora do alcance da URL
(`_secreta/.htaccess` nega tudo) e fora de qualquer repositório git — adicione
`_secreta/db.php` ao `.gitignore` assim que este projeto virar um repositório:

```php
<?php
return [
    'host'    => 'localhost',
    'port'    => 3306,
    'dbname'  => 'cruzeiroforte',
    'user'    => 'root',
    'pass'    => '',
    'charset' => 'utf8mb4',
];
```

`_secreta/schema.sql` é só referência das tabelas — o código não cria nem
altera nada sozinho; quem cria/mantém `dados_global` e `doc_br` é o banco já
existente. Em produção, se `_secreta/db.php` já existir no servidor com as
credenciais reais, não o sobrescreva ao publicar.

A partir de credenciais configuradas, `index.php` passa a ler do banco
automaticamente — teste trocando um valor direto no MySQL e confirmando que
ele aparece na página, sem precisar mexer em nenhum arquivo PHP.

Ao gerar códigos novos, use caracteres aleatórios e evite os ambíguos (0/O,
1/I) — a página já orienta o usuário sobre essa troca, mas o melhor é não
produzir o problema.

## Antes de publicar

- Servir por HTTPS, já que a consulta aceita CPF.
- Trocar as credenciais de `_secreta/db.php` pelas da VPS e confirmar que a
  pasta `_secreta/` está mesmo bloqueada no servidor de produção (teste
  `curl -I https://seu-dominio/_secreta/db.php` — precisa vir 403).
- Ajustar os limiares de `inc/protecao.php` se o volume real de acessos for
  muito diferente do esperado.
- Ajustar o texto do rodapé, que hoje avisa tratar-se de ambiente de
  demonstração com dados fictícios.
