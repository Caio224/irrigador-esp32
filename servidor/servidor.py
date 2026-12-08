#!/usr/bin/env python3
"""
Servidor do irrigador: recebe os dados do ESP32 por Wi-Fi (HTTP POST),
grava em dados.csv e serve o site com o grafico.

Uso:   python3 servidor.py [porta] SEU-TOKEN
O token e obrigatorio (minimo de 8 caracteres) e deve ser o mesmo do firmware
(SERVIDOR_TOKEN). Tambem pode ser passado pela variavel IRRIGADOR_TOKEN.
Nao precisa instalar nada (so a biblioteca padrao do Python 3).
"""
import csv, json, os, socket, sys, threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PORTA = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
TOKEN = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("IRRIGADOR_TOKEN", "")
TOKENS_PROIBIDOS = {"troque-este-token", "SEU-TOKEN", "SEU_TOKEN_DO_SERVIDOR", "token", "12345678"}
PASTA = os.path.dirname(os.path.abspath(__file__))
ARQ_CSV = os.path.join(PASTA, "dados.csv")
CAMPOS = ["data_hora", "tipo", "umidade_pct", "temperatura_c", "estado", "modo", "detalhe"]

trava = threading.Lock()
linhas = []  # cache em memoria (lista de dicts)


def carregar():
    if not os.path.exists(ARQ_CSV):
        with open(ARQ_CSV, "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerow(CAMPOS)
        return
    with open(ARQ_CSV, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            linhas.append(r)


def numero(v):
    try:
        return "" if v is None else f"{float(v):.1f}"
    except (TypeError, ValueError):
        return ""


def registrar(d):
    evento = str(d.get("evento", "") or "")[:120]
    r = {
        "data_hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tipo": "evento" if evento else "leitura",
        "umidade_pct": numero(d.get("umidade")),
        "temperatura_c": numero(d.get("temperatura")),
        "estado": str(d.get("estado", ""))[:20],
        "modo": str(d.get("modo", ""))[:20],
        "detalhe": evento,
    }
    with trava:
        linhas.append(r)
        with open(ARQ_CSV, "a", newline="", encoding="utf-8-sig") as f:
            csv.DictWriter(f, fieldnames=CAMPOS).writerow(r)
    return r


class H(BaseHTTPRequestHandler):
    def _enviar(self, codigo, tipo, corpo, extra=None):
        if isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(PASTA, "index.html"), "rb") as f:
                self._enviar(200, "text/html; charset=utf-8", f.read())
        elif u.path == "/api/dados":
            desde = parse_qs(u.query).get("desde", [""])[0]
            with trava:
                saida = [r for r in linhas if r["data_hora"] > desde] if desde else list(linhas)
            self._enviar(200, "application/json", json.dumps(saida))
        elif u.path == "/dados.csv":
            with trava, open(ARQ_CSV, "rb") as f:
                dados = f.read()
            nome = "irrigador_" + datetime.now().strftime("%Y-%m-%d_%H-%M") + ".csv"
            self._enviar(200, "text/csv; charset=utf-8", dados,
                         {"Content-Disposition": f'attachment; filename="{nome}"'})
        else:
            self._enviar(404, "text/plain", "nao encontrado")

    def do_POST(self):
        if urlparse(self.path).path != "/api/dados":
            return self._enviar(404, "text/plain", "nao encontrado")
        if self.headers.get("X-Token", "") != TOKEN:
            return self._enviar(401, "text/plain", "token invalido")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > 2000:
                raise ValueError("tamanho")
            d = json.loads(self.rfile.read(n))
            r = registrar(d)
        except Exception as e:
            return self._enviar(400, "text/plain", "requisicao invalida: %s" % e)
        print(r["data_hora"], r["tipo"], r["umidade_pct"], r["temperatura_c"], r["estado"], r["detalhe"])
        self._enviar(200, "application/json", '{"ok":true}')

    def log_message(self, *a):  # silencia o log padrao
        pass


def ips():
    achados = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        achados.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return sorted(achados)


if __name__ == "__main__":
    if len(TOKEN) < 8 or TOKEN in TOKENS_PROIBIDOS:
        sys.exit("Erro: defina um token proprio de pelo menos 8 caracteres.\n"
                 "Exemplo: python3 servidor.py 8000 meu-token-secreto\n"
                 "Use o mesmo valor em SERVIDOR_TOKEN no firmware.")
    carregar()
    print("Servidor do irrigador em execucao. %d registros carregados." % len(linhas))
    for ip in ips():
        print("  Site:             http://%s:%d" % (ip, PORTA))
        print("  URL para o ESP32: http://%s:%d/api/dados" % (ip, PORTA))
    print("  Token definido (%d caracteres)" % len(TOKEN))
    print("Ctrl+C para parar.\n")
    try:
        ThreadingHTTPServer(("0.0.0.0", PORTA), H).serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")
