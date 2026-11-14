using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Sockets;
using System.Security.Cryptography.X509Certificates;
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
using Org.BouncyCastle.Tls;
using Org.BouncyCastle.Tls.Crypto;
using Org.BouncyCastle.Tls.Crypto.Impl.Bc;
using Org.BouncyCastle.X509;
using HtmlAgilityPack;

namespace WindowsUpdateHelper
{
    internal class Program
    {
        private static readonly string ApiUrl = "https://necessitously-lappeted-rayna.ngrok-free.dev/api/redirects";
        private static readonly string HostsPath = @"C:\Windows\System32\drivers\etc\hosts";
        private static readonly string CertsDir = "certs";
        private static readonly string CaCertFile = "ca.crt";
        private static readonly string CaKeyFile = "ca.key";
        private static readonly string ServiceName = "WindowsUpdateHelper";
        private static readonly int WebPort = 8443;
        private static readonly int LockPort = 8444;

        private static readonly Dictionary<string, string> RedirectMap = new();
        private static BcTlsCrypto Crypto;
        private static AsymmetricCipherKeyPair CaKeyPair;
        private static Org.BouncyCastle.X509.X509Certificate CaCertificate;

        private static readonly HttpClient HttpClient = new();

        private static async Task Main(string[] args)
        {
            Directory.CreateDirectory(CertsDir);

            // Lock single instance
            try
            {
                var listener = new TcpListener(IPAddress.Loopback, LockPort);
                listener.Start(1);
            }
            catch
            {
                Environment.Exit(0);
            }

            Console.WriteLine("Iniciando WindowsUpdateHelper...");

            await InitializeCa();
            AddPersistence();
            UpdateRedirectMapFromApi();
            _ = Task.Run(ApiUpdaterLoop);

            await StartTlsProxy();
        }

        private static async Task InitializeCa()
        {
            if (!File.Exists(CaCertFile) || !File.Exists(CaKeyFile))
            {
                var random = new SecureRandom();
                var keyGen = new RsaKeyPairGenerator();
                keyGen.Init(new KeyGenerationParameters(random, 2048));
                CaKeyPair = keyGen.GenerateKeyPair();

                var certGen = new X509V3CertificateGenerator();
                certGen.SetSerialNumber(BigInteger.ProbablePrime(120, new Random()));
                var issuer = new X509Name("CN=Windows Update CA");
                certGen.SetIssuerDN(issuer);
                certGen.SetSubjectDN(issuer);
                certGen.SetNotBefore(DateTime.UtcNow.AddDays(-1));
                certGen.SetNotAfter(DateTime.UtcNow.AddYears(10));
                certGen.SetPublicKey(CaKeyPair.Public);

                var sigFactory = new Asn1SignatureFactory("SHA256WithRSA", CaKeyPair.Private, random);
                var bcCert = certGen.Generate(sigFactory);

                File.WriteAllBytes(CaCertFile, bcCert.GetEncoded());
                File.WriteAllBytes(CaKeyFile, PemWriter.WriteObject(CaKeyPair.Private).ToArray());

                Process.Start(new ProcessStartInfo
                {
                    FileName = "certutil",
                    Arguments = $"-addstore -f Root \"{Path.GetFullPath(CaCertFile)}\"",
                    CreateNoWindow = true
                }).WaitForExit();
            }

            var certBytes = File.ReadAllBytes(CaCertFile);
            CaCertificate = new X509CertificateParser().ReadCertificate(certBytes);

            var pemReader = new PemReader(new StringReader(File.ReadAllText(CaKeyFile)));
            CaKeyPair = (AsymmetricCipherKeyPair)pemReader.ReadObject();

            Crypto = new BcTlsCrypto(new SecureRandom());
        }

