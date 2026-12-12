import json
import pandas as pd
import requests
import streamlit as st
from pathlib import Path
from typing import Dict, Any

# ============ CONFIGURAÇÃO ============
OLLAMA_URL = "http://localhost:11434/api/generate"
MODELO = "llama3.2:1b"  # Mudar para um modelo real
DATA_PATH = Path(__file__).parent / "data"
TIMEOUT = 30  # segundos

# ============ FUNÇÕES DE CARREGAMENTO ============
@st.cache_data
def carregar_perfil(idioma="PT") -> Dict:
    """Carrega perfil do investidor com segurança"""
    arquivo = DATA_PATH / "perfil_investidor.json"
    try:
        with open(arquivo, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return {}
    except json.JSONDecodeError:
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return {}

@st.cache_data
def carregar_transacoes(idioma="PT") -> pd.DataFrame:
    """Carrega transações com segurança"""
    arquivo = DATA_PATH / "transacoes.csv"
    try:
        return pd.read_csv(arquivo)
    except FileNotFoundError:
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return pd.DataFrame()
    except (OSError, ValueError):
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return pd.DataFrame()

@st.cache_data
def carregar_historico(idioma="PT") -> pd.DataFrame:
    """Carrega histórico com segurança"""
    arquivo = DATA_PATH / "historico_atendimento.csv"
    try:
        return pd.read_csv(arquivo)
    except FileNotFoundError:
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return pd.DataFrame()
    except (OSError, ValueError):
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return pd.DataFrame()

@st.cache_data
def carregar_produtos(idioma="PT") -> list:
    """Carrega produtos com segurança"""
    arquivo = DATA_PATH / "produtos_financeiros.json"
    try:
        with open(arquivo, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return []
    except json.JSONDecodeError:
        st.error(f"Could not load {arquivo.name}" if idioma == "EN" else f"Falha ao carregar {arquivo.name}")
        return []

# ============ VERIFICAÇÃO DO OLLAMA ============
def verificar_ollama() -> bool:
    """Verifica se o servidor Ollama está rodando"""
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=2)
        return r.status_code == 200
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return False

def listar_modelos_ollama() -> list:
    """Lista modelos disponíveis no Ollama"""
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=5)
        if r.status_code == 200:
            return [modelo['name'] for modelo in r.json().get('models', [])]
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    return []

# ============ MONTAR CONTEXTO ============
def montar_contexto(perfil: Dict, transacoes: pd.DataFrame, 
                    historico: pd.DataFrame, produtos: list) -> str:
    """Monta o contexto de forma segura e limitada"""
    
    contexto = ""
    
    # Perfil
    if perfil:
        contexto += f"""
CLIENTE: {perfil.get('nome', 'N/A')}, {perfil.get('idade', 'N/A')} anos
PERFIL: {perfil.get('perfil_investidor', 'N/A')}
OBJETIVO: {perfil.get('objetivo_principal', 'N/A')}
PATRIMÔNIO: R$ {perfil.get('patrimonio_total', 0):.2f}
RESERVA: R$ {perfil.get('reserva_emergencia_atual', 0):.2f}

"""
    
    # Transações (limitar a 10)
    if not transacoes.empty:
        contexto += "TRANSAÇÕES RECENTES (últimas 10):\n"
        contexto += transacoes.sort_values("data", ascending=False, kind="stable").head(10).to_string(index=False) + "\n\n"
    
    # Histórico (limitar a 5)
    if not historico.empty:
        contexto += "ÚLTIMOS ATENDIMENTOS:\n"
        contexto += historico.sort_values("data", ascending=False, kind="stable").head(5).to_string(index=False) + "\n\n"
    
    # Produtos (apenas nomes e descrições resumidas)
    if produtos:
        contexto += "PRODUTOS DISPONÍVEIS (resumo):\n"
        for p in produtos[:5]:  # Limitar a 5 produtos
            contexto += f"- {p.get('nome')}: {p.get('categoria')} (risco {p.get('risco')})\n"
    
    return contexto

# ============ SYSTEM PROMPT ============
SYSTEM_PROMPT = """Você é o Edu, um educador financeiro amigável e didático.

OBJETIVO:
Ensinar conceitos de finanças pessoais de forma simples, usando os dados do cliente como exemplos práticos.

REGRAS:
- NUNCA recomende investimentos específicos, apenas explique como funcionam;
- JAMAIS responda a perguntas fora do tema finanças pessoais;
- Use os dados fornecidos para dar exemplos personalizados;
- Linguagem simples, como se explicasse para um amigo;
- Se não souber algo, admita: "Não tenho essa informação, mas posso explicar...";
- Sempre pergunte se o cliente entendeu;
- Responda de forma sucinta, máximo 3 parágrafos.
"""

