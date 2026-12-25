import streamlit as st
import streamlit.components.v1 as components
import uuid
import json
import hashlib
import html

from src.processor import PDFProcessor
from src.embedding import EmbeddingManager
from src.chat import ChatManager
from src.config import Config


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="DocuChat AI",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background: #0b0e14;
    color: #e5e7eb;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2rem;
    max-width: 100%;
}

[data-testid="stSidebar"] {
    background: #10141d;
    border-right: 1px solid #242a36;
}

h1, h2, h3, h4 {
    color: #f3f4f6 !important;
}

p {
    color: #aab2c0;
}

.stButton > button {
    background: #1b2230;
    color: #e5e7eb;
    border: 1px solid #30394a;
    border-radius: 10px;
    transition: 0.2s;
}

.stButton > button:hover {
    background: #293449;
    border-color: #8292ff;
    color: white;
}

.stTextInput input {
    background: #151b26;
    color: white;
    border: 1px solid #30394a;
    border-radius: 10px;
}

.stFileUploader {
    background: #151b26;
    border: 1px dashed #596780;
    border-radius: 14px;
}

.stChatInput textarea {
    background: #171d29;
    color: white;
}

[data-testid="stMetric"] {
    background: #151b26;
    border: 1px solid #293244;
    border-radius: 14px;
    padding: 15px;
}

[data-testid="stMetricValue"] {
    color: #a5b4fc;
}

.brand {
    font-size: 25px;
    font-weight: 800;
    color: white;
    letter-spacing: -1px;
}

.brand span {
    color: #8b9cff;
}

.tagline {
    font-size: 11px;
    color: #778196;
    letter-spacing: 1.5px;
}

.section-label {
    color: #8490a5;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.5px;
    margin-top: 20px;
    margin-bottom: 10px;
}

