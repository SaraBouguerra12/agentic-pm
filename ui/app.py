import os

import streamlit as st
from api_client import ApiClient, ApiError

API_URL = os.environ.get("API_URL", "http://api:8000")
ACCEPTED_TYPES = ["md", "markdown", "txt", "docx", "pdf"]

st.set_page_config(page_title="Agentic Project Management", page_icon="🗂️", layout="wide")


def get_client() -> ApiClient:
    if "client" not in st.session_state:
        st.session_state.client = ApiClient(API_URL)
    return st.session_state.client


def handle_error(error: ApiError, client: ApiClient) -> None:
    """Show an API error; an expired session sends the user back to the login page."""
    if error.status == 401:
        client.logout()
        st.rerun()
    st.error(error.detail)


# -- login -----------------------------------------------------------------


def login_view(client: ApiClient) -> None:
    st.title("🗂️ Agentic Project Management")
    st.caption("Turn a client specification into a Scrum backlog.")
    login_tab, register_tab = st.tabs(["Log in", "Register"])

    with login_tab, st.form("login_form"):
        username = st.text_input("Username", key="login_username")
        password = st.text_input("Password", type="password", key="login_password")
        if st.form_submit_button("Log in"):
            try:
                client.login(username, password)
            except ApiError as error:
                st.error(error.detail)
            else:
                st.rerun()

    with register_tab, st.form("register_form"):
        username = st.text_input("Choose a username", key="register_username")
        password = st.text_input(
            "Choose a password (at least 8 characters)", type="password", key="register_password"
        )
        if st.form_submit_button("Create account"):
            try:
                client.register(username, password)
                client.login(username, password)
            except ApiError as error:
                st.error(error.detail)
            else:
                st.rerun()


# -- sidebar ---------------------------------------------------------------


def sidebar(client: ApiClient) -> dict | None:
    """Render the sidebar and return the selected thread, if any."""
    with st.sidebar:
        st.markdown(f"**{client.username}**")
        if st.button("Log out"):
            client.logout()
            st.session_state.pop("active_thread", None)
            st.rerun()
        st.divider()

        with st.form("new_thread_form", clear_on_submit=True):
            title = st.text_input("New thread", placeholder="Project name", key="new_thread_title")
            if st.form_submit_button("Create thread") and title.strip():
                try:
                    created = client.create_thread(title.strip())
                except ApiError as error:
                    handle_error(error, client)
                else:
                    st.session_state.active_thread = created["id"]
                    st.rerun()

        try:
            threads = client.list_threads()
        except ApiError as error:
            handle_error(error, client)
            return None
        if not threads:
            st.info("Create a thread to start.")
            return None

        ids = [t["id"] for t in threads]
        titles = {t["id"]: t["title"] for t in threads}
        current = st.session_state.get("active_thread")
        index = ids.index(current) if current in ids else 0
        selected = st.radio(
            "Threads", ids, index=index, format_func=lambda i: titles[i], key="thread_picker"
        )
        st.session_state.active_thread = selected

        with st.expander("Delete this thread"):
            confirmed = st.checkbox("I understand this deletes the conversation and documents")
            if st.button("Delete", disabled=not confirmed):
                try:
                    client.delete_thread(selected)
                except ApiError as error:
                    handle_error(error, client)
                else:
                    st.session_state.pop("active_thread", None)
                    st.rerun()
    return next(t for t in threads if t["id"] == selected)


# -- thread ----------------------------------------------------------------


def documents_panel(client: ApiClient, thread: dict) -> None:
    with st.expander("Specification documents", expanded=not thread.get("project_id")):
        try:
            documents = client.list_documents(thread["id"])
        except ApiError as error:
            handle_error(error, client)
            return
        for document in documents:
            st.markdown(f"📄 **{document['filename']}** — {document['chunks']} sections")
        if not documents:
            st.caption("No document yet. Upload a specification to ask questions about it.")

        uploaded = st.file_uploader(
            "Upload a specification (Markdown, Word or PDF, up to 10 MB)",
            type=ACCEPTED_TYPES,
            key=f"uploader_{thread['id']}",
        )
        done = st.session_state.setdefault("uploaded_files", set())
        if uploaded is not None and (thread["id"], uploaded.file_id) not in done:
            with st.spinner("Reading and indexing the document..."):
                try:
                    result = client.upload(thread["id"], uploaded.name, uploaded.getvalue())
                except ApiError as error:
                    handle_error(error, client)
                else:
                    done.add((thread["id"], uploaded.file_id))
                    st.success(f"Indexed {result['filename']} ({result['chunks']} sections).")
                    st.rerun()


def show_sources(sources: list[dict]) -> None:
    with st.expander(f"Sources ({len(sources)})"):
        for source in sources:
            where = " > ".join(source["path"])
            st.markdown(f"- **{source['section'] or '-'}** {where} (score {source['score']})")


def answer(client: ApiClient, thread_id: str, prompt: str) -> None:
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        status = st.status("Starting...", expanded=False)
        sources: list[dict] = []
        errors: list[str] = []

        def tokens():
            for event in client.stream_chat(thread_id, prompt):
                if event["type"] == "status":
                    status.update(label=event["message"])
                elif event["type"] == "sources":
                    sources.extend(event["sources"])
                elif event["type"] == "token":
                    yield event["text"]
                elif event["type"] == "error":
                    errors.append(event["message"])

        try:
            st.write_stream(tokens())
        except ApiError as error:
            status.update(label="Failed", state="error")
            handle_error(error, client)
            return
        if errors:
            status.update(label="Failed", state="error")
            st.error(errors[0])
        else:
            status.update(label="Done", state="complete")
        if sources:
            show_sources(sources)


def thread_view(client: ApiClient, thread: dict) -> None:
    st.header(thread["title"])
    documents_panel(client, thread)

    try:
        history = client.list_messages(thread["id"])
    except ApiError as error:
        handle_error(error, client)
        return
    for message in history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask a question about your specification")
    if prompt:
        answer(client, thread["id"], prompt)


# -- entry point -----------------------------------------------------------

client = get_client()
if not client.logged_in:
    login_view(client)
else:
    active = sidebar(client)
    if active is None:
        st.title("🗂️ Agentic Project Management")
        st.write("Create a thread in the sidebar, then upload your specification.")
    else:
        thread_view(client, active)
