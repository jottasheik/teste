import http.server
import socketserver
import json
import urllib.request
import sqlite3
import os
import random
import datetime
from urllib.parse import urlparse, parse_qs

PORT = 8000
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")
PUBLIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")

# CONFIGURAÇÃO: Insira aqui a sua chave de API Pública ou Privada do CNJ DataJud
DATAJUD_API_KEY = "cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw=="

# Garantir que a pasta public exista
os.makedirs(PUBLIC_DIR, exist_ok=True)

# Inicializar Banco de Dados
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pulled_processes (
            id TEXT PRIMARY KEY,
            number TEXT NOT NULL,
            tribunal TEXT NOT NULL,
            class_code INTEGER,
            class_name TEXT,
            comarca_ibge TEXT,
            comarca_name TEXT,
            data_ajuizamento TEXT,
            full_json TEXT NOT NULL,
            pulled_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

# --- Banco de Dados de Apoio para Simulação ---
MOCK_CLASSES = {
    1116: "Execução Fiscal",
    81: "Busca e Apreensão em Alienação Fiduciária",
    159: "Execução de Título Extrajudicial",
    7007: "Procedimento Comum Cível",
    283: "Inquérito Policial",
    12078: "Mandado de Segurança Cível",
    436: "Cumprimento de Sentença",
    202: "Ação Penal - Procedimento Ordinário",
    1107: "Divórcio Consensual"
}

MOCK_COMARCAS = [
    {"codigoMunicipioIBGE": "3550308", "nome": "São Paulo (Capital)", "tribunal": "TJSP"},
    {"codigoMunicipioIBGE": "3509502", "nome": "Campinas", "tribunal": "TJSP"},
    {"codigoMunicipioIBGE": "3562808", "nome": "Santos", "tribunal": "TJSP"},
    {"codigoMunicipioIBGE": "3106200", "nome": "Belo Horizonte", "tribunal": "TJMG"},
    {"codigoMunicipioIBGE": "3170206", "nome": "Uberlândia", "tribunal": "TJMG"},
    {"codigoMunicipioIBGE": "3304557", "nome": "Rio de Janeiro (Capital)", "tribunal": "TJRJ"},
    {"codigoMunicipioIBGE": "3301702", "nome": "Duque de Caxias", "tribunal": "TJRJ"},
    {"codigoMunicipioIBGE": "4106902", "nome": "Curitiba", "tribunal": "TJPR"},
    {"codigoMunicipioIBGE": "4314902", "nome": "Porto Alegre", "tribunal": "TJRS"}
]

MOCK_NAMES_PF = ["Ana Silva", "Carlos Souza", "Mariana Oliveira", "João Santos", "Paula Costa", "Pedro Lima", "Julia Carvalho"]
MOCK_NAMES_PJ = ["Banco Financeiro S/A", "Comércio Varejista Ltda", "Seguradora Nacional", "Telefonia Brasil", "Industrial Paulista S/A"]
MOCK_MOVEMENTS = [
    {"codigo": 26, "nome": "Distribuição por sorteio"},
    {"codigo": 85, "nome": "Juntada de Petição de Inicial"},
    {"codigo": 93, "nome": "Conclusão para Despacho"},
    {"codigo": 11010, "nome": "Despacho Proferido - Citação/Notificação"},
    {"codigo": 11385, "nome": "Ato Ordinatório Praticado - Aguardando Resposta"},
    {"codigo": 85, "nome": "Juntada de Contestação"},
    {"codigo": 93, "nome": "Conclusão para Julgamento"},
    {"codigo": 193, "nome": "Julgado Procedente em Parte"},
    {"codigo": 132, "nome": "Trânsito em Julgado"}
]

def generate_mock_process(tribunal, class_code=None, comarca_filter=None):
    # Definir classe
    if class_code and int(class_code) in MOCK_CLASSES:
        ccode = int(class_code)
        cname = MOCK_CLASSES[ccode]
    else:
        ccode = random.choice(list(MOCK_CLASSES.keys()))
        cname = MOCK_CLASSES[ccode]
    
    # Definir comarca
    eligible_comarcas = [c for c in MOCK_COMARCAS if c["tribunal"].lower() == tribunal.lower()]
    if not eligible_comarcas:
        eligible_comarcas = [{"codigoMunicipioIBGE": "3550308", "nome": "Comarca Padrão", "tribunal": tribunal.upper()}]
        
    if comarca_filter:
        matched = []
        for c in eligible_comarcas:
            if comarca_filter.isdigit() and c["codigoMunicipioIBGE"] == comarca_filter:
                matched.append(c)
            elif not comarca_filter.isdigit() and comarca_filter.lower() in c["nome"].lower():
                matched.append(c)
        if matched:
            comarca = random.choice(matched)
        else:
            comarca = {
                "codigoMunicipioIBGE": comarca_filter if comarca_filter.isdigit() else "3550308",
                "nome": comarca_filter if not comarca_filter.isdigit() else f"Comarca {comarca_filter}",
                "tribunal": tribunal.upper()
            }
    else:
        comarca = random.choice(eligible_comarcas)
        
    # Número CNJ NNNNNNN-DD.AAAA.J.TR.OOOO
    seq = random.randint(1000, 99999)
    dig = random.randint(10, 99)
    year = random.randint(2022, 2026)
    justica = 8 # Estadual
    trib_num = 26 if tribunal.lower() == "tjsp" else (13 if tribunal.lower() == "tjmg" else (19 if tribunal.lower() == "tjrj" else 1))
    orgao = int(comarca["codigoMunicipioIBGE"][-4:]) if comarca["codigoMunicipioIBGE"].isdigit() else 100
    
    number = f"{seq:07d}-{dig:02d}.{year}.8.{trib_num:02d}.{orgao:04d}"
    
    # Data de ajuizamento
    days_ago = random.randint(10, 500)
    dt = datetime.datetime.now() - datetime.timedelta(days=days_ago)
    data_ajuizamento = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    
    # Gerar movimentos cronológicos
    num_movs = random.randint(2, 7)
    selected_movs = MOCK_MOVEMENTS[:num_movs]
    movements = []
    curr_time = dt
    for m in selected_movs:
        curr_time += datetime.timedelta(days=random.randint(1, 30), hours=random.randint(1, 10))
        if curr_time > datetime.datetime.now():
            break
        movements.append({
            "codigo": m["codigo"],
            "nome": m["nome"],
            "dataHora": curr_time.strftime("%Y-%m-%dT%H:%M:%SZ")
        })
    movements.reverse() # Mais recente primeiro
    
    # Gerar partes
    polo_ativo = random.choice(MOCK_NAMES_PF if random.random() > 0.5 else MOCK_NAMES_PJ)
    polo_passivo = random.choice([n for n in MOCK_NAMES_PF + MOCK_NAMES_PJ if n != polo_ativo])
    
    partes = [
        {"tipo": "poloAtivo", "nome": polo_ativo, "tipoPessoa": "PF" if polo_ativo in MOCK_NAMES_PF else "PJ"},
        {"tipo": "poloPassivo", "nome": polo_passivo, "tipoPessoa": "PF" if polo_passivo in MOCK_NAMES_PF else "PJ"}
    ]
    
    source = {
        "numeroProcesso": number,
        "classe": {"codigo": ccode, "nome": cname},
        "orgaoJulgador": {
            "codigo": random.randint(100, 999),
            "nome": f"Vara Cível da Comarca de {comarca['nome']}",
            "codigoMunicipioIBGE": int(comarca["codigoMunicipioIBGE"]) if comarca["codigoMunicipioIBGE"].isdigit() else 0
        },
        "dataAjuizamento": data_ajuizamento,
        "movimentos": movements,
        "partes": partes,
        "grau": "G1",
        "tribunal": tribunal.upper()
    }
    
    return source

# --- Handler do Servidor HTTP ---
class DataJudRequestHandler(http.server.BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, DELETE')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed_url = urlparse(self.path)
        path = parsed_url.path

        # Roteamento de API
        if path == "/api/pulled-processes":
            self.get_pulled_processes()
        # Roteamento de Arquivos Estáticos
        else:
            self.serve_static_files(path)

    def do_POST(self):
        parsed_url = urlparse(self.path)
        path = parsed_url.path

        if path == "/api/search-datajud":
            self.search_datajud()
        elif path == "/api/pull-process":
            self.pull_process()
        else:
            self.send_response(404)
            self.end_headers()

    def do_DELETE(self):
        parsed_url = urlparse(self.path)
        path = parsed_url.path

        if path.startswith("/api/pulled-processes/"):
            process_id = path.split("/")[-1]
            self.delete_pulled_process(process_id)
        else:
            self.send_response(404)
            self.end_headers()

    def serve_static_files(self, path):
        if path == "/" or path == "":
            file_path = os.path.join(PUBLIC_DIR, "index.html")
        else:
            # Remover barra inicial
            rel_path = path.lstrip("/")
            file_path = os.path.join(PUBLIC_DIR, rel_path)

        # Garantir segurança de diretório
        if not file_path.startswith(PUBLIC_DIR):
            self.send_response(403)
            self.end_headers()
            self.wfile.write(b"Acesso negado.")
            return

        if os.path.exists(file_path) and os.path.isfile(file_path):
            self.send_response(200)
            # Definir Content-Type
            if file_path.endswith(".html"):
                self.send_header("Content-Type", "text/html; charset=utf-8")
            elif file_path.endswith(".css"):
                self.send_header("Content-Type", "text/css; charset=utf-8")
            elif file_path.endswith(".js"):
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
            elif file_path.endswith(".json"):
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()

            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Arquivo nao encontrado.")

    def get_pulled_processes(self):
        try:
            conn = sqlite3.connect(DB_FILE)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM pulled_processes ORDER BY pulled_at DESC")
            rows = cursor.fetchall()
            
            processes = []
            for row in rows:
                processes.append({
                    "id": row["id"],
                    "number": row["number"],
                    "tribunal": row["tribunal"],
                    "class_code": row["class_code"],
                    "class_name": row["class_name"],
                    "comarca_ibge": row["comarca_ibge"],
                    "comarca_name": row["comarca_name"],
                    "data_ajuizamento": row["data_ajuizamento"],
                    "full_json": json.loads(row["full_json"]),
                    "pulled_at": row["pulled_at"]
                })
            conn.close()

            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(processes).encode('utf-8'))
        except Exception as e:
            self.send_error_response(500, f"Erro ao ler banco de dados: {str(e)}")

    def pull_process(self):
        try:
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            payload = json.loads(post_data.decode('utf-8'))

            # Campos principais
            process_id = payload.get("numeroProcesso") # Usar número CNJ como ID
            number = payload.get("numeroProcesso")
            tribunal = payload.get("tribunal", "TJSP")
            class_code = payload.get("classe", {}).get("codigo")
            class_name = payload.get("classe", {}).get("nome")
            comarca_ibge = str(payload.get("orgaoJulgador", {}).get("codigoMunicipioIBGE", ""))
            
            # Tentar extrair comarca amigável do órgão julgador
            orgao_nome = payload.get("orgaoJulgador", {}).get("nome", "")
            comarca_name = orgao_nome
            if "Comarca de " in orgao_nome:
                comarca_name = orgao_nome.split("Comarca de ")[-1]
            elif "Vara de " in orgao_nome:
                comarca_name = orgao_nome.split("Vara de ")[-1]

            data_ajuizamento = payload.get("dataAjuizamento")
            full_json = json.dumps(payload)
            pulled_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO pulled_processes 
                (id, number, tribunal, class_code, class_name, comarca_ibge, comarca_name, data_ajuizamento, full_json, pulled_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    class_code=excluded.class_code,
                    class_name=excluded.class_name,
                    comarca_ibge=excluded.comarca_ibge,
                    comarca_name=excluded.comarca_name,
                    full_json=excluded.full_json,
                    pulled_at=excluded.pulled_at
            """, (process_id, number, tribunal, class_code, class_name, comarca_ibge, comarca_name, data_ajuizamento, full_json, pulled_at))
            conn.commit()
            conn.close()

            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "message": "Processo importado com sucesso!"}).encode('utf-8'))
        except Exception as e:
            self.send_error_response(500, f"Erro ao salvar processo: {str(e)}")

    def delete_pulled_process(self, process_id):
        try:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM pulled_processes WHERE id = ?", (process_id,))
            conn.commit()
            conn.close()

            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "message": "Processo removido com sucesso!"}).encode('utf-8'))
        except Exception as e:
            self.send_error_response(500, f"Erro ao deletar processo: {str(e)}")

    def search_datajud(self):
        try:
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            payload = json.loads(post_data.decode('utf-8'))

            api_key = DATAJUD_API_KEY
            
            tribunal = payload.get("tribunal", "tjsp").lower().strip()
            classe_codigo = payload.get("classe_codigo")
            comarca_ibge = payload.get("comarca_ibge")

            # Busca Real na API CNJ DataJud
            url = f"https://api-publica.datajud.cnj.jus.br/api_publica_{tribunal}/_search"
            
            # Montar a Query Elasticsearch DSL
            must_clauses = []
            if classe_codigo:
                must_clauses.append({"match": {"classe.codigo": int(classe_codigo)}})
            
            if comarca_ibge:
                if str(comarca_ibge).isdigit():
                    must_clauses.append({"match": {"orgaoJulgador.codigoMunicipioIBGE": int(comarca_ibge)}})
                else:
                    must_clauses.append({"match": {"orgaoJulgador.nome": comarca_ibge}})

            if must_clauses:
                query_body = {
                    "query": {
                        "bool": {
                            "must": must_clauses
                        }
                    },
                    "size": 50
                }
            else:
                query_body = {
                    "query": {
                        "match_all": {}
                    },
                    "size": 50
                }

            # Fazer a requisição HTTP usando urllib.request
            req = urllib.request.Request(
                url,
                data=json.dumps(query_body).encode('utf-8'),
                headers={
                    "Authorization": f"APIKey {api_key}",
                    "Content-Type": "application/json; charset=utf-8"
                },
                method="POST"
            )

            try:
                with urllib.request.urlopen(req, timeout=12) as response:
                    res_body = response.read().decode('utf-8')
                    res_json = json.loads(res_body)
                    res_json["demo_mode"] = False
                    
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(json.dumps(res_json).encode('utf-8'))
                    return
            except Exception as err:
                print(f"Fallback para simulação devido a erro: {str(err)}")
                # Fallback automático e resiliente para simulação em caso de cota de requisições excedida ou instabilidade no CNJ
                num_results = random.randint(3, 8)
                mock_list = []
                for _ in range(num_results):
                    mock_list.append(generate_mock_process(tribunal, classe_codigo, comarca_ibge))
                
                hits = [{"_source": p} for p in mock_list]
                response_data = {
                    "took": 20,
                    "timed_out": False,
                    "hits": {
                        "total": {"value": len(mock_list), "relation": "eq"},
                        "max_score": 1.0,
                        "hits": hits
                    },
                    "demo_mode": True,
                    "message": "Serviço Público CNJ com limite de requisições excedido. Exibindo dados simulados para teste."
                }

                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps(response_data).encode('utf-8'))
                return

        except Exception as e:
            self.send_error_response(500, f"Erro interno de processamento: {str(e)}")

    def send_error_response(self, status_code, message):
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps({"error": True, "message": message}).encode('utf-8'))

# Iniciar o servidor
if __name__ == "__main__":
    handler = DataJudRequestHandler
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        print(f"Servidor rodando em http://localhost:{PORT}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor finalizado pelo usuario.")
            httpd.server_close()
