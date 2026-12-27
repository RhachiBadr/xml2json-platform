"""Interface web Streamlit : consomme l'API par le client Python.

Lancement : streamlit run src/xml2json/ui/app.py
"""
from __future__ import annotations

import json
import tempfile
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import streamlit as st

from xml2json.sdk import (
    ApiError,
    StreamInterruptedError,
    ValidationReport,
    Xml2JsonClient,
    Xml2JsonClientError,
)
from xml2json.ui.helpers import (
    build_options,
    format_size,
    issues_to_rows,
    json_download_name,
    should_preview,
    status_badge,
)
from xml2json.ui.styles import CSS

st.set_page_config(page_title="XML vers JSON", layout="wide")
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


@st.cache_resource
def get_client(base_url: str) -> Xml2JsonClient:
    return Xml2JsonClient(base_url, timeout=300.0)


def service_is_up(client: Xml2JsonClient) -> bool:
    try:
        client.health()
    except Xml2JsonClientError:
        return False
    return True


def write_inputs(directory: str, xml_bytes: bytes, schema_file: Any) -> tuple[Path, Path | None]:
    """Écrit les fichiers envoyés dans un dossier temporaire (supprimé ensuite)."""
    xml_path = Path(directory) / "document.xml"
    xml_path.write_bytes(xml_bytes)
    schema_path = None
    if schema_file is not None:
        schema_path = Path(directory) / Path(schema_file.name).name
        schema_path.write_bytes(schema_file.getvalue())
    return xml_path, schema_path


def show_api_error(exc: ApiError) -> None:
    st.error(f"{exc.message} (code : {exc.code})")
    issues = exc.details.get("issues")
    if issues:
        st.dataframe(
            [
                {
                    "gravité": i["severity"],
                    "ligne": i["line"],
                    "colonne": i["column"],
                    "message": i["message"],
                }
                for i in issues
            ]
        )
    elif "line" in exc.details:
        st.caption(f"Ligne {exc.details['line']}, colonne {exc.details.get('column', 0)}")


def render_report(report: ValidationReport) -> None:
    if report.is_valid:
        st.success("Document valide.")
        return
    st.error(f"Document invalide : {len(report.issues)} problème(s) listé(s).")
    st.dataframe(issues_to_rows(report))
    if report.truncated:
        st.warning("Le rapport est tronqué : seuls les premiers problèmes sont listés.")


def render_result(saved: dict[str, Any]) -> None:
    response = saved["response"]
    validation = response.validation

    duration, size, status = st.columns(3)
    duration.metric("Durée", f"{response.duration_ms:.1f} ms")
    size.metric("Taille du document", format_size(response.input_bytes))
    if validation is None:
        status.metric("Validation", "Non demandée")
    else:
        status.metric("Validation", "Valide" if validation.is_valid else "Invalide")
    if validation is not None and not validation.is_valid:
        render_report(validation)

    if should_preview(response.input_bytes):
        left, right = st.columns(2)
        with left, st.container(border=True):
            st.markdown("**XML**")
            st.code(saved["xml"].decode("utf-8", errors="replace"), language="xml")
        with right, st.container(border=True):
            st.markdown("**JSON**")
            st.json(response.data, expanded=True)
    else:
        st.info("Document volumineux : aperçu désactivé. Téléchargez le résultat.")

    st.download_button(
        "Télécharger le JSON",
        data=json.dumps(response.data, ensure_ascii=False, indent=2),
        file_name=json_download_name(saved["name"]),
        mime="application/json",
    )


def run_stream(
    client: Xml2JsonClient,
    path: Path,
    record_tag: str,
    options: dict[str, Any],
    preview_size: int,
    output: str,
) -> None:
    if not path.is_file():
        st.error("Fichier introuvable : vérifiez le chemin.")
        return

    counter = st.empty()
    preview: list[Any] = []
    count = 0
    started = time.perf_counter()
    sink = open(output, "w", encoding="utf-8") if output else nullcontext()

    with sink as out:
        try:
            for record in client.stream_records(path, record_tag, options=options):
                count += 1
                if len(preview) < preview_size:
                    preview.append(record)
                if out is not None:
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                if count % 5000 == 0:
                    counter.info(f"{count} enregistrements traités...")
        except StreamInterruptedError as exc:
            st.warning(f"Flux interrompu après {count} enregistrements : {exc.message}")
        except ApiError as exc:
            show_api_error(exc)
            return
        except Xml2JsonClientError as exc:
            st.error(str(exc))
            return

    counter.empty()
    elapsed = time.perf_counter() - started
    col_count, col_time = st.columns(2)
    col_count.metric("Enregistrements", count)
    col_time.metric("Durée", f"{elapsed:.1f} s")
    if output:
        st.caption(f"Résultat écrit dans {output}")
    with st.container(border=True):
        st.markdown("**Aperçu**")
        st.json(preview)


# --- Barre latérale ------------------------------------------------------------