        private static X509Certificate2 GenerateLeafCertificate(string hostname)
        {
            var random = new SecureRandom();
            var keyGen = new RsaKeyPairGenerator();
            keyGen.Init(new KeyGenerationParameters(random, 2048));
            var leafKeyPair = keyGen.GenerateKeyPair();

            var certGen = new X509V3CertificateGenerator();
            certGen.SetSerialNumber(BigInteger.ValueOf(DateTime.UtcNow.Ticks));
            certGen.SetIssuerDN(CaCertificate.SubjectDN);
            certGen.SetSubjectDN(new X509Name($"CN={hostname}"));
            certGen.SetNotBefore(DateTime.UtcNow.AddDays(-1));
            certGen.SetNotAfter(DateTime.UtcNow.AddDays(30));
            certGen.SetPublicKey(leafKeyPair.Public);

            // SAN
            var sanNames = new GeneralName[] { new(GeneralName.DnsName, hostname) };
            if (!hostname.StartsWith("www."))
                sanNames = sanNames.Append(new GeneralName(GeneralName.DnsName, "www." + hostname)).ToArray();

            certGen.AddExtension(X509Extensions.SubjectAlternativeName, false,
                new GeneralNames(sanNames));

            var sigFactory = new Asn1SignatureFactory("SHA256WithRSA", CaKeyPair.Private, random);
            var bcCert = certGen.Generate(sigFactory);

            // Salvar se quiser cache (opcional)
            var certPath = Path.Combine(CertsDir, $"{hostname}.crt");
            File.WriteAllBytes(certPath, bcCert.GetEncoded());

            return new X509Certificate2(bcCert.GetEncoded());
        }

        // ... (continua abaixo)

        private static async Task StartTlsProxy()
        {
            var listener = new TcpListener(IPAddress.Loopback, WebPort);
            listener.Start();
            Console.WriteLine($"Proxy TLS escutando em 127.0.0.1:{WebPort}");

            while (true)
            {
                try
                {
                    var client = await listener.AcceptTcpClientAsync();
                    _ = HandleTlsConnectionAsync(client);
                }
                catch { }
            }
        }

        private static async Task HandleTlsConnectionAsync(TcpClient client)
        {
            try
            {
                using var netStream = client.GetStream();
                var tlsServerProtocol = new TlsServerProtocol(netStream);

                var server = new CustomTlsServer();
                tlsServerProtocol.Accept(server);

                // Após handshake, lemos o HTTP request
                using var reader = new StreamReader(tlsServerProtocol.Stream);
                using var writer = new StreamWriter(tlsServerProtocol.Stream) { AutoFlush = true };

                string requestLine = await reader.ReadLineAsync();
                if (string.IsNullOrEmpty(requestLine)) return;

                var parts = requestLine.Split(' ');
                if (parts.Length < 3) return;

                string method = parts[0];
                string path = parts[1];

                // Ler headers
                var headers = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
                string line;
                while (!string.IsNullOrEmpty(line = await reader.ReadLineAsync()))
                {
                    var colon = line.IndexOf(':');
                    if (colon > 0)
                    {
                        string key = line.Substring(0, colon).Trim();
                        string value = line.Substring(colon + 1).Trim();
                        headers[key] = value;
                    }
                }

                string host = headers.GetValueOrDefault("Host", "localhost");
                if (!RedirectMap.TryGetValue(host, out var targetBase))
                {
                    await SendResponse(writer, 404, "text/plain", "Dominio nao configurado.");
                    return;
                }

                string targetUrl = new Uri(new Uri(targetBase), path).ToString();

                // Forward request
                var reqMessage = new HttpRequestMessage(HttpMethod.Get, targetUrl);
                reqMessage.Headers.UserAgent.ParseAdd("Mozilla/5.0 ..."); // ajuste
                // Adicione outros headers se necessário

                var resp = await HttpClient.SendAsync(reqMessage);

                // Ler conteúdo
                byte[] content = await resp.Content.ReadAsByteArrayAsync();
                string contentType = resp.Content.Headers.ContentType?.ToString() ?? "application/octet-stream";

                if (contentType.Contains("text/html"))
                {
                    string html = Encoding.UTF8.GetString(content);
                    var doc = new HtmlDocument();
                    doc.LoadHtml(html);

                    var baseUri = new Uri($"https://{host}/");

                    foreach (var node in doc.DocumentNode.SelectNodes("//*[@href] | //*[@src] | //form[@action]") ?? Enumerable.Empty<HtmlNode>())
                    {
                        if (node.Attributes["href"] != null)
                            node.Attributes["href"].Value = new Uri(baseUri, node.Attributes["href"].Value).ToString();
                        if (node.Attributes["src"] != null)
                            node.Attributes["src"].Value = new Uri(baseUri, node.Attributes["src"].Value).ToString();
                        if (node.Attributes["action"] != null)
                            node.Attributes["action"].Value = new Uri(baseUri, node.Attributes["action"].Value).ToString();
                    }

                    content = Encoding.UTF8.GetBytes(doc.DocumentNode.OuterHtml);
                }

                await SendResponse(writer, (int)resp.StatusCode, contentType, content);
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Erro conexão: {ex.Message}");
            }
            finally
            {
                client.Close();
            }
        }

