import streamlit as stimport streamlit as st
import pandas as pd
import gspread
import requests
import time
from datetime import datetime

# ==================================================
# 1. CONEXÃO E CACHE
# ==================================================
@st.cache_resource(ttl=600)
def _conectar_gsheets():
    try:
        if "gcp_service_account" not in st.secrets: 
            return None
        
        creds_dict = dict(st.secrets["gcp_service_account"])
        if "private_key" in creds_dict:
            chave = creds_dict["private_key"]
            if "\n" not in chave:
                creds_dict["private_key"] = chave.replace("\\n", "\n")
        
        gc = gspread.service_account_from_dict(creds_dict)
        return gc.open("DB_SIARCON") 
    except Exception as e:
        print(f"Erro Conexão: {e}")
        return None

def _ler_aba_como_df(nome_aba):
    sh = _conectar_gsheets()
    if not sh: return pd.DataFrame()
    try:
        try: ws = sh.worksheet(nome_aba)
        except: 
            try: ws = sh.add_worksheet(nome_aba, 100, 20)
            except: return pd.DataFrame()
        
        data = ws.get_all_records()
        return pd.DataFrame(data)
    except: return pd.DataFrame()

# ==================================================
# 2. AUTENTICAÇÃO
# ==================================================
def verificar_login_db(usuario, senha):
    df = _ler_aba_como_df("Usuarios")
    if df.empty:
        if usuario == "admin" and senha == "1234": return True
        return False
    
    df['Usuario'] = df['Usuario'].astype(str)
    df['Senha'] = df['Senha'].astype(str)
    
    user_encontrado = df[(df['Usuario'] == str(usuario)) & (df['Senha'] == str(senha))]
    return not user_encontrado.empty

# ==================================================
# 3. FUNÇÕES DE PROJETO (COM AUTO-CORREÇÃO DE COLUNAS)
# ==================================================
def listar_todos_projetos():
    df = _ler_aba_como_df("Projetos")
    cols_minimas = ['_id', 'status', 'disciplina', 'cliente', 'obra', 'prazo']
    if df.empty: return pd.DataFrame(columns=cols_minimas)
    
    for c in cols_minimas: 
        if c not in df.columns: df[c] = ""
        
    if '_id' in df.columns: df['_id'] = df['_id'].astype(str)
    return df

def buscar_projeto_por_id(id_projeto):
    df = listar_todos_projetos()
    if df.empty: return None
    projeto = df[df['_id'] == str(id_projeto)]
    if not projeto.empty:
        return projeto.fillna("").iloc[0].to_dict()
    return None

def salvar_projeto(dados):
    return registrar_projeto(dados)

def registrar_projeto(dados):
    sh = _conectar_gsheets()
    if not sh: return False
    try:
        try: ws = sh.worksheet("Projetos")
        except: 
            ws = sh.add_worksheet("Projetos", 100, 20)
        
        headers_atuais = ws.row_values(1)
        if not headers_atuais:
            headers_atuais = ['_id', 'status', 'disciplina', 'cliente', 'obra']
            ws.append_row(headers_atuais)

        novas_colunas = []
        for chave in dados.keys():
            if chave not in headers_atuais:
                novas_colunas.append(chave)
        
        if novas_colunas:
            ws.add_cols(len(novas_colunas))
            headers_atuais.extend(novas_colunas)
            ws.update(range_name="A1", values=[headers_atuais])

        if '_id' not in dados or not dados['_id']: 
            dados['_id'] = datetime.now().strftime("%Y%m%d%H%M%S")

        row_data = []
        for h in headers_atuais:
            valor = str(dados.get(h, ""))
            row_data.append(valor)

        cell = None
        try: cell = ws.find(str(dados['_id']), in_column=1)
        except: pass

        if cell: 
            ws.update(range_name=f"A{cell.row}", values=[row_data])
        else: 
            ws.append_row(row_data)

        # Salva o fornecedor automaticamente na aba FORNECEDORES
        if dados.get('fornecedor'):
            salvar_fornecedor(dados.get('fornecedor'), dados.get('cnpj_fornecedor', ''))
            
        return True
    except Exception as e:
        print(f"ERRO CRÍTICO AO SALVAR: {e}")
        return False

def excluir_projeto(id_projeto):
    sh = _conectar_gsheets()
    if not sh: return False
    try:
        ws = sh.worksheet("Projetos")
        cell = ws.find(str(id_projeto), in_column=1)
        if cell:
            ws.delete_rows(cell.row)
            return True
    except: pass
    return False

# ==================================================
# 4. AUXILIARES (FORNECEDORES E OPÇÕES)
# ==================================================
def salvar_fornecedor(nome, cnpj=""):
    nome_limpo = str(nome).strip()
    cnpj_limpo = str(cnpj).strip()
    if not nome_limpo:
        return False

    sh = _conectar_gsheets()
    if not sh:
        return False
    try:
        try:
            ws = sh.worksheet("FORNECEDORES")
        except:
            ws = sh.add_worksheet("FORNECEDORES", 500, 5)
            ws.append_row(["Fornecedor", "CNPJ"])

        vals = ws.get_all_values()
        if not vals:
            ws.append_row(["Fornecedor", "CNPJ"])
            vals = [["Fornecedor", "CNPJ"]]

        for idx, row in enumerate(vals[1:], start=2):
            if row and row[0].strip().lower() == nome_limpo.lower():
                cnpj_atual = row[1].strip() if len(row) > 1 else ""
                if cnpj_limpo and not cnpj_atual:
                    ws.update_cell(idx, 2, cnpj_limpo)
                return True

        ws.append_row([nome_limpo, cnpj_limpo])
        return True
    except Exception as e:
        print(f"Erro ao salvar fornecedor: {e}")
        return False

def listar_fornecedores():
    fornecedores_map = {}

    sh = _conectar_gsheets()
    if sh:
        try:
            ws = sh.worksheet("FORNECEDORES")
            vals = ws.get_all_values()
            if len(vals) > 1:
                for row in vals[1:]:
                    if row and row[0].strip():
                        nome = row[0].strip()
                        cnpj = row[1].strip() if len(row) > 1 else ""
                        fornecedores_map[nome.lower()] = {'Fornecedor': nome, 'CNPJ': cnpj}
        except:
            pass

    # Complementa com fornecedores já salvos em escopos antigos na aba Projetos
    df_proj = _ler_aba_como_df("Projetos")
    if not df_proj.empty and 'fornecedor' in df_proj.columns:
        for _, row in df_proj.iterrows():
            nome = str(row.get('fornecedor', '')).strip()
            cnpj = str(row.get('cnpj_fornecedor', '')).strip()
            if nome and nome.lower() not in fornecedores_map:
                fornecedores_map[nome.lower()] = {'Fornecedor': nome, 'CNPJ': cnpj}

    return sorted(fornecedores_map.values(), key=lambda x: x['Fornecedor'].lower())

def carregar_opcoes():
    df = _ler_aba_como_df("Dados")
    opcoes = {'sms': []}
    if not df.empty and 'Categoria' in df.columns and 'Item' in df.columns:
        df['Categoria'] = df['Categoria'].astype(str).str.lower().str.strip()
        for cat in df['Categoria'].unique():
            itens = sorted(df[df['Categoria'] == cat]['Item'].unique().tolist())
            opcoes[cat] = itens
    return opcoes

def aprender_novo_item(categoria, novo_item):
    sh = _conectar_gsheets()
    if not sh: return False
    try:
        try: ws = sh.worksheet("Dados")
        except: ws = sh.add_worksheet("Dados", 100, 10)
        
        if not ws.row_values(1): ws.append_row(["Categoria", "Item"])
        
        ws.append_row([categoria.lower(), novo_item])
        return True
    except: return False

# ==================================================
# 5. ROMANEIOS E ROTAS (LOGÍSTICA)
# ==================================================
def registrar_romaneio(dados):
    sh = _conectar_gsheets()
    if not sh: return False
    try:
        try: ws = sh.worksheet("Romaneios")
        except: ws = sh.add_worksheet("Romaneios", 100, 20)
        
        headers = ['id', 'data', 'obra', 'destino', 'materiais_json', 'responsavel_envio', 'responsavel_recebimento']
        if not ws.row_values(1): ws.append_row(headers)

        if 'id' not in dados or not dados['id']: 
            dados['id'] = datetime.now().strftime("%Y%m%d%H%M%S")

        row_data = [
            str(dados.get('id', '')),
            str(dados.get('data', '')),
            str(dados.get('obra', '')),
            str(dados.get('destino', '')),
            str(dados.get('materiais_json', '')),
            str(dados.get('responsavel_envio', '')),
            str(dados.get('responsavel_recebimento', ''))
        ]
        
        ws.append_row(row_data)
        return True
    except Exception as e:
        print(f"Erro ao salvar romaneio: {e}")
        return False

def registrar_parada_rota(dados):
    sh = _conectar_gsheets()
    if not sh: return False
    try:
        try: ws = sh.worksheet("Rotas")
        except: ws = sh.add_worksheet("Rotas", 100, 20)
        
        headers = ['id', 'data_rota', 'ordem', 'tipo', 'cliente', 'endereco', 'motorista', 'status', 'obs', 'hora_conclusao']
        if not ws.row_values(1): ws.append_row(headers)

        if 'id' not in dados or not dados['id']: 
            dados['id'] = datetime.now().strftime("%Y%m%d%H%M%S")

        row_data = [
            str(dados.get('id', '')),
            str(dados.get('data_rota', '')),
            str(dados.get('ordem', '')),
            str(dados.get('tipo', 'Entrega')),
            str(dados.get('cliente', '')),
            str(dados.get('endereco', '')),
            str(dados.get('motorista', '')),
            str(dados.get('status', 'Pendente')),
            str(dados.get('obs', '')),
            str(dados.get('hora_conclusao', ''))
        ]
        
        ws.append_row(row_data)
        return True
    except Exception as e:
        print(f"Erro rota: {e}")
        return False

