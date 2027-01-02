"""PixelRoom AI Document Assistant v0.3."""

from pathlib import Path

import streamlit as st

from assistant import components as ui
from assistant.ai import TARGET_LANGUAGES, AIError, Request, run_request
from assistant.documents import FILE_TYPES, MAX_FILE_MB, DocumentError, load_document
from assistant.theme import apply_theme

ACTIONS = {
    "Summarize": "Get the main points in a short text.",
    "Explain": "Understand the document in plain language.",
    "Translate": "Read the document in another language.",
    "Ask Questions": "Get an answer from the document.",
}


def go_to(screen: str) -> None:
    st.switch_page(SCREENS[screen])


def require(*names: str) -> None:
    """Return to the start when a screen is opened without the data it needs."""
    if any(name not in st.session_state for name in names):
        go_to("welcome")


def start_request(action: str, detail: str = "") -> None:
    st.session_state.request = Request(action, detail)
    st.session_state.pop("response", None)
    go_to("response")


def welcome_screen() -> None:
    ui.brand()
    ui.heading("AI Document Assistant", "Welcome. Upload a document and get help to understand it.")
    if error := st.session_state.pop("upload_error", None):
        st.error(error)
    # A new key gives an empty upload area after a file that could not be used.
    attempt = st.session_state.setdefault("upload_attempt", 0)
    with st.container(key="upload"):
        uploaded = st.file_uploader(
            "Upload document", key=f"file_{attempt}", type=list(FILE_TYPES),
            max_upload_size=MAX_FILE_MB, label_visibility="collapsed",
        )
    if uploaded is None:
        return
    try:
        with st.spinner("Reading your document"):
            document = load_document(uploaded.name, uploaded.getvalue())
    except DocumentError as error:
        st.session_state.upload_error = str(error)
        st.session_state.upload_attempt = attempt + 1
        st.rerun()
    st.session_state.document = document
    go_to("document")


def document_screen() -> None:
    require("document")
    ui.brand()
    ui.heading("Document uploaded", "Check that this is the right document, then continue.")
    ui.document_card(st.session_state.document)
    if st.button("Continue", type="primary", width="stretch"):
        go_to("actions")


def actions_screen() -> None:
    require("document")
    ui.brand()
    ui.heading("What do you want to do?", f"Choose what the AI should do with {st.session_state.document.name}.")
    selected = None
    with st.container(key="action_grid"):
        for title, description in ACTIONS.items():
            if ui.action_card(title, description):
                selected = title
    if selected == "Translate":
        translate_dialog()
    elif selected == "Ask Questions":
        question_dialog()
    elif selected:
        start_request(selected)


@st.dialog("Translate")
def translate_dialog() -> None:
    with st.form("translate_form"):
        language = st.selectbox("Translate to", TARGET_LANGUAGES, index=None, placeholder="Choose a language")
        submitted = st.form_submit_button("Translate", type="primary", width="stretch")
    if submitted and language:
        start_request("Translate", language)
    elif submitted:
        st.error("Choose a language first.")


@st.dialog("Ask Questions")
def question_dialog() -> None:
    with st.form("question_form"):
        question = st.text_area("Your question", placeholder="For example: When do I need to reply?", max_chars=1000)
        submitted = st.form_submit_button("Ask", type="primary", width="stretch")
    if submitted and question.strip():
        start_request("Ask Questions", question.strip())
    elif submitted:
        st.error("Write a question first.")


def response_screen() -> None:
    require("document", "request")
    document, request = st.session_state.document, st.session_state.request
    ui.brand()
    ui.heading(request.action, request.detail or document.name)

    if "response" not in st.session_state:
        try:
            with st.container(key="loading"), st.spinner("Working on your document. This can take a minute."):
                st.session_state.response = run_request(document, request)
        except AIError as error:
            st.error(str(error))
            st.button("Try again", type="primary", width="stretch")
            new_analysis_button("secondary")
            return
        st.rerun()

    response = st.session_state.response
    title = f"{request.action}: {document.name}"
    text = ui.response_text(title, response)
    ui.response_card(response)
    with st.container(key="response_buttons"):
        ui.browser_button("Copy", title, text)
        st.download_button(
            "Save",
            text.encode("utf-8-sig"),
            file_name=f"{Path(document.name).stem} - {request.action}.txt",
            mime="text/plain",
            key="save",
            on_click="ignore",
            width="stretch",
        )
        ui.browser_button("Share", title, text)
        new_analysis_button("primary")


def new_analysis_button(kind: str) -> None:
    if st.button("New Analysis", key="new_analysis", type=kind, width="stretch"):
        for name in ("document", "request", "response"):
            st.session_state.pop(name, None)
        go_to("welcome")


st.set_page_config(page_title="AI Document Assistant", page_icon=":material/description:", layout="centered")
apply_theme()

# Separate pages make the browser's Back button work between the four screens.
SCREENS = {
    "welcome": st.Page(welcome_screen, title="AI Document Assistant", url_path="welcome", default=True),
    "document": st.Page(document_screen, title="Document uploaded", url_path="document"),
    "actions": st.Page(actions_screen, title="Choose action", url_path="actions"),
    "response": st.Page(response_screen, title="AI response", url_path="response"),
}
st.navigation(list(SCREENS.values()), position="hidden").run()
