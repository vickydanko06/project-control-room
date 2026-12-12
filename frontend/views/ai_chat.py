"""
Project Control Room - AI Assistant

Displays AI service health, repository statistics,
and employee access to repository-based AI assistance.
"""

import streamlit as st
import requests

from frontend.api_client import (
    get_ai_health,
    get_ai_stats,
    ask_ai
)


def render_ai_sources(sources: list[dict], disclaimer: str) -> None:
    """Display AI source citations and disclaimer."""

    if sources:
        with st.expander(f"View Sources ({len(sources)})"):
            for source_id, source in enumerate(sources, start=1):
                st.write(f"**Source {source_id} — {source['title']}**")
                st.write(f"Document ID: {source['document_id']}")
                st.write(f"Version: {source['version']}")
                st.write(f"Filename: {source['file_name']}")
                st.write(f"Published: {source['date_published']}")
    else:
        st.info("No source documents available")

    st.caption(disclaimer)



def render_ai_chat() -> None:
    """Render the AI assistant interface."""

    st.subheader("Control Room AI Assistant")

    st.caption(
        "Ask questions about internal policies, procedures "
        "and compliance repository documents."
    )

    token = st.session_state.access_token

    # Retrieve AI service health
    try:
        health = get_ai_health(token)

    except requests.RequestException:
        st.error("Unable to retrieve AI service health.")
        return

    # Display AI service status
    if health["status"] == "ok":
        st.success("AI assistant is operational.")
    else:
        st.warning("AI assistant is currently degraded.")

    col1, col2 = st.columns(2)

    col1.metric("ChromaDB", health["chromadb"].title())
    col2.metric("Ollama", health["ollama"].title())

    # Retrieve repository statistics
    try:
        stats = get_ai_stats(token)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Indexed Documents",
            stats["indexed_documents"]
        )

        col2.metric(
            "Total Chunks",
            stats["total_chunks"]
        )

        col3.metric(
            "AI Model",
            stats["model"]
        )

        if stats["indexed_documents"] == 0:
            st.info(
                "No indexed repository documents are "
                "currently available."
            )

    except requests.RequestException:
        st.warning(
            "Unable to retrieve AI repository statistics."
        )

    st.divider()


    # Initialize conversation history
    if "ai_messages" not in st.session_state:
        st.session_state.ai_messages = []

    # Clear current conversation
    if st.button(
        "Clear Conversation",
        disabled=not st.session_state.ai_messages
    ):
        st.session_state.ai_messages = []
        st.rerun()

     # Display previous conversation messages
    for message in st.session_state.ai_messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

            if message["role"] == "assistant":
                render_ai_sources(
                    message["sources"],
                    message["disclaimer"]
                )


    # Employee question input
    question = st.chat_input(
        "Ask a compliance question...",
        max_chars=2000
    )

    if question:

        # Store employee question
        st.session_state.ai_messages.append({
            "role": "user",
            "content": question
        })

        # Display employee question
        with st.chat_message("user"):
            st.write(question)

               # Generate and store AI response
        try:
            with st.chat_message("assistant"):
                with st.spinner("Generating Response..."):
                    answer = ask_ai(token, question)

                st.write(answer["answer"])

                render_ai_sources(
                    answer["sources"],
                    answer["disclaimer"]
                )

            # Store AI response
            st.session_state.ai_messages.append({
                "role": "assistant",
                "content": answer["answer"],
                "sources": answer["sources"],
                "disclaimer": answer["disclaimer"]
            })

            st.rerun()

        except requests.Timeout:
            st.error("The AI request timed out. Please try again.")

        except requests.HTTPError as error:
            st.error(
                f"Unable to generate AI response "
                f"(HTTP {error.response.status_code})."
            )

        except requests.RequestException:
            st.error("Unable to connect to the AI assistant.")