def listar_rotas_dia(data_filtro=None):
    df = _ler_aba_como_df("Rotas")
    if df.empty: return df
    
    if data_filtro:
        df['data_rota'] = df['data_rota'].astype(str)
        
        def normalizar_data(d):
            try:
                if "-" in d and len(d.split("-")[0]) == 4:
                    return datetime.strptime(d, "%Y-%m-%d").strftime("%d/%m/%Y")
            except: pass
            return d
            
        df['data_rota'] = df['data_rota'].apply(normalizar_data)
        df = df[df['data_rota'] == str(data_filtro)]
    
    try:
        df['ordem'] = pd.to_numeric(df['ordem'])
        df = df.sort_values('ordem')
    except: pass
    
    return df

def concluir_parada(id_parada):
    sh = _conectar_gsheets()
    if not sh: return False
    try:
        ws = sh.worksheet("Rotas")
        cell = ws.find(str(id_parada), in_column=1)
        if cell:
            hora_agora = datetime.now().strftime("%H:%M")
            ws.update_cell(cell.row, 8, "Concluído")
            ws.update_cell(cell.row, 10, hora_agora)
            return True
    except: pass
    return False

def obter_coordenadas(endereco):
    """
    Converte endereço em Lat/Lon usando Nominatim (Grátis).
    Adiciona 'Brasil' para melhorar precisão se não tiver.
    """
    if not endereco: return 0, 0
    
    termo_busca = endereco
    if "brasil" not in termo_busca.lower():
        termo_busca += ", Brasil"
        
    try:
        url = "https://nominatim.openstreetmap.org/search"
        headers = {'User-Agent': 'SiarconApp/1.0 (contato@siarcon.com)'}
        params = {'q': termo_busca, 'format': 'json', 'limit': 1}
        
        r = requests.get(url, headers=headers, params=params, timeout=5)
        dados = r.json()
        
        if dados:
            return float(dados[0]['lat']), float(dados[0]['lon'])
    except Exception as e:
        print(f"Erro GPS: {e}")
    
    return 0, 0

def calcular_rota_osrm(pontos):
    """
    Calcula rota entre lista de coordenadas [(lat, lon), ...].
    Retorna: km (float), minutos (float), geometria (str/encoded)
    """
    if len(pontos) < 2:
        return 0, 0, None

    coords_str = ";".join([f"{p[1]},{p[0]}" for p in pontos])
    url = f"http://router.project-osrm.org/route/v1/driving/{coords_str}?overview=full&geometries=geojson"
    
    try:
        r = requests.get(url, timeout=5).json()
        if 'routes' in r and len(r['routes']) > 0:
            rota = r['routes'][0]
            distancia_m = rota['distance']
            tempo_s = rota['duration']
            geometry = rota['geometry']
            
            km = round(distancia_m / 1000, 1)
            minutos = round(tempo_s / 60)
            return km, minutos, geometry
    except Exception as e:
        print(f"Erro OSRM: {e}")
        
    return 0, 0, None

def atualizar_coordenadas_rota(id_rota, lat, lon):
    """Salva a coordenada descoberta no banco para não buscar de novo"""
    sh = _conectar_gsheets()
    if not sh: return False
    try:
        ws = sh.worksheet("Rotas")
        cell = ws.find(str(id_rota), in_column=1)
        if cell:
            ws.update_cell(cell.row, 12, str(lat).replace('.', ','))
            ws.update_cell(cell.row, 13, str(lon).replace('.', ','))
            return True
    except: pass
    return False

# ==================================================
# 6. SUPRIMENTOS
# ==================================================
def listar_todos_suprimentos():
    df = _ler_aba_como_df("Suprimentos")
    cols_minimas = ['id_item', 'obra', 'item', 'data_solicitada', 'status', 'fornecedor', 'outros', 'ultima_alteracao']
    if df.empty: 
        return pd.DataFrame(columns=cols_minimas)
    for c in cols_minimas:
        if c not in df.columns: 
            df[c] = ""
    return df

def salvar_lote_suprimentos(df_completo):
    """Sobrescreve a aba de Suprimentos com o DataFrame atualizado da tela"""
    sh = _conectar_gsheets()
    if not sh: 
        return False
    try:
        try: 
            ws = sh.worksheet("Suprimentos")
        except: 
            ws = sh.add_worksheet("Suprimentos", 500, 10)
            
        ws.clear()
        df_string = df_completo.astype(str).replace("nan", "")
        dados_finais = [df_string.columns.tolist()] + df_string.values.tolist()
        ws.update(range_name="A1", values=dados_finais)
        return True
    except Exception as e:
        print(f"Erro ao salvar lote de suprimentos: {e}")
        return False
