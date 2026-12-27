"""Feuille de style de l'interface (CSS injecté dans la page Streamlit)."""

CSS = """
/* Conteneur principal : moins de marge en haut, largeur de lecture confortable */
.block-container, [data-testid="stMainBlockContainer"] {
    padding-top: 2.2rem;
    max-width: 1180px;
}

/* Titres plus sobres */
h1 { font-size: 1.9rem !important; font-weight: 650 !important; letter-spacing: -0.01em; }
h2, h3 { font-weight: 600 !important; }

/* Onglets et boutons */
button[data-baseweb="tab"] { font-weight: 600; }
.stButton > button, .stDownloadButton > button {
    border-radius: 8px;
    font-weight: 600;
    padding: 0.45rem 1.2rem;
}

/* Barre latérale compacte */
[data-testid="stSidebar"] h2 { font-size: 1.05rem; margin-top: 0.4rem; }

/* Sous-titre et pastille d'état du service */
.subtitle { color: #64748B; margin: -0.4rem 0 1.4rem 0; }
.status { display: inline-flex; align-items: center; gap: 0.45rem; font-size: 0.9rem; }
.status .dot { width: 0.6rem; height: 0.6rem; border-radius: 50%; display: inline-block; }
.status.ok .dot { background: #16A34A; }
.status.ko .dot { background: #DC2626; }
"""