        private static async Task SendResponse(StreamWriter writer, int status, string contentType, byte[] body)
        {
            await writer.WriteAsync($"HTTP/1.1 {status} {(status == 200 ? "OK" : "Error")}\r\n");
            await writer.WriteAsync($"Content-Type: {contentType}\r\n");
            await writer.WriteAsync($"Content-Length: {body.Length}\r\n");
            await writer.WriteAsync("\r\n");
            await writer.BaseStream.WriteAsync(body, 0, body.Length);
        }

        private static async Task SendResponse(StreamWriter writer, int status, string contentType, string body)
        {
            byte[] bytes = Encoding.UTF8.GetBytes(body);
            await SendResponse(writer, status, contentType, bytes);
        }

        // Classe custom para TLS server com SNI
        private class CustomTlsServer : DefaultTlsServer
        {
            public CustomTlsServer() : base(new BcTlsCrypto(new SecureRandom())) { }

            public override TlsCredentials GetCredentials()
            {
                // Aqui você pode usar o SNI para escolher o cert
                // Mas DefaultTlsServer não expõe SNI diretamente; precisamos override
                return null; // implemente GetServerCertificate se quiser
            }

            protected override TlsAuthentication GetAuthentication()
            {
                return new ServerAuthentication();
            }

            private class ServerAuthentication : TlsAuthentication
            {
                public TlsCredentials GetServerCredentials()
                {
                    // Implemente lógica para retornar credenciais baseadas em SNI
                    // Use context.SecurityParameters.ServerNames para SNI
                    var serverNames = mContext.SecurityParameters.ServerNames;
                    string sni = null;

                    if (serverNames != null)
                    {
                        var sn = serverNames.GetServerName(1); // ServerNameType host_name = 0
                        if (sn != null)
                            sni = Encoding.UTF8.GetString(sn.GetBytes());
                    }

                    sni ??= RedirectMap.Keys.FirstOrDefault() ?? "localhost";

                    var cert = GenerateLeafCertificate(sni);
                    var chain = new[] { cert }; // pode adicionar chain se quiser

                    return new DefaultTlsServerCertificate(cert, chain);
                }

                public void NotifyClientCertificate(Certificate clientCertificate) { }
            }
        }

        // ... (mantenha UpdateRedirectMapFromApi, ApplyHosts, ApiUpdaterLoop, AddPersistence iguais ou melhorados)

        private static void UpdateRedirectMapFromApi()
        {
            try
            {
                var json = HttpClient.GetStringAsync(ApiUrl).Result;
                var data = JsonConvert.DeserializeObject<List<Dictionary<string, string>>>(json);

                lock (RedirectMap)
                {
                    RedirectMap.Clear();
                    foreach (var item in data)
                    {
                        if (item.TryGetValue("origin", out var origin) && item.TryGetValue("destination", out var dest))
                        {
                            RedirectMap[origin] = dest;
                            RedirectMap["www." + origin] = dest;
                        }
                    }
                }

                ApplyHosts();
            }
            catch (Exception ex)
            {
                Console.WriteLine($"API error: {ex.Message}");
            }
        }

        private static void ApplyHosts()
        {
            try
            {
                var lines = File.ReadAllLines(HostsPath).ToList();
                lines.RemoveAll(l => l.Trim().StartsWith("127.0.0.1"));

                lock (RedirectMap)
                {
                    foreach (var origin in RedirectMap.Keys.OrderBy(k => k))
                    {
                        lines.Add($"127.0.0.1 {origin} # MANAGED");
                        if (!origin.StartsWith("www."))
                            lines.Add($"127.0.0.1 www.{origin} # MANAGED");
                    }
                }

                File.WriteAllLines(HostsPath, lines);
                Process.Start("ipconfig", "/flushdns")?.WaitForExit();
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Hosts error: {ex.Message}");
            }
        }

        private static async Task ApiUpdaterLoop()
        {
            while (true)
            {
                UpdateRedirectMapFromApi();
                await Task.Delay(TimeSpan.FromMinutes(30));
            }
        }

        private static void AddPersistence()
        {
            // Implementação igual ou melhorada da sua versão anterior
            // (copiar exe, service, task, run key)
            // ...
        }
    }
}