with st.sidebar:
    st.header("Connexion")
    base_url = st.text_input("URL de l'API", value="http://127.0.0.1:8000")
    client = get_client(base_url)
    connected = service_is_up(client)
    st.markdown(status_badge(connected), unsafe_allow_html=True)
    if not connected:
        st.caption("Démarrez le serveur : uvicorn xml2json.api.main:app")

    st.header("Schéma")
    schema_file = st.file_uploader("XSD ou DTD (facultatif)", type=["xsd", "dtd"])
    strict = st.checkbox(
        "Mode strict",
        disabled=schema_file is None,
        help="Refuse la conversion si le document ne respecte pas le schéma.",
    )

    with st.expander("Options de conversion"):
        attr_prefix = st.text_input("Préfixe des attributs", value="@")
        text_key = st.text_input("Clé du texte", value="#text")
        namespace_mode = st.selectbox("Espaces de noms", ["prefix", "uri", "strip"])
        empty_as = st.selectbox("Éléments vides", ["null", "empty_string", "empty_object"])
        force_list_text = st.text_input(
            "Forcer des listes", help="Noms d'éléments séparés par des virgules."
        )

options = build_options(
    attr_prefix=attr_prefix,
    text_key=text_key,
    namespace_mode=namespace_mode,
    empty_as=empty_as,
    force_list_text=force_list_text,
)

# --- Contenu principal ---------------------------------------------------------

st.title("XML vers JSON")
st.markdown(
    '<p class="subtitle">Conversion et validation de documents XML (XSD, DTD) vers JSON.</p>',
    unsafe_allow_html=True,
)

tab_convert, tab_validate, tab_stream = st.tabs(["Convertir", "Valider", "Gros fichiers (flux)"])

with tab_convert:
    xml_name, xml_bytes = "document.xml", None
    with st.container(border=True):
        source = st.radio("Source du document", ["Fichier", "Texte collé"], horizontal=True)
        if source == "Fichier":
            uploaded = st.file_uploader("Document XML", type=["xml"], key="convert_file")
            if uploaded is not None:
                xml_name, xml_bytes = uploaded.name, uploaded.getvalue()
        else:
            pasted = st.text_area("Contenu XML", height=220, key="convert_text")
            if pasted.strip():
                xml_bytes = pasted.encode("utf-8")
        convert_clicked = st.button("Convertir", type="primary", disabled=xml_bytes is None)

    if convert_clicked:
        try:
            with st.spinner("Conversion en cours..."):
                with tempfile.TemporaryDirectory() as directory:
                    xml_path, schema_path = write_inputs(directory, xml_bytes, schema_file)
                    response = client.convert_file(
                        xml_path, schema_path=schema_path, options=options, strict=strict
                    )
            st.session_state["result"] = {"name": xml_name, "xml": xml_bytes, "response": response}
        except ApiError as exc:
            st.session_state.pop("result", None)
            show_api_error(exc)
        except Xml2JsonClientError as exc:
            st.session_state.pop("result", None)
            st.error(str(exc))

    if "result" in st.session_state:
        render_result(st.session_state["result"])
    elif xml_bytes is None:
        st.caption("Chargez un fichier XML ou collez du texte pour commencer.")

with tab_validate:
    with st.container(border=True):
        if schema_file is None:
            st.info("Choisissez d'abord un schéma XSD ou DTD dans la barre latérale.")
        to_validate = st.file_uploader("Document XML à valider", type=["xml"], key="validate_file")
        validate_clicked = st.button(
            "Valider", type="primary", disabled=to_validate is None or schema_file is None
        )

    if validate_clicked:
        try:
            with tempfile.TemporaryDirectory() as directory:
                xml_path, schema_path = write_inputs(directory, to_validate.getvalue(), schema_file)
                report = client.validate_file(xml_path, schema_path)
            render_report(report)
        except ApiError as exc:
            show_api_error(exc)
        except Xml2JsonClientError as exc:
            st.error(str(exc))

with tab_stream:
    with st.container(border=True):
        st.caption(
            "Lecture en flux d'un fichier volumineux, un enregistrement à la fois, avec une "
            "mémoire constante. Les options de la barre latérale s'appliquent. L'interface doit "
            "tourner sur la machine qui possède le fichier."
        )
        col_path, col_tag = st.columns([3, 1])
        path_text = col_path.text_input("Chemin du fichier XML", placeholder=r"D:\dossier\gros.xml")
        record_tag = col_tag.text_input("Élément enregistrement", placeholder="product")
        col_out, col_preview = st.columns([3, 1])
        output_text = col_out.text_input("Exporter en NDJSON vers (facultatif)")
        preview_size = col_preview.number_input("Aperçu", min_value=1, max_value=100, value=5)
        ready = bool(path_text.strip() and record_tag.strip())
        launch = st.button("Lancer le flux", type="primary", disabled=not ready)

    if launch:
        run_stream(
            client,
            Path(path_text.strip()),
            record_tag.strip(),
            options,
            int(preview_size),
            output_text.strip(),
        )