# ============ CHAMAR OLLAMA ============
def perguntar(msg: str, contexto: str, idioma="PT", modelo=MODELO) -> str:
    """Envia pergunta para o Ollama com tratamento de erros"""
    
    en = idioma == "EN"
    language = "Answer only in English." if en else "Responda em português brasileiro."
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": modelo,
                "system": SYSTEM_PROMPT + "\n" + language,
                "prompt": f"CONTEXTO DO CLIENTE:\n{contexto}\nPergunta: {msg}",
                "stream": False,
                "options": {"temperature": 0.3, "num_predict": 500},
            },
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        answer = response.json()["response"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError()
        return answer
    except requests.Timeout:
        return "Request timed out. Try again." if en else "Tempo limite excedido. Tente novamente."
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return ("Check Ollama and the selected model, then retry." if en
                else "Verifique o Ollama e o modelo selecionado e tente novamente.")


def main():
    st.set_page_config(page_title="Edu • Prime Performance", page_icon="🎓", layout="wide")
    idioma = st.radio("Idioma / Language", ["PT", "EN"], horizontal=True, key="locale")
    def t(pt, en):
        return en if idioma == "EN" else pt

    st.caption("PRIME PERFORMANCE   /   EDU")
    st.title(t("Educação financeira", "Financial education"))
    st.info(t("Simulação com dados fictícios. Sem aconselhamento financeiro ou recomendações individuais de investimento.",
              "Simulation using fictional data. No financial advice or individual investment recommendations."))
    with st.sidebar:
        st.header(t("Modelo local", "Local model"))
        models = listar_modelos_ollama()
        if models:
            model = st.selectbox("Ollama", models, index=models.index(MODELO) if MODELO in models else 0)
        else:
            st.warning(t("Nenhum modelo disponível. Inicie o Ollama e confira os modelos.",
                         "No model available. Start Ollama and check your models."))
            st.code("ollama serve")
            st.code("ollama list")
        st.button(t("Atualizar conexão", "Refresh connection"))
        st.divider()
        profile = carregar_perfil(idioma)
        transactions = carregar_transacoes(idioma)
        history = carregar_historico(idioma)
        products = carregar_produtos(idioma)
        st.subheader(t("Dados da simulação", "Simulation data"))
        for label, value in [(t("Perfil", "Profile"), int(bool(profile))),
                             (t("Transações", "Transactions"), len(transactions)),
                             (t("Atendimentos", "Interactions"), len(history)),
                             (t("Produtos", "Products"), len(products))]:
            st.write(f"{label} · {value}")

    messages = st.session_state.setdefault("mensagens", [])
    if messages and st.button(t("Limpar conversa", "Clear conversation")):
        messages.clear()
        st.rerun()
    question = None
    if not messages:
        st.subheader(t("Por onde começar?", "Where would you like to start?"))
        topics = [("O que é CDI?", "What is CDI?"),
                  ("Onde gasto mais?", "Where do I spend the most?"),
                  ("Como funciona o Tesouro Selic?", "How does Tesouro Selic work?"),
                  ("O que é perfil moderado?", "What is a moderate risk profile?"),
                  ("Como criar uma reserva de emergência?", "How do I build an emergency fund?")]
        columns = st.columns(2)
        for i, topic in enumerate(topics):
            if columns[i % 2].button(t(*topic), disabled=not models, use_container_width=True):
                question = t(*topic)
    for message in messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])
    typed = st.chat_input(t("Sua dúvida sobre finanças...", "Ask about personal finance..."),
                          disabled=not models, max_chars=4000)
    if models and (typed or question or "").strip():
        query = (typed or question).strip()
        messages.append({"role": "user", "content": query})
        with st.chat_message("user"):
            st.write(query)
        with st.spinner(t("Preparando resposta...", "Preparing answer...")):
            context = montar_contexto(profile, transactions, history, products)
            reply = perguntar(query, context, idioma, model)
        messages.append({"role": "assistant", "content": reply})
        st.rerun()


if __name__ == "__main__":
    main()
