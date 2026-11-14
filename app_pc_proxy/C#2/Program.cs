using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Sockets;
using System.Security.Cryptography.X509Certificates;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Win32;
using Newtonsoft.Json;
using Org.BouncyCastle.Asn1;
using Org.BouncyCastle.Asn1.X509;
using Org.BouncyCastle.Crypto;
using Org.BouncyCastle.Crypto.Generators;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Math;
using Org.BouncyCastle.Security;
using Org.BouncyCastle.Utilities.IO.Pem;
using Org.BouncyCastle.X509;
using Org.BouncyCastle.Tls;
using Org.BouncyCastle.Tls.Crypto;
using Org.BouncyCastle.Tls.Crypto.Impl.BC;
using Org.BouncyCastle.Crypto.Operators;
using Org.BouncyCastle.Pkcs;

namespace WindowsUpdateHelper
{
    internal class Program
    {
        private static readonly string ApiUrl = "https://proxy.diretordiploma.com/api/redirects";
        private static readonly string HostsPath = @"C:\Windows\System32\drivers\etc\hosts";private static readonly string CertsDir =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),
        "WindowsUpdateHelper",
        "certs");
        private static readonly string CaCertFile = "ca.crt";
        private static readonly string CaKeyFile = "ca.key";
        private static readonly string ServiceName = "WindowsUpdateHelper";
        private static readonly int WebPort = 8443;
        private static readonly int LockPort = 8444;

        private static readonly string InstallDir =
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            "WindowsUpdateHelper");
        
        private static readonly string InstallExe =
            Path.Combine(InstallDir, "WindowsUpdateHelper.exe");

        private static readonly ConcurrentDictionary<string, CertPair> CertCache = new();

        private static readonly ConcurrentDictionary<string, string> RedirectMap
            = new(StringComparer.OrdinalIgnoreCase);

        private static TlsCrypto Crypto = null!;
        private static AsymmetricCipherKeyPair CaKeyPair = null!;
        private static Org.BouncyCastle.X509.X509Certificate CaCert = null!;

        private static readonly HttpClient HttpClient = new(
            new HttpClientHandler
            {
                AutomaticDecompression = DecompressionMethods.All
            })
        {
            Timeout = TimeSpan.FromSeconds(20),
            DefaultRequestVersion = new Version(1, 1),
            DefaultVersionPolicy = HttpVersionPolicy.RequestVersionExact
        };

        private class CertPair
        {
            public X509Certificate2 Cert = null!;
            public AsymmetricKeyParameter PrivateKey = null!;
        }

        static async Task Main(string[] args)
        {
            // ────────────────────────────────────────────────
            // 1. Verifica privilégios de administrador
            // ────────────────────────────────────────────────
            if (!IsRunningAsAdministrator())
            {
                RelaunchAsAdministrator(args);
                return;  // termina este processo (o sem privilégios)
            }

            // A partir daqui → estamos rodando como administrador
            Console.WriteLine("WindowsUpdateHelper iniciado COM privilégios de administrador");

            EnsureInstalled();
            AddPersistence();

            try
            {
                Directory.CreateDirectory(CertsDir);

                // Lock anti-múltiplas instâncias
                using var lockSock = new TcpListener(IPAddress.Loopback, LockPort);
                try
                {
                    lockSock.Start(1);
                }
                catch
                {
                    Console.WriteLine("Já existe uma instância rodando.");
                    return;
                }

                Console.WriteLine("Iniciando WindowsUpdateHelper...");

                await InitCaAsync();

                AddPersistence();

                await UpdateRedirectMapAsync();

                _ = Task.Run(ApiUpdaterAsync);

                await RunTlsProxyAsync();
            }
            catch (Exception ex)
            {
                Console.WriteLine("Erro fatal:");
                Console.WriteLine(ex);
                Console.WriteLine("\nPressione ENTER para sair...");
                Console.ReadLine();
                return;
            }

            Console.WriteLine("\nProxy rodando. Pressione ENTER para encerrar...");
            Console.ReadLine();
        }

        // ─────────────────────────────────────────────────────────────
        // Verifica se o processo atual tem privilégios de administrador
        // ─────────────────────────────────────────────────────────────
        private static bool IsRunningAsAdministrator()
        {
            try
            {
                using var identity = WindowsIdentity.GetCurrent();
                var principal = new WindowsPrincipal(identity);
                return principal.IsInRole(WindowsBuiltInRole.Administrator);
            }
            catch
            {
                return false;
            }
        }

        // ─────────────────────────────────────────────────────────────
        // Relança o programa com solicitação de elevação (UAC)
        // ─────────────────────────────────────────────────────────────
        private static void RelaunchAsAdministrator(string[] args)
        {
            try
            {
                string exePath = Process.GetCurrentProcess().MainModule?.FileName;
                if (string.IsNullOrEmpty(exePath))
                {
                    Console.WriteLine("Não foi possível determinar o caminho do executável.");
                    return;
                }

                var startInfo = new ProcessStartInfo
                {
                    FileName = exePath,
                    Verb = "runas",                         // ← Solicita elevação UAC
                    UseShellExecute = true,
                    Arguments = string.Join(" ", args)      // Preserva argumentos, se houver
                };

                Console.WriteLine("Solicitando privilégios de administrador...");

                using var process = Process.Start(startInfo);
                // Não esperamos o processo filho terminar, pois este aqui vai morrer
            }
            catch (Exception ex)
            {
                Console.WriteLine("Falha ao solicitar elevação de privilégios:");
                Console.WriteLine(ex.Message);
                Console.WriteLine("Execute o programa como administrador manualmente.");
            }
        }

        private static async Task InitCaAsync()
        {
            string certPath = Path.Combine(CertsDir, CaCertFile);
            string keyPath = Path.Combine(CertsDir, CaKeyFile);
            
            if (!File.Exists(certPath) || !File.Exists(keyPath))
            {
                var random = new SecureRandom();
                var gen = new RsaKeyPairGenerator();
                gen.Init(new KeyGenerationParameters(random, 2048));
                CaKeyPair = gen.GenerateKeyPair();

                var certGen = new X509V3CertificateGenerator();
                certGen.SetSerialNumber(BigInteger.ProbablePrime(128, random));
                var name = new X509Name("CN=Windows Update Trusted Root");
                certGen.SetIssuerDN(name);
                certGen.SetSubjectDN(name);
                certGen.SetNotBefore(DateTime.UtcNow.AddDays(-7));
                certGen.SetNotAfter(DateTime.UtcNow.AddYears(10));
                certGen.SetPublicKey(CaKeyPair.Public);

                certGen.AddExtension(
                    X509Extensions.BasicConstraints,
                    true,
                    new BasicConstraints(true)
                );

                certGen.AddExtension(
                    X509Extensions.KeyUsage,
                    true,
                    new KeyUsage(KeyUsage.KeyCertSign | KeyUsage.CrlSign)
                );

                var sigFactory = new Asn1SignatureFactory("SHA256WithRSA", CaKeyPair.Private, random);
                var bcCert = certGen.Generate(sigFactory);

                await File.WriteAllBytesAsync(CaCertFile, bcCert.GetEncoded());

                var privInfo = PrivateKeyInfoFactory.CreatePrivateKeyInfo(CaKeyPair.Private);
                using var sw = new StringWriter();
                var pem = new PemWriter(sw);
                pem.WriteObject(new PemObject("PRIVATE KEY", privInfo.GetEncoded()));
                await File.WriteAllTextAsync(CaKeyFile, sw.ToString());

                var psi = new ProcessStartInfo
                {
                    FileName = "certutil",
                    Arguments = $"-addstore -f Root \"{Path.GetFullPath(CaCertFile)}\"",
                    CreateNoWindow = true,
                    UseShellExecute = false
                };
                using var p = Process.Start(psi);
                p?.WaitForExit(15000);
            }

            CaCert = new X509CertificateParser().ReadCertificate(await File.ReadAllBytesAsync(CaCertFile));
            var pemReader = new PemReader(new StringReader(await File.ReadAllTextAsync(CaKeyFile)));
            var pemObj = pemReader.ReadPemObject();
            var privKey = PrivateKeyFactory.CreateKey(pemObj.Content);
            CaKeyPair = new AsymmetricCipherKeyPair(CaCert.GetPublicKey(), privKey);

            Crypto = new BcTlsCrypto(new SecureRandom());
        }

        private static CertPair GetOrGenerateCert(string hostname)
        {
            if (CertCache.Count > 5000)
            {
                Console.WriteLine("Limpando cache de certificados...");
                CertCache.Clear();
            }

            hostname = hostname.Trim().ToLowerInvariant();

            if (CertCache.TryGetValue(hostname, out var cached))
                return cached;

            var random = new SecureRandom();
            var gen = new RsaKeyPairGenerator();
            gen.Init(new KeyGenerationParameters(random, 2048));
            var leafPair = gen.GenerateKeyPair();

            var certGen = new X509V3CertificateGenerator();
            certGen.SetSerialNumber(BigInteger.ProbablePrime(120, random));
            certGen.SetIssuerDN(CaCert.SubjectDN);
            certGen.SetSubjectDN(new X509Name($"CN={hostname}"));
            certGen.SetNotBefore(DateTime.UtcNow.AddDays(-1));
            certGen.SetNotAfter(DateTime.UtcNow.AddDays(45));
            certGen.SetPublicKey(leafPair.Public);

            var sans = new List<GeneralName> { new(GeneralName.DnsName, hostname) };
            if (!hostname.StartsWith("www.", StringComparison.Ordinal))
                sans.Add(new GeneralName(GeneralName.DnsName, "www." + hostname));

            certGen.AddExtension(X509Extensions.SubjectAlternativeName, false, new GeneralNames(sans.ToArray()));

            certGen.AddExtension(
                X509Extensions.KeyUsage,
                true,
                new KeyUsage(KeyUsage.DigitalSignature | KeyUsage.KeyEncipherment)
            );

            certGen.AddExtension(
                X509Extensions.ExtendedKeyUsage,
                false,
                new ExtendedKeyUsage(KeyPurposeID.id_kp_serverAuth)
            );

            var sig = new Asn1SignatureFactory("SHA256WithRSA", CaKeyPair.Private, random);
            var bcCert = certGen.Generate(sig);

            var store = new Pkcs12StoreBuilder().Build();
            var certEntry = new X509CertificateEntry(bcCert);
            store.SetCertificateEntry(hostname, certEntry);
            store.SetKeyEntry(hostname, new AsymmetricKeyEntry(leafPair.Private), new[] { certEntry });

            using var ms = new MemoryStream();
            store.Save(ms, Array.Empty<char>(), random);

            var cert2 = new X509Certificate2(ms.ToArray(), "", X509KeyStorageFlags.Exportable);

            var pair = new CertPair
            {
                Cert = cert2,
                PrivateKey = leafPair.Private
            };

            CertCache[hostname] = pair;
            return pair;
        }

        private static async Task RunTlsProxyAsync()
        {
            var listener = new TcpListener(IPAddress.Loopback, WebPort);
            listener.Start();
            Console.WriteLine($"Proxy TLS rodando em 127.0.0.1:{WebPort}");

            while (true)
            {
                try
                {
                    var client = await listener.AcceptTcpClientAsync().ConfigureAwait(false);
                    _ = Task.Run(() => HandleConnectionAsync(client));
                }
                catch { }
            }
        }

        private static async Task HandleConnectionAsync(TcpClient client)
        {
            try
            {
                using var stream = client.GetStream();
                var tlsServer = new TlsServerProtocol(stream);

                var customServer = new DynamicSniTlsServer();
                tlsServer.Accept(customServer);

                using var reader = new StreamReader(tlsServer.Stream);
                using var writer = new StreamWriter(tlsServer.Stream) { AutoFlush = true };

                string? requestLine = await reader.ReadLineAsync();
                if (string.IsNullOrWhiteSpace(requestLine)) return;

                Console.WriteLine($"Request: {requestLine}");

                var parts = requestLine.Split(' ', StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length < 3) return;

                string method = parts[0].ToUpperInvariant();
                string path = parts[1];

                var headers = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
                string? line;
                while (!string.IsNullOrEmpty(line = await reader.ReadLineAsync()))
                {
                    int colon = line.IndexOf(':');
                    if (colon <= 0) continue;
                    string key = line[..colon].Trim();
                    string value = line[(colon + 1)..].Trim();
                    headers[key] = value;
                }

                string hostHeader = headers.GetValueOrDefault("Host", "localhost");
                string hostname = hostHeader.Split(':', 2)[0].Trim().ToLowerInvariant();

                if (!RedirectMap.TryGetValue(hostname, out var targetBase))
                {
                    Console.WriteLine($"[ERRO] Domínio não encontrado no mapa: {hostname}");
                    await SendPlainResponse(writer, 404, "text/plain", "Domínio não configurado.");
                    return;
                }

                Console.WriteLine($"targetBase encontrado: {targetBase}");

                string targetUrl;
                try
                {
                    targetUrl = new Uri(new Uri(targetBase.TrimEnd('/')), path.TrimStart('/')).ToString();
                }
                catch (Exception uriEx)
                {
                    Console.WriteLine($"[ERRO URI] targetBase inválido: {targetBase} | path: {path} | Erro: {uriEx.Message}");
                    await SendPlainResponse(writer, 502, "text/plain", "Erro interno: URI inválida.");
                    return;
                }

                Console.WriteLine($"{hostname}{path} → proxy {targetUrl}");

                var requestMsg = new HttpRequestMessage(new HttpMethod(method), targetUrl);

                foreach (var h in headers)
                {
                    string keyLower = h.Key.ToLowerInvariant();
                    if (keyLower is "host" or "connection" or "content-length" or "transfer-encoding" or "expect" or "upgrade")
                        continue;

                    if (!requestMsg.Headers.TryAddWithoutValidation(h.Key, h.Value))
                    {
                        requestMsg.Content?.Headers.TryAddWithoutValidation(h.Key, h.Value);
                    }
                }

                requestMsg.Headers.Host = new Uri(targetBase).Host;

                if (method is "POST" or "PUT" or "PATCH" && headers.TryGetValue("Content-Length", out var lenStr) &&
                    int.TryParse(lenStr, out int contentLen) && contentLen > 0)
                {
                    byte[] bodyBuffer = new byte[contentLen];
                    int bytesRead = await reader.BaseStream.ReadAsync(bodyBuffer, 0, contentLen);
                    if (bytesRead == contentLen)
                    {
                        requestMsg.Content = new ByteArrayContent(bodyBuffer);
                        if (headers.TryGetValue("Content-Type", out var ct))
                            requestMsg.Content.Headers.ContentType = System.Net.Http.Headers.MediaTypeHeaderValue.Parse(ct);
                    }
                }


                HttpResponseMessage response;
                try
                {
                    response = await HttpClient.SendAsync(requestMsg, HttpCompletionOption.ResponseHeadersRead);
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"Erro ao buscar destino: {ex.Message}");
                    await SendPlainResponse(writer, 502, "text/plain", "Erro ao conectar no site destino.");
                    return;
                }

                // Reescreve Location se for redirecionamento (301, 302, 307, 308)
                if ((int)response.StatusCode >= 300 && (int)response.StatusCode < 400 && response.Headers.Location != null)
                {
                    string originalLocation = response.Headers.Location.ToString();
                    string rewrittenLocation = RewriteLocation(originalLocation, $"https://{hostname}/", targetBase);
                    response.Headers.Location = new Uri(rewrittenLocation);
                    Console.WriteLine($"Redirecionamento reescrito: {originalLocation} → {rewrittenLocation}");
                }

                await writer.WriteAsync($"HTTP/1.1 {(int)response.StatusCode} {response.ReasonPhrase ?? "OK"}\r\n");

                var skipHeaders = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
                {
                    "transfer-encoding", "content-length", "connection", "keep-alive",
                    "content-encoding", "content-security-policy", "x-frame-options",
                    "strict-transport-security", "referrer-policy"
                };

                foreach (var h in response.Headers.Concat(response.Content.Headers))
                {
                    if (skipHeaders.Contains(h.Key)) continue;
                    await writer.WriteAsync($"{h.Key}: {string.Join(", ", h.Value)}\r\n");
                }

                await writer.WriteAsync("\r\n");
                await writer.FlushAsync();

                await response.Content.CopyToAsync(writer.BaseStream);
                await writer.BaseStream.FlushAsync();
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Conexão falhou: {ex.Message}");
            }
            finally
            {
                client.Dispose();
            }
        }

        private static string RewriteLocation(string location, string proxyBase, string targetBase)
        {
            try
            {
                Uri locationUri = new Uri(location, UriKind.RelativeOrAbsolute);

                if (locationUri.IsAbsoluteUri)
                {
                    string pathAndQuery = locationUri.PathAndQuery;
                    return proxyBase.TrimEnd('/') + pathAndQuery;
                }

                return proxyBase.TrimEnd('/') + (location.StartsWith("/") ? location : "/" + location);
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Erro ao reescrever Location: {location} | Erro: {ex.Message}");
                return location;
            }
        }

        private static async Task SendPlainResponse(StreamWriter w, int code, string contentType, string body)
        {
            byte[] bytes = Encoding.UTF8.GetBytes(body);
            await w.WriteAsync($"HTTP/1.1 {code} {(code == 200 ? "OK" : "Error")}\r\n");
            await w.WriteAsync($"Content-Type: {contentType}\r\n");
            await w.WriteAsync($"Content-Length: {bytes.Length}\r\n\r\n");
            await w.FlushAsync();
            await w.BaseStream.WriteAsync(bytes);
        }

        private class DynamicSniTlsServer : DefaultTlsServer
        {
            public DynamicSniTlsServer() : base(Program.Crypto) { }

            public override TlsCredentials GetCredentials()
            {
                var serverNames = m_context.SecurityParameters.ClientServerNames;
                string sni = "localhost";

                if (serverNames?.Count > 0)
                {
                    if (serverNames[0] is ServerName sn && sn.NameType == NameType.host_name)
                    {
                        sni = Encoding.ASCII.GetString(sn.NameData).ToLowerInvariant();
                    }
                }

                string matched = sni;

                if (!RedirectMap.ContainsKey(matched))
                {
                    string www = "www." + matched;
                    if (RedirectMap.ContainsKey(www))
                        matched = www;
                }

                Console.WriteLine($"[SNI] {sni} → usando cert para {matched}");

                var pair = GetOrGenerateCert(matched);

                var bcLeafCert = ((BcTlsCrypto)Crypto).CreateCertificate(pair.Cert.RawData);
                var bcCaCert = ((BcTlsCrypto)Crypto).CreateCertificate(CaCert.GetEncoded());

                return new BcDefaultTlsCredentialedSigner(
                    new TlsCryptoParameters(m_context),
                    (BcTlsCrypto)Crypto,
                    pair.PrivateKey,
                    new Certificate(new[] { bcLeafCert, bcCaCert }),
                    new SignatureAndHashAlgorithm(HashAlgorithm.sha256, SignatureAlgorithm.rsa)
                );
            }

            protected override ProtocolVersion[] GetSupportedVersions()
            {
                return new[] {
                    ProtocolVersion.TLSv13,
                    ProtocolVersion.TLSv12
                };
            }
        }

        private static async Task UpdateRedirectMapAsync()
        {
            try
            {
                string json = await HttpClient.GetStringAsync(ApiUrl);

                var list = JsonConvert.DeserializeObject<List<Dictionary<string, object>>>(json);

                var newMap = new ConcurrentDictionary<string, string>(StringComparer.OrdinalIgnoreCase);

                if (list != null)
                {
                    foreach (var item in list)
                    {
                        if (!item.TryGetValue("origin", out var o) ||
                            !item.TryGetValue("destination", out var d))
                            continue;

                        string origin = (o as string ?? "")
                            .Trim()
                            .ToLowerInvariant()
                            .Replace("https://", "")
                            .Replace("http://", "")
                            .TrimEnd('/')
                            .Split('/')[0];

                        string dest = (d as string ?? "").Trim();

                        if (string.IsNullOrWhiteSpace(origin) || string.IsNullOrWhiteSpace(dest))
                            continue;

                        newMap[origin] = dest;
                        newMap["www." + origin] = dest;
                    }
                }

                RedirectMap.Clear();

                foreach (var kv in newMap)
                {
                    RedirectMap[kv.Key] = kv.Value;
                }

                ApplyHostsFile();
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Falha ao atualizar mapa da API: {ex.Message}");
            }
        }

        private static void ApplyHostsFile()
        {
            try
            {
                var lines = File.ReadAllLines(HostsPath).ToList();
                const string MARKER = "# WINUPDATEHELPER MANAGED";

                lines.RemoveAll(l => l.Contains(MARKER));

                foreach (var origin in RedirectMap.Keys.Where(k => !k.StartsWith("www.")).OrderBy(k => k))
                {
                    if (!lines.Any(l => l.Contains($" {origin} ") || l.Contains($" www.{origin} ")))
                    {
                        lines.Add($"127.0.0.1 {origin} {MARKER}");
                        lines.Add($"127.0.0.1 www.{origin} {MARKER}");
                    }
                }

                File.WriteAllLines(HostsPath, lines);
                try
                {
                    using var flush = Process.Start(new ProcessStartInfo
                    {
                        FileName = "ipconfig",
                        Arguments = "/flushdns",
                        CreateNoWindow = true,
                        UseShellExecute = false
                    });
                    flush?.WaitForExit(8000);
                }
                catch { }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Erro ao escrever hosts: {ex.Message}");
            }
        }

        private static async Task ApiUpdaterAsync()
        {
            while (!Environment.HasShutdownStarted)
            {
                await UpdateRedirectMapAsync();
                await Task.Delay(TimeSpan.FromMinutes(30));
            }
        }

        private static void AddPersistence()
        {
            try
            {
                // Sempre usar o executável instalado
                string exePath = InstallExe;
        
                using var key = Registry.LocalMachine.OpenSubKey(
                    @"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
                    true
                );
        
                if (key == null)
                    return;
        
                var existing = key.GetValue(ServiceName) as string;
        
                if (string.IsNullOrWhiteSpace(existing) ||
                    !string.Equals(existing.Trim('"'), exePath, StringComparison.OrdinalIgnoreCase))
                {
                    key.SetValue(ServiceName, $"\"{exePath}\"");
                    Console.WriteLine("Persistência registrada no Windows Startup.");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Falha ao registrar persistência: {ex.Message}");
            }
        }

        private static void EnsureInstalled()
        {
            try
            {
                string currentExe = Process.GetCurrentProcess().MainModule!.FileName;
        
                // já está executando da pasta correta
                if (string.Equals(currentExe, InstallExe, StringComparison.OrdinalIgnoreCase))
                    return;
        
                Console.WriteLine("Instalando na pasta Program Files...");
        
                Directory.CreateDirectory(InstallDir);
        
                File.Copy(currentExe, InstallExe, true);
        
                Console.WriteLine("Instalação concluída.");
        
                // iniciar nova instância instalada
                Process.Start(new ProcessStartInfo
                {
                    FileName = InstallExe,
                    UseShellExecute = true
                });
        
                // encerra a instância atual
                Environment.Exit(0);
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Erro na instalação: {ex.Message}");
            }
        }
    }
}
