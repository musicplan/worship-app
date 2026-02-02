import streamlit as st
import streamlit_authenticator as stauth
import dropbox
import json
import requests
from urllib3.exceptions import InsecureRequestWarning

# --- CONFIGURACOES ---
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)
DROPBOX_TOKEN = st.secrets["DROPBOX_TOKEN"]

def get_dbx():
    session = requests.Session()
    session.verify = False 
    return dropbox.Dropbox(DROPBOX_TOKEN, session=session)

dbx = get_dbx()

def load_data(path, default):
    try:
        _, res = dbx.files_download(path)
        return json.loads(res.content)
    except: return default

def save_data(data, path):
    dbx.files_upload(json.dumps(data, indent=4).encode('utf-8'), path, mode=dropbox.files.WriteMode.overwrite)

def upload_file(f, path, name):
    dbx.files_upload(f.read(), f"/{path}/{name}", mode=dropbox.files.WriteMode.overwrite)

# --- AUTH ---
auth_config = load_data("/config/credentials.json", {'credentials': {'usernames': {}}, 'cookie': {'expiry_days': 30, 'key': 'key_church', 'name': 'auth_church'}})

if not auth_config['credentials']['usernames']:
    auth_config['credentials']['usernames']['admin'] = {
        'name': 'Admin',
        'password': stauth.Hasher.hash('admin123'),
        'email': 'admin@admin.com',
        'instrumento': 'Lider'
    }
    save_data(auth_config, "/config/credentials.json")

authenticator = stauth.Authenticate(
    auth_config['credentials'],
    auth_config['cookie']['name'],
    auth_config['cookie']['key'],
    auth_config['cookie']['expiry_days']
)

# --- APP ---
st.set_page_config(page_title="Louvor", layout="wide")

# CORRECAO DO LOGIN: Agora ele nao retorna valores, ele os salva no session_state
authenticator.login(location='main')

# Verificamos o status via st.session_state
if st.session_state["authentication_status"]:
    authenticator.logout('Sair', 'sidebar')
    st.sidebar.write(f"Bem-vindo, {st.session_state['name']}")
    
    menu = ["Escalas", "Repertorio", "Admin"]
    choice = st.sidebar.selectbox("Menu", menu)

    if choice == "Escalas":
        st.header("Escalas")
        for e in load_data("/config/escalas.json", []):
            with st.expander(f"Data: {e['data']}"):
                st.write(f"**Equipe:** {', '.join(e['equipe'])}")
                st.write(f"**Musicas:** {', '.join(e['musicas'])}")

    elif choice == "Repertorio":
        st.header("Repertorio")
        try:
            folder = dbx.files_list_folder('/repertorio').entries
            musicas = [f.name for f in folder]
            sel = st.selectbox("Musica", musicas)
            if sel:
                info = load_data(f"/repertorio/{sel}/info.json", {})
                if info.get('yt'): st.video(info['yt'])
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("Baixar PDF"):
                        _, r = dbx.files_download(f"/repertorio/{sel}/cifra.pdf")
                        st.download_button("Salvar PDF", r.content, f"{sel}.pdf")
                with c2:
                    try:
                        _, r = dbx.files_download(f"/repertorio/{sel}/guia.mp3")
                        st.audio(r.content)
                    except: st.write("Sem audio")
        except: st.warning("Vazio")

    elif choice == "Admin":
        if st.session_state["username"] == "admin":
            t1, t2, t3 = st.tabs(["Membros", "Upload", "Escala"])
            with t1:
                with st.form("cad"):
                    login_input = st.text_input("Login")
                    nome_input = st.text_input("Nome")
                    senha_input = st.text_input("Senha", type="password")
                    if st.form_submit_button("Salvar"):
                        h = stauth.Hasher.hash(senha_input)
                        auth_config['credentials']['usernames'][login_input] = {'name': nome_input, 'password': h, 'email': '', 'instrumento': ''}
                        save_data(auth_config, "/config/credentials.json")
                        st.success("Cadastrado!")

            with t2:
                m_nome = st.text_input("Nome Musica")
                m_link = st.text_input("Youtube Link")
                pdf = st.file_uploader("PDF", type="pdf")
                mp3 = st.file_uploader("MP3", type="mp3")
                if st.button("Enviar"):
                    p = f"repertorio/{m_nome.replace(' ','_')}"
                    if pdf: upload_file(pdf, p, "cifra.pdf")
                    if mp3: upload_file(mp3, p, "guia.mp3")
                    save_data({"yt": m_link}, f"/{p}/info.json")
                    st.success("Enviado!")

            with t3:
                data_esc = st.date_input("Data")
                members = [u['name'] for u in auth_config['credentials']['usernames'].values()]
                eq = st.multiselect("Equipe", members)
                try:
                    mus = [f.name for f in dbx.files_list_folder('/repertorio').entries]
                    rep = st.multiselect("Musicas", mus)
                    if st.button("Criar"):
                        esc = load_data("/config/escalas.json", [])
                        esc.append({"data": str(data_esc), "equipe": eq, "musicas": rep})
                        save_data(esc, "/config/escalas.json")
                        st.success("Criado!")
                except: st.error("Sem musicas")
        else: st.error("Apenas Admin")

elif st.session_state["authentication_status"] is False:
    st.error("Usuário ou senha incorretos")
elif st.session_state["authentication_status"] is None:

    st.info("Por favor, faça o login.")