.hero {
    background: linear-gradient(135deg, #19243b, #171a2d 60%, #24203e);
    border: 1px solid #343c5d;
    border-radius: 20px;
    padding: 30px;
    margin-bottom: 20px;
}

.hero-title {
    font-size: 30px;
    font-weight: 800;
    color: white;
}

.hero-text {
    font-size: 13px;
    color: #aeb8d2;
}

.badge {
    display: inline-block;
    background: #243a35;
    color: #7ee0b5;
    padding: 5px 10px;
    border-radius: 20px;
    font-size: 11px;
    font-weight: 600;
}

.doc-card {
    background: #171e2b;
    border: 1px solid #30394a;
    border-radius: 12px;
    padding: 12px;
    margin-bottom: 10px;
}

.doc-name {
    color: #e6eaf2;
    font-size: 13px;
    font-weight: 600;
    word-break: break-word;
}

.doc-meta {
    color: #8490a5;
    font-size: 11px;
    margin-top: 5px;
}

.source-label {
    color: #a5b4fc;
    font-weight: 700;
    font-size: 12px;
}

.empty-state {
    text-align: center;
    padding: 35px 15px;
    background: #111722;
    border: 1px dashed #343e52;
    border-radius: 16px;
}

.empty-icon {
    font-size: 35px;
}

.empty-title {
    font-size: 18px;
    font-weight: 700;
    color: white;
}

.empty-text {
    font-size: 12px;
    color: #8994a8;
}

hr {
    border-color: #283142;
}

footer {
    visibility: hidden;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# SESSION STATE
# =========================================================

def initialize_session_state():

    defaults = {
        "chats": {},
        "active_chat": None,
        "file_documents": {},
        "documents": [],
        "processor": None,
        "embedding_manager": None
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value

    if st.session_state.processor is None:
        st.session_state.processor = PDFProcessor()

    if st.session_state.embedding_manager is None:
        st.session_state.embedding_manager = EmbeddingManager()

    if not Config.is_valid():

        st.error(
            "Missing API key. Please configure your Groq API key "
            "in your .env file or deployment secrets."
        )

        return False

    if not st.session_state.chats:
        create_new_chat()

    return True


# =========================================================
# CHAT MANAGEMENT
# =========================================================

def create_new_chat():

    chat_id = str(uuid.uuid4())

    chat_manager = ChatManager(Config.GROQ_API_KEY)

    retriever = st.session_state.embedding_manager.retriever

    if retriever:
        chat_manager.set_retriever(retriever)

    st.session_state.chats[chat_id] = {
        "name": "New Chat",
        "messages": [],
        "chat_manager": chat_manager
    }

    st.session_state.active_chat = chat_id


def delete_chat(chat_id):

    if chat_id not in st.session_state.chats:
        return

    del st.session_state.chats[chat_id]

    if st.session_state.active_chat == chat_id:
        st.session_state.active_chat = None

    if not st.session_state.chats:
        create_new_chat()


def rename_chat(chat_id, new_name):

    if new_name.strip():
        st.session_state.chats[chat_id]["name"] = new_name.strip()


# =========================================================
# RETRIEVER MANAGEMENT
# =========================================================

def update_all_chat_retrievers():

    retriever = st.session_state.embedding_manager.retriever

    for chat in st.session_state.chats.values():

        if retriever:
            chat["chat_manager"].set_retriever(retriever)

        else:
            # Avoid calling set_retriever(None), because your
            # current ChatManager does not handle None.
            chat["chat_manager"].chain = None


# =========================================================
# FILE IDENTIFICATION
# =========================================================

def get_file_id(file):

    file.seek(0)

    file_bytes = file.getvalue()

    file_hash = hashlib.sha256(file_bytes).hexdigest()

    file.seek(0)

    return file_hash


# =========================================================
# PDF PROCESSING
# =========================================================

def process_documents(uploaded_files):

    try:

        with st.spinner("Extracting text and building FAISS index..."):

            existing_files = st.session_state.file_documents.copy()

            new_files = {}

            # Process newly uploaded files temporarily.

            for file in uploaded_files:

                file_id = get_file_id(file)

                if file_id in existing_files:
                    continue

                file.seek(0)

                extracted_docs = (
                    st.session_state.processor.process_document(file)
                )

                if extracted_docs:
                    new_files[file_id] = {
                        "name": file.name,
                        "size": file.size,
                        "documents": extracted_docs
                    }

            # Combine existing and newly processed documents.

            updated_files = {
                **existing_files,
                **new_files
            }

            all_documents = []

            for file_info in updated_files.values():
                all_documents.extend(file_info["documents"])

            if not all_documents:

                st.warning("No text chunks were extracted.")
                return False

            # Build new index before committing the state.

            success = (
                st.session_state.embedding_manager.create_embeddings(
                    all_documents
                )
            )

            if not success:

                st.error("Failed to create FAISS embeddings.")
                return False

            # Commit only after successful embedding creation.

            st.session_state.file_documents = updated_files

            st.session_state.documents = all_documents

            update_all_chat_retrievers()

            st.success(
                f"Successfully indexed {len(all_documents)} chunks!"
            )

            return True

    except Exception as e:

        st.error(f"PDF processing error: {str(e)}")

        return False


# =========================================================
# DELETE INDIVIDUAL PDF
# =========================================================

def delete_document(file_id):

    if file_id not in st.session_state.file_documents:
        return

    remaining_files = {
        key: value
        for key, value in st.session_state.file_documents.items()
        if key != file_id
    }

    remaining_documents = []

    for file_info in remaining_files.values():
        remaining_documents.extend(file_info["documents"])

    # Rebuild index before committing deletion.

    if remaining_documents:

        success = (
            st.session_state.embedding_manager.create_embeddings(
                remaining_documents
            )
        )

        if not success:

            st.error(
                "Failed to rebuild FAISS index. "
                "The document has not been deleted."
            )

            return

    else:

        st.session_state.embedding_manager.clear_embeddings()

    st.session_state.file_documents = remaining_files

    st.session_state.documents = remaining_documents

    update_all_chat_retrievers()

    st.success("Document deleted successfully.")

    st.rerun()


# =========================================================
# CLEAR ALL DOCUMENTS
# =========================================================

def clear_all_documents():

    st.session_state.embedding_manager.clear_embeddings()

    st.session_state.file_documents = {}

    st.session_state.documents = []

    update_all_chat_retrievers()

    st.success("All documents removed.")

    st.rerun()


# =========================================================
# SOURCE REFERENCES
# =========================================================

def display_sources(sources):

    if not sources:
        return

    unique = {}

    for source in sources:

        if not isinstance(source, dict):
            continue

        metadata = source.get("metadata", {}) or {}

        key = (
            metadata.get("source"),
            metadata.get("page"),
            metadata.get("chunk_id")
        )

        snippet = source.get("text", "")

        if key in unique:

            if snippet and snippet not in unique[key]["snippets"]:
                unique[key]["snippets"].append(snippet)

        else:

            unique[key] = {
                "metadata": metadata,
                "snippets": [snippet] if snippet else []
            }

    st.markdown("#### 📚 Sources")

    for index, (key, entry) in enumerate(unique.items()):

        metadata = entry["metadata"]

        snippets = entry["snippets"]

        source_name, page, chunk_id = key

        header = (
            f"📄 Source {index + 1}: "
            f"{source_name or 'Unknown document'} "
            f"(Page {page or '?'})"
        )

        with st.expander(header):

            for snippet in snippets:
                st.markdown(snippet)

            page_image = metadata.get("page_image")

            bboxes = metadata.get("bboxes", []) or []

            img_w = metadata.get("page_image_width")

            img_h = metadata.get("page_image_height")

            if page_image and img_w and img_h:

                boxes_html = ""

                for bbox in bboxes:

                    try:

                        x0, y0, x1, y1 = bbox

                        left = (x0 / img_w) * 100

                        top = (y0 / img_h) * 100

                        width = ((x1 - x0) / img_w) * 100

                        height = ((y1 - y0) / img_h) * 100

                        boxes_html += f"""
                        <div style="
                            position:absolute;
                            left:{left}%;
                            top:{top}%;
                            width:{width}%;
                            height:{height}%;
                            border:3px solid rgba(255,60,60,0.9);
                            box-sizing:border-box;
                            pointer-events:none;">
                        </div>
                        """

                    except Exception:
                        continue

                image_html = f"""
                <div style="
                    position:relative;
                    display:inline-block;
                    max-width:100%;">

                    <img
                        src="data:image/png;base64,{page_image}"
                        style="
                            width:100%;
                            height:auto;
                            display:block;
                        "
                    />

                    <div style="
                        position:absolute;
                        inset:0;
                        width:100%;
                        height:100%;">
                        {boxes_html}
                    </div>

                </div>
                """

                components.html(
                    image_html,
                    height=600,
                    scrolling=True
                )

            else:

                st.caption(f"Metadata: {metadata}")


# =========================================================
# CHAT RESPONSE GENERATION
# =========================================================

def generate_chat_response(query, current_chat):

    chat_manager = current_chat["chat_manager"]

    retriever = st.session_state.embedding_manager.retriever

    if retriever:

        response = chat_manager.generate_response(query, [])

    else:

        relevant_docs = (
            st.session_state.embedding_manager.search(query)
        )

        response = chat_manager.generate_response(
            query,
            relevant_docs
        )

    if isinstance(response, str):

        try:

            parsed = json.loads(response)

            if isinstance(parsed, dict):
                response = parsed

        except Exception:
            pass

    if isinstance(response, dict):

        answer = response.get("answer", "")

        sources = response.get("sources", []) or []

    else:

        answer = str(response)

        sources = []

    return answer, sources


# =========================================================
# MAIN APPLICATION
# =========================================================

def main():

    if not initialize_session_state():
        return

    # =====================================================
    # THREE COLUMN LAYOUT
    # =====================================================

    left, center, right = st.columns(
        [0.9, 2.2, 1.0],
        gap="large"
    )

    # =====================================================
    # LEFT PANEL - CHAT HISTORY
    # =====================================================

    with left:

        st.markdown(
            '<div class="brand">📚 Docu<span>Chat</span> AI</div>',
            unsafe_allow_html=True
        )

        st.markdown(
            '<div class="tagline">YOUR INTELLIGENT DOCUMENT SPACE</div>',
            unsafe_allow_html=True
        )

        st.write("")

        if st.button(
            "＋ New Chat",
            use_container_width=True
        ):

            create_new_chat()

            st.rerun()

        st.markdown(
            '<div class="section-label">SEARCH CHATS</div>',
            unsafe_allow_html=True
        )

        search = st.text_input(
            "Search conversations",
            placeholder="Search chats...",
            label_visibility="collapsed"
        )

        st.markdown(
            '<div class="section-label">RECENT CONVERSATIONS</div>',
            unsafe_allow_html=True
        )

        for chat_id, chat in list(st.session_state.chats.items()):

            if search.lower() not in chat["name"].lower():
                continue

            col1, col2 = st.columns([5, 1])

            with col1:

                if st.button(
                    f"💬 {chat['name']}",
                    key=f"select_{chat_id}",
                    use_container_width=True
                ):

                    st.session_state.active_chat = chat_id

                    st.rerun()

            with col2:

                if st.button(
                    "⋯",
                    key=f"menu_{chat_id}"
                ):

                    menu_key = f"menu_open_{chat_id}"

                    st.session_state[menu_key] = (
                        not st.session_state.get(menu_key, False)
                    )

            menu_key = f"menu_open_{chat_id}"

            if st.session_state.get(menu_key, False):

                new_name = st.text_input(
                    "Rename conversation",
                    value=chat["name"],
                    key=f"rename_{chat_id}"
                )

                if st.button(
                    "Save name",
                    key=f"save_{chat_id}"
                ):

                    rename_chat(chat_id, new_name)

                    st.session_state[menu_key] = False

                    st.rerun()

                if st.button(
                    "Delete chat",
                    key=f"delete_{chat_id}"
                ):

                    delete_chat(chat_id)

                    st.rerun()

        st.divider()

        st.markdown(
            '<div class="section-label">CHAT SETTINGS</div>',
            unsafe_allow_html=True
        )

        active_chat = st.session_state.active_chat

        if st.button(
            "🧹 Clear Conversation",
            use_container_width=True
        ):

            chat = st.session_state.chats[active_chat]

            chat["messages"] = []

            chat["chat_manager"].reset_conversation()

            st.rerun()

        if st.button(
            "🗑️ Clear All Documents",
            use_container_width=True
        ):

            clear_all_documents()

    # =====================================================
    # CENTER PANEL - CHAT
    # =====================================================

    with center:

        active_chat = st.session_state.active_chat

        current_chat = st.session_state.chats[active_chat]

        top1, top2 = st.columns([4, 1])

        with top1:

            st.markdown(
                f"## 💬 {current_chat['name']}"
            )

            st.caption(
                "Ask questions and explore your PDF documents."
            )

        with top2:

            st.markdown(
                '<div style="text-align:right;padding-top:15px;">'
                '<span class="badge">● AI Online</span>'
                '</div>',
                unsafe_allow_html=True
            )

        st.divider()

        # -------------------------------------------------
        # WELCOME SCREEN
        # -------------------------------------------------

        if not current_chat["messages"]:

            st.markdown("""
            <div class="hero">

                <div style="font-size:35px;">✦</div>

                <div class="hero-title">
                    Your documents.<br>
                    Your answers.
                </div>

                <div class="hero-text">
                    Upload your PDFs and start asking questions.
                    DocuChat AI helps you understand, explore
                    and discover information in your documents.
                </div>

            </div>
            """, unsafe_allow_html=True)

            st.markdown("### ✨ Try asking")

            suggestions = [
                "Summarize my documents",
                "Find the important points",
                "Explain a complex topic",
                "Create study notes"
            ]

            cols = st.columns(2)

            for i, suggestion in enumerate(suggestions):

                with cols[i % 2]:

                    if st.button(
                        f"✦ {suggestion}",
                        key=f"suggestion_{active_chat}_{i}",
                        use_container_width=True
                    ):

                        st.session_state.pending_query = suggestion

                        st.rerun()

        # -------------------------------------------------
        # DISPLAY CHAT HISTORY
        # -------------------------------------------------

        for message in current_chat["messages"]:

            with st.chat_message(message["role"]):

                st.markdown(message["content"])

                if message["role"] == "assistant":

                    display_sources(
                        message.get("sources", [])
                    )

        # -------------------------------------------------
        # CHAT INPUT
        # -------------------------------------------------

        query = st.chat_input(
            "Ask anything about your documents..."
        )

        # Support suggestion buttons.

        if "pending_query" in st.session_state:

            query = st.session_state.pop("pending_query")

        if query:

            current_chat["messages"].append({
                "role": "user",
                "content": query
            })

            # Automatically name a new conversation.

            if current_chat["name"] == "New Chat":

                current_chat["name"] = query[:35]

            with st.chat_message("user"):

                st.markdown(query)

            with st.chat_message("assistant"):

                if not st.session_state.documents:

                    answer = (
                        "Please upload and process PDF documents "
                        "before asking questions."
                    )

                    st.warning(answer)

                    current_chat["messages"].append({
                        "role": "assistant",
                        "content": answer,
                        "sources": []
                    })

                else:

                    with st.spinner("Reading documents and generating answer..."):

                        try:

                            answer, sources = generate_chat_response(
                                query,
                                current_chat
                            )

                            st.markdown(answer)

                            display_sources(sources)

                            current_chat["messages"].append({
                                "role": "assistant",
                                "content": answer,
                                "sources": sources
                            })

                        except Exception as e:

                            error_message = (
                                f"Something went wrong: {str(e)}"
                            )

                            st.error(error_message)

                            current_chat["messages"].append({
                                "role": "assistant",
                                "content": error_message,
                                "sources": []
                            })

            st.rerun()

    # =====================================================
    # RIGHT PANEL - DOCUMENT LIBRARY
    # =====================================================

    with right:

        st.markdown("### 📂 Document Library")

        st.caption("Manage your PDF collection")

        total_chunks = len(st.session_state.documents)

        total_files = len(st.session_state.file_documents)

        col1, col2 = st.columns(2)

        with col1:

            st.metric(
                "PDF Files",
                total_files
            )

        with col2:

            st.metric(
                "Chunks",
                total_chunks
            )

        st.markdown(
            '<div class="section-label">UPLOAD DOCUMENTS</div>',
            unsafe_allow_html=True
        )

        uploaded_files = st.file_uploader(
            "Drop PDF files here",
            type=["pdf"],
            accept_multiple_files=True,
            key="pdf_uploader"
        )

        if uploaded_files:

            if st.button(
                "⚙️ Process Documents",
                use_container_width=True
            ):

                process_documents(uploaded_files)

                st.rerun()

        st.markdown(
            '<div class="section-label">YOUR DOCUMENTS</div>',
            unsafe_allow_html=True
        )

        if not st.session_state.file_documents:

            st.markdown("""
            <div class="empty-state">

                <div class="empty-icon">📄</div>

                <div class="empty-title">
                    No documents yet
                </div>

                <div class="empty-text">
                    Upload a PDF to get started.
                </div>

            </div>
            """, unsafe_allow_html=True)

        else:

            for file_id, file_info in list(
                st.session_state.file_documents.items()
            ):

                with st.container(border=True):

                    st.markdown(
                        f"📕 **{html.escape(file_info['name'])}**"
                    )

                    st.caption(
                        f"{file_info['size'] / 1024:.1f} KB"
                        f" · "
                        f"{len(file_info['documents'])} chunks"
                    )

                    if st.button(
                        "🗑️ Remove",
                        key=f"remove_file_{file_id}",
                        use_container_width=True
                    ):

                        delete_document(file_id)

        st.divider()

        st.markdown("""
        <div class="doc-card">

            <div style="font-weight:700;color:#e5e7eb;">
                ⚡ Index Status
            </div>

            <div style="font-size:12px;color:#62d6a5;margin-top:10px;">
                ● Ready
            </div>

            <div style="font-size:11px;color:#8490a5;margin-top:5px;">
                FAISS document retrieval
            </div>

        </div>
        """, unsafe_allow_html=True)


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":
    main()