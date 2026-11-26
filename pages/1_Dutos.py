import os
import streamlit as st
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
import io
import time
from datetime import date, datetime
import utils_db

if 'logado' not in st.session_state or not st.session_state['logado']:
    st.warning("🔒 Acesso negado."); st.stop()

DISCIPLINA_ATUAL = 'Dutos'
TEXTO_RESUMO_PADRAO = 'Este escopo contempla o fornecimento de rede de dutos, conforme detalhamento a seguir.'

ITENS_MATRIZ = ['Fornecimento de materiais de dutos (Chapas)', 'Fornecimento acessórios dutos (Canto, Grampo)', 'Fornecimento de isolamento térmico', 'Fornecimento silicone PU', 'Fornecimento de elementos difusão', 'Fornecimento de caixas terminais', 'Fornecimento de containers', 'Fornecimento de maquinário para fab. dutos em obra', 'Fornecimento de Plataformas elevatórias', "Fornecimento de escadas tipo 'A'", 'Fornecimento de Uniformes e EPIs', 'Hospedagens', 'Alimentação / Refeições', 'Deslocamento até a obra']

PADRAO_TECNICO = ['Fabricação e Montagem de Dutos em Chapa Galvanizada (TDC)', 'Fabricação e Montagem de Dutos em MPU', 'Fabricação e Montagem de Dutos em chapa preta', 'Fabricação de dutos em aço inox', 'Aplicação de Isolamento Térmico (Lã de Vidro/Lã de Rocha)', 'Aplicação de Isolamento Térmico (Borracha Elastomérica)', 'Instalação de Suportes e Tirantes', 'Montagem de Rede de Dutos TDC', 'Montagem de Rede de Dutos MPU', 'Montagem de Rede de Dutos chapa preta', 'Montagem de Rede de Dutos Circulares', 'Instalação de dutos Flexíveis', 'Instalação de Dampers de Regulagem', 'Instalação de Dampers Corta-Fogo', 'Instalação de Grelhas, Difusores e Venezianas', 'Vedação de Flanges e Juntas (Silicone/Fita)', 'Conexão de Dutos aos Equipamentos (Fancoils/UTA)', 'Instalação de Portas de Inspeção', 'Posicionamento dos equipamentos', 'Fabricação de dutos TDC', 'Fabricação de dutos em chapa preta']

PADRAO_QUALIDADE = ['Preparação e teste de 100% da rede de dutos', 'Preparação e teste por amostragem de rede de dutos', 'Todos os dutos devem ser higienizados durante a instalação', 'Todos os dutos devem ter suas bocas fechadas ao final do dia, com filme plástico', 'Acompanhamento do trabalho de TAB', 'Nivelamento e Alinhamento da Rede', 'Inspeção de Vedação das Juntas', 'Verificação de Fixação dos Suportes']

SMS_PADRAO_DOC = ['Ficha de registro', 'ASO (Atestado de Saúde Ocupacional)', 'Ficha de EPI', 'Ordem de Serviço', 'Certificados de Treinamento', 'NR-01 (Disposições Gerais)', 'NR-06 (Equipamento de Proteção Individual)', 'NR-12 (Segurança em Máquinas e Equipamentos)', 'NR-18 (Construção Civil)', 'NR-35 (Trabalho em Altura)', 'Comprovações de recolhimento de INSS, FGTS e folha de pagamento']

LISTA_NRS_SELECAO = ['NR-03 (Embargo e Interdição)', 'NR-04 (SESMT)', 'NR-05 (CIPA)', 'NR-07 (PCMSO)', 'NR-08 (Edificações)', 'NR-09 (Avaliação e Controle de Exposições)', 'NR-10 (Eletricidade)', 'NR-11 (Transporte e Movimentação)', 'NR-13 (Vasos de Pressão)', 'NR-15 (Insalubridade)', 'NR-16 (Periculosidade)', 'NR-17 (Ergonomia)', 'NR-19 (Explosivos)', 'NR-20 (Inflamáveis)', 'NR-21 (Trabalho a Céu Aberto)', 'NR-23 (Incêndios)', 'NR-24 (Condições Sanitárias)', 'NR-25 (Resíduos)', 'NR-26 (Sinalização)', 'NR-28 (Fiscalização)', 'NR-33 (Espaços Confinados)', 'NR-38 (Limpeza Urbana)']

st.set_page_config(page_title=f"Escopo {DISCIPLINA_ATUAL}", page_icon='🌪️', layout="wide")

st.markdown("""
    <style>
    div[data-testid="stDownloadButton"] button { background-color: #28a745 !important; color: white !important; border-color: #28a745 !important; width: 100%; }
    div[data-testid="stDownloadButton"] button:hover { background-color: #218838 !important; border-color: #1e7e34 !important; }
    </style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=60)
def cached_buscar_projeto(id_proj):
    return utils_db.buscar_projeto_por_id(id_proj) if id_proj else {}

@st.cache_data(ttl=60)
def cached_listar_fornecedores():
    return utils_db.listar_fornecedores()

if 'opcoes_db' not in st.session_state:
    st.session_state['opcoes_db'] = utils_db.carregar_opcoes()

cat_tecnica_db = f"tecnico_{DISCIPLINA_ATUAL.lower()}"

# =========================================================================
# 🛡️ BLINDAGEM DO DADOS_EDIT (CORREÇÃO DO ERRO NONE TYPE + CACHE)
# =========================================================================
id_projeto = st.session_state.get('id_projeto_editar')
dados_edit_bruto = cached_buscar_projeto(id_projeto)
dados_edit = dados_edit_bruto if isinstance(dados_edit_bruto, dict) else {}
# =========================================================================

def formatar_moeda(valor):
    if not valor: return ""
    v_str = str(valor).replace('R$', '').strip()
    if not v_str: return ""
    try:
        if ',' in v_str and '.' in v_str: v_clean = v_str.replace('.', '').replace(',', '.')
        elif ',' in v_str: v_clean = v_str.replace(',', '.')
        elif '.' in v_str:
            parts = v_str.split('.')
            if len(parts[-1]) == 2: v_clean = v_str
            elif len(parts[-1]) == 3: v_clean = v_str.replace('.', '')
            else: v_clean = v_str
        else: v_clean = v_str
        v_float = float(v_clean)
        return f"R$ {v_float:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    except: return f"R$ {valor}" if not str(valor).startswith("R$") else str(valor)

def _limpar_pontuacao(texto):
    """Remove pontuação solta no final de um item antes de aplicar a regra padrão."""
    return str(texto).strip().rstrip(".;,")

def _set_cell_bg(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)

def _set_cell_margins(cell, top=65, bottom=65, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def gerar_docx(dados):
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    cor_primaria = RGBColor(0x1B, 0x36, 0x5D)
    cor_cinza = RGBColor(0x55, 0x55, 0x55)

    try:
        style = doc.styles['Normal']
        style.font.name = 'Calibri'
        style.font.size = Pt(10.5)
    except:
        pass

    # 1. LOGO SUTIL NO TOPO (logo_siarcon.png)
    caminho_logo = None
    for nome_arq in ["logo_siarcon.png", "assets/logo_siarcon.png", "pages/logo_siarcon.png"]:
        if os.path.exists(nome_arq):
            caminho_logo = nome_arq
            break

    if caminho_logo:
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_after = Pt(4)
        p_logo.add_run().add_picture(caminho_logo, width=Inches(1.6))
    else:
        sub = doc.add_paragraph()
        sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub.paragraph_format.space_after = Pt(2)
        r_sub = sub.add_run('SIARCON ENGENHARIA')
        r_sub.bold = True
        r_sub.font.size = Pt(11)
        r_sub.font.color.rgb = cor_cinza

    # 2. TÍTULO COM CÓDIGO DA REVISÃO (quando preenchido)
    rev_limpa = str(dados.get('revisao', '')).strip()
    titulo_doc = f'ESCOPO - {dados["disciplina"].upper()}'
    if rev_limpa and rev_limpa != '-':
        titulo_doc += f'  |  {rev_limpa.upper()}'

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(12)
    r_title = p_title.add_run(titulo_doc)
    r_title.bold = True
    r_title.font.size = Pt(18)
    r_title.font.color.rgb = cor_primaria

    def add_section_heading(texto):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(texto)
        r.bold = True
        r.font.size = Pt(12.5)
        r.font.color.rgb = cor_primaria
        pPr = p._p.get_or_add_pPr()
        pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="2" w:color="1B365D"/></w:pBdr>')
        pPr.append(pBdr)
        return p

    # 1. DADOS DA OBRA
    add_section_heading('1. DADOS DA OBRA')
    info_rows = [
        ("CLIENTE", dados['cliente']),
        ("OBRA", dados['obra']),
        ("FORNECEDOR", dados['fornecedor']),
        ("CNPJ FORNECEDOR", dados.get('cnpj_fornecedor', '-')),
        ("ENGENHARIA", dados['responsavel']),
        ("OBRAS", dados.get('resp_obras', '')),
        ("SUPRIMENTOS", dados['resp_suprimentos']),
        ("PROJETOS REFERÊNCIA", dados.get('projetos_referencia', '-')),
        ("DATA / REVISÃO", f"{datetime.now().strftime('%d/%m/%Y')}  |  Rev: {rev_limpa or '-'}")
    ]
    table = doc.add_table(rows=len(info_rows), cols=2)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for idx, (label, value) in enumerate(info_rows):
        row = table.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Inches(2.1)
        c1.width = Inches(4.8)
        _set_cell_bg(c0, "EEF2F7")
        _set_cell_margins(c0, 60, 60, 100, 100)
        _set_cell_margins(c1, 60, 60, 100, 100)
        c0.text = ""
        r0 = c0.paragraphs[0].add_run(label)
        r0.bold = True
        r0.font.size = Pt(9.5)
        r0.font.color.rgb = cor_primaria
        c1.text = ""
        r1 = c1.paragraphs[0].add_run(str(value))
        r1.font.size = Pt(10)

    # 2. ESCOPO TÉCNICO
    add_section_heading('2. ESCOPO TÉCNICO')
    p_res = doc.add_paragraph(dados.get('resumo_escopo', ''))
    p_res.paragraph_format.space_after = Pt(6)
    if dados.get('tecnico_livre'):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.add_run("OBSERVAÇÕES GERAIS:").bold = True
        doc.add_paragraph(dados['tecnico_livre'])

    itens_tec_doc = dados.get('itens_tecnicos', [])
    if itens_tec_doc:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.add_run("DETALHAMENTO:").bold = True
        comentarios = dados.get('comentarios_itens', {})
        total_tec = len(itens_tec_doc)
        for idx, item in enumerate(itens_tec_doc):
            pontuacao = "." if idx == total_tec - 1 else ";"
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.space_after = Pt(2)
            item_limpo = _limpar_pontuacao(item)
            if comentarios.get(item):
                p.add_run(item_limpo).bold = True
                p.add_run(f": {_limpar_pontuacao(comentarios[item])}{pontuacao}")
            else:
                p.add_run(f"{item_limpo}{pontuacao}").bold = True

    # 3. CRITÉRIOS DE QUALIDADE E ACEITAÇÃO
    num_secao = 3
    itens_qual_doc = dados.get('itens_qualidade', [])
    if itens_qual_doc:
        add_section_heading(f'{num_secao}. CRITÉRIOS DE QUALIDADE E ACEITAÇÃO')
        total_q = len(itens_qual_doc)
        for idx, item in enumerate(itens_qual_doc):
            pontuacao = "." if idx == total_q - 1 else ";"
            p = doc.add_paragraph(f"{_limpar_pontuacao(item)}{pontuacao}", style='List Bullet')
            p.paragraph_format.space_after = Pt(2)
        num_secao += 1

    # 4. MATRIZ DE RESPONSABILIDADES
    add_section_heading(f'{num_secao}. MATRIZ DE RESPONSABILIDADES')
    tm = doc.add_table(rows=1, cols=4)
    tm.style = 'Table Grid'
    tm.alignment = WD_TABLE_ALIGNMENT.CENTER
    col_widths = [Inches(3.4), Inches(1.1), Inches(1.2), Inches(1.2)]
    headers = ["ITEM", "SIARCON", "FORNECEDOR", "FORA DO ESCOPO"]
    for i, h_text in enumerate(headers):
        cell = tm.rows[0].cells[i]
        cell.width = col_widths[i]
        _set_cell_bg(cell, "1B365D")
        _set_cell_margins(cell, 70, 70, 80, 80)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h_text)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, (k, v) in enumerate(dados.get('matriz', {}).items()):
        row = tm.add_row()
        vals = [k, "X" if v == "SIARCON" else "", "X" if v == "FORNECEDOR" else "", "X" if v == "FORA DO ESCOPO" else ""]
        bg = "F7F9FC" if r_idx % 2 == 1 else "FFFFFF"
        for i, val in enumerate(vals):
            cell = row.cells[i]
            cell.width = col_widths[i]
            _set_cell_bg(cell, bg)
            _set_cell_margins(cell, 55, 55, 80, 80)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(val)
            r.font.size = Pt(9.5)
            if i > 0 and val == "X":
                r.bold = True
                r.font.color.rgb = cor_primaria
    num_secao += 1

    # 5. SEGURANÇA (SMS)
    add_section_heading(f'{num_secao}. SEGURANÇA (SMS)')
    lista_sms_completa = list(SMS_PADRAO_DOC) + list(dados.get('nrs_selecionadas', []))
    if dados.get('sms_livre'):
        for linha in str(dados['sms_livre']).splitlines():
            if linha.strip():
                lista_sms_completa.append(linha.strip())

    total_sms = len(lista_sms_completa)
    for idx, item_sms in enumerate(lista_sms_completa):
        pontuacao = "." if idx == total_sms - 1 else ";"
        p = doc.add_paragraph(f"{_limpar_pontuacao(item_sms)}{pontuacao}", style='List Bullet')
        p.paragraph_format.space_after = Pt(2)
    num_secao += 1

    # 6. COMERCIAL
    add_section_heading(f'{num_secao}. COMERCIAL')
    if dados.get('valor_total'):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.add_run("Valor Global: ").bold = True
        p.add_run(f"{dados['valor_total']} (valor fixo e irreajustável)")
    if dados.get('valor_siarcon'):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.add_run("Faturamento SIARCON: ").bold = True
        p.add_run(f"{dados['valor_siarcon']}")
    if dados.get('flag_fat_direto') and dados.get('valor_direto'):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.add_run("Faturamento Direto: ").bold = True
        p.add_run(f"{dados['valor_direto']}")
    if dados.get('condicao_pgto'):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.add_run("Condição de Pagamento: ").bold = True
        p.add_run(str(dados.get('condicao_pgto', '')).strip())
    if dados.get('obs_gerais'):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.add_run("Obs: ").bold = True
        p.add_run(str(dados['obs_gerais']).strip())

    b = io.BytesIO()
    doc.save(b)
    b.seek(0)
    return b

st.title(f"🌪️ {DISCIPLINA_ATUAL}")
if dados_edit: st.info(f"Editando: {dados_edit.get('obra')} | Cliente: {dados_edit.get('cliente')}")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Cadastro", "Técnico", "Matriz", "SMS", "Comercial"])

with tab1:
    c1, c2 = st.columns(2)
    cliente = c1.text_input("Cliente", value=dados_edit.get('cliente', ''))
    obra = c1.text_input("Obra", value=dados_edit.get('obra', ''))
    
    db_forn = cached_listar_fornecedores(); lista_nomes = [""] + [f['Fornecedor'] for f in db_forn]
    val_forn_db = dados_edit.get('fornecedor', ''); idx_f = lista_nomes.index(val_forn_db) if val_forn_db in lista_nomes else 0
    sel_forn = c1.selectbox("Fornecedor (DB):", lista_nomes, index=idx_f)
    forn = c1.text_input("Razão Social (Final):", value=sel_forn if sel_forn else val_forn_db)
    cnpj = c1.text_input("CNPJ:", value=dados_edit.get('cnpj_fornecedor', ''))
    
    resp_eng = c2.text_input("Engenharia SIARCON", value=dados_edit.get('responsavel', ''))
    resp_obras = c2.text_input("Obras SIARCON", value=dados_edit.get('resp_obras', ''))
    resp_sup = c2.text_input("Suprimentos SIARCON", value=dados_edit.get('resp_suprimentos', ''))
    revisao = c2.text_input("Revisão", value=dados_edit.get('revisao', 'R-00'))
    
    st.divider(); c2.write("📂 **Projetos de Referência**")
    val_proj_salvo = dados_edit.get('projetos_referencia', '')
    if not val_proj_salvo: val_proj_salvo = ""
    set_arquivos = set([x.strip() for x in val_proj_salvo.split('\n') if x.strip()])
    uploads = c2.file_uploader("Arraste arquivos aqui", accept_multiple_files=True)
    if uploads:
        for f in uploads: set_arquivos.add(f.name)
    projetos_ref = c2.text_area("Lista de Projetos:", value="\n".join(sorted(list(set_arquivos))), height=100)

with tab2:
    resumo = st.text_area("Resumo:", value=dados_edit.get('resumo_escopo', '') or TEXTO_RESUMO_PADRAO, height=80)
    st.divider()
    
    # --- ITENS TÉCNICOS ---
    key_ms_tec = f"ms_tec_{DISCIPLINA_ATUAL}_{id_projeto or 'novo'}"
    itens_salvos = dados_edit.get('itens_tecnicos', [])
    if isinstance(itens_salvos, str) and itens_salvos.strip():
        try: itens_salvos = eval(itens_salvos)
        except: itens_salvos = []
    elif not isinstance(itens_salvos, list): itens_salvos = []

    if key_ms_tec not in st.session_state:
        st.session_state[key_ms_tec] = itens_salvos

    c_a1, c_a2 = st.columns([4,1])
    novo_item = c_a1.text_input("Novo Item DB (Técnico):", key=f"add_db_tec_{DISCIPLINA_ATUAL}")
    if c_a2.button("💾 Criar Téc."): 
        if novo_item and utils_db.aprender_novo_item(cat_tecnica_db, novo_item): 
            st.session_state['opcoes_db'] = utils_db.carregar_opcoes()
            if novo_item not in st.session_state[key_ms_tec]:
                st.session_state[key_ms_tec].append(novo_item)
            st.toast("✅ Salvo no banco e já selecionado!")

    opcoes_atualizadas = st.session_state.get('opcoes_db', {})
    lista_tec_final = sorted(list(set(opcoes_atualizadas.get(cat_tecnica_db, []) + PADRAO_TECNICO + st.session_state[key_ms_tec])))
    itens_tec = st.multiselect("Itens do Escopo:", lista_tec_final, key=key_ms_tec)
    
    comentarios_salvos = dados_edit.get('comentarios_itens', {})
    if isinstance(comentarios_salvos, str) and comentarios_salvos.strip():
        try: comentarios_salvos = eval(comentarios_salvos)
        except: comentarios_salvos = {}
    elif not isinstance(comentarios_salvos, dict): comentarios_salvos = {}
        
    comentarios_novos = {}
    if itens_tec:
        st.caption("📝 Detalhe os itens:")
        for i in itens_tec:
            comentarios_novos[i] = st.text_input(
                f"Detalhe '{i}':",
                value=comentarios_salvos.get(i, ""),
                key=f"det_{DISCIPLINA_ATUAL}_{id_projeto or 'novo'}_{i}"
            )
            
    st.divider()
    tec_livre = st.text_area("Observações Gerais:", value=dados_edit.get('tecnico_livre', ''))
    
    # --- ITENS DE QUALIDADE ---
    st.divider(); st.markdown("#### Critérios de Qualidade e Aceitação")
    key_ms_qual = f"ms_qual_{DISCIPLINA_ATUAL}_{id_projeto or 'novo'}"
    itens_salvos_q = dados_edit.get('itens_qualidade', [])
    if isinstance(itens_salvos_q, str) and itens_salvos_q.strip():
        try: itens_salvos_q = eval(itens_salvos_q)
        except: itens_salvos_q = []
    elif not isinstance(itens_salvos_q, list): itens_salvos_q = []

    if key_ms_qual not in st.session_state:
        st.session_state[key_ms_qual] = itens_salvos_q

    c_q1, c_q2 = st.columns([4,1])
    novo_item_q = c_q1.text_input("Novo Item DB (Qualidade):", key=f"add_db_qual_{DISCIPLINA_ATUAL}")
    if c_q2.button("💾 Criar Qual."): 
        if novo_item_q and utils_db.aprender_novo_item(f"qualidade_{DISCIPLINA_ATUAL.lower()}", novo_item_q): 
            st.session_state['opcoes_db'] = utils_db.carregar_opcoes()
            if novo_item_q not in st.session_state[key_ms_qual]:
                st.session_state[key_ms_qual].append(novo_item_q)
            st.toast("✅ Qualidade salva no banco e já selecionada!")
    
    opcoes_atualizadas = st.session_state.get('opcoes_db', {})
    lista_qual = sorted(list(set(opcoes_atualizadas.get(f"qualidade_{DISCIPLINA_ATUAL.lower()}", []) + PADRAO_QUALIDADE + st.session_state[key_ms_qual])))
    itens_qual = st.multiselect("Itens Qualidade:", lista_qual, key=key_ms_qual)

with tab3:
    escolhas = {}
    matriz_salva = dados_edit.get('matriz', {})
    if isinstance(matriz_salva, str) and matriz_salva.strip():
        try: matriz_salva = eval(matriz_salva)
        except: matriz_salva = {}
    elif not isinstance(matriz_salva, dict): matriz_salva = {}
    st.write("Responsabilidades:")
    for item in ITENS_MATRIZ:
        c_m1, c_m2 = st.columns([2, 3])
        c_m1.write(f"**{item}**")
        opts = ["SIARCON", "FORNECEDOR", "FORA DO ESCOPO"]
        idx = opts.index(matriz_salva.get(item, "SIARCON")) if matriz_salva.get(item) in opts else 0
        escolhas[item] = c_m2.radio(f"r_{item}", opts, index=idx, horizontal=True, label_visibility="collapsed")
        st.divider()

with tab4:
    nrs_salvas = dados_edit.get('nrs_selecionadas', [])
    if isinstance(nrs_salvas, str) and nrs_salvas.strip():
        try: nrs_salvas = eval(nrs_salvas)
        except: nrs_salvas = []
    elif not isinstance(nrs_salvas, list): nrs_salvas = []
    nrs = st.multiselect("NRs Adicionais:", sorted(list(set(LISTA_NRS_SELECAO + nrs_salvas))), default=nrs_salvas)
    sms_livre = st.text_area("Outras exigências:", value=dados_edit.get('sms_livre', ''))

with tab5:
    v_total_db = str(dados_edit.get('valor_total', '')).replace('R$', '').strip()
    val = st.text_input("Valor Global (R$):", value=v_total_db)
    
    v_siarcon_db = str(dados_edit.get('valor_siarcon', '')).replace('R$', '').strip()
    val_siarcon = st.text_input("Valor Faturamento SIARCON (R$):", value=v_siarcon_db)
    
    flag_fat_direto = st.checkbox("Opção de faturamento direto", value=dados_edit.get('flag_fat_direto', False))
    val_direto = ""
    if flag_fat_direto:
        v_direto_db = str(dados_edit.get('valor_direto', '')).replace('R$', '').strip()
        val_direto = st.text_input("Valor Previsto Faturamento Direto (R$):", value=v_direto_db)
        
    pgto = st.text_area("Condição Pagamento:", value=dados_edit.get('condicao_pgto', ''))
    obs = st.text_area("Obs Comerciais:", value=dados_edit.get('obs_gerais', ''))
    
    lista_st = ["Não Iniciado", "Engenharia", "Obras", "Suprimentos", "Finalizado"]
    st_at = mapa_fix.get(dados_edit.get('status', 'Não Iniciado'), dados_edit.get('status', 'Não Iniciado')) if 'mapa_fix' in locals() else dados_edit.get('status', 'Não Iniciado')
    status = st.selectbox("Status:", lista_st, index=lista_st.index(st_at) if st_at in lista_st else 0)

st.markdown("---")
dados = {
    '_id': dados_edit.get('_id'), 'disciplina': DISCIPLINA_ATUAL, 'cliente': cliente, 'obra': obra, 
    'fornecedor': forn, 'cnpj_fornecedor': cnpj, 'responsavel': resp_eng, 
    'resp_obras': resp_obras, 'resp_suprimentos': resp_sup, 'revisao': revisao, 'projetos_referencia': projetos_ref, 
    'resumo_escopo': resumo, 'itens_tecnicos': itens_tec, 'comentarios_itens': comentarios_novos, 
    'tecnico_livre': tec_livre, 'itens_qualidade': itens_qual, 'matriz': escolhas, 'nrs_selecionadas': nrs, 
    'sms_livre': sms_livre, 'valor_total': formatar_moeda(val), 'valor_siarcon': formatar_moeda(val_siarcon),
    'flag_fat_direto': flag_fat_direto, 'valor_direto': formatar_moeda(val_direto) if flag_fat_direto else "",
    'condicao_pgto': pgto, 'obs_gerais': obs, 'status': status, 'data_inicio': dados_edit.get('data_inicio', date.today().strftime("%Y-%m-%d"))
}

col_b1, col_b2 = st.columns(2)
with col_b1:
    if st.button("☁️ APENAS SALVAR NO DB"):
        if utils_db.registrar_projeto(dados):
            st.cache_data.clear()
            st.success("Salvo no banco de dados!")
        else:
            st.error("Erro ao salvar.")
with col_b2:
    if st.button("💾 SALVAR E PREPARAR DOCX", type="primary"):
        if utils_db.registrar_projeto(dados):
            st.cache_data.clear()
            st.success("Salvo! Clique no botão verde abaixo para baixar.")
            st.session_state[f'btn_docx_{DISCIPLINA_ATUAL}'] = True
        else:
            st.error("Erro ao salvar.")
    if st.session_state.get(f'btn_docx_{DISCIPLINA_ATUAL}', False):
        b = gerar_docx(dados)
        rev_nome = f"_{revisao.strip()}" if revisao.strip() and revisao.strip() != '-' else ""
        st.download_button(
            "📥 BAIXAR DOCX GERADO",
            b,
            file_name=f"Escopo_{DISCIPLINA_ATUAL}_{forn.strip() or 'Fornecedor'}{rev_nome}.docx"
        )
