"""Consultation des règles du système (D&D 5.0 SRD dans un premier temps).

Deux modes :
1. RAG local sur des documents SRD que l'utilisateur place dans ./srd_docs/
   (texte ouvert sous licence OGL/CC — à fournir par l'utilisateur, non inclus ici).
2. Fallback : recherche web via l'outil `requete_regle_web` si aucun corpus local
   n'est présent (utile pour un système autre que D&D 5.0 plus tard).

Le vector store utilise Chroma + embeddings Ollama pour rester 100% local.
"""
from __future__ import annotations
from pathlib import Path
from functools import lru_cache

SRD_DIR = Path(__file__).parent.parent / "srd_docs"


@lru_cache(maxsize=1)
def _get_vectorstore():
    from langchain_ollama import OllamaEmbeddings
    from langchain_community.vectorstores import Chroma
    from langchain_community.document_loaders import DirectoryLoader, TextLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    if not SRD_DIR.exists() or not any(SRD_DIR.glob("*.txt")):
        return None

    loader = DirectoryLoader(str(SRD_DIR), glob="*.txt", loader_cls=TextLoader)
    docs = loader.load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(docs)
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    return Chroma.from_documents(chunks, embeddings, persist_directory=str(SRD_DIR / ".chroma"))


def consulter_regle(question: str, k: int = 4) -> str:
    """Retourne les passages les plus pertinents du corpus local de règles."""
    vs = _get_vectorstore()
    if vs is None:
        return (
            "Aucun corpus SRD local trouvé dans ./srd_docs/. "
            "Place les documents de règles (texte ouvert) dans ce dossier, "
            "ou utilise l'outil de recherche web en secours."
        )
    resultats = vs.similarity_search(question, k=k)
    return "\n---\n".join(r.page_content for r in resultats)
