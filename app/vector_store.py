import threading
import uuid
import faiss
from app.embeddings import generate_embeddings


class SessionStore:
    def __init__(self):
        self._sessions: dict[str, dict] = {}
        self._lock = threading.RLock()

    def _get_session(self, session_id: str) -> dict:
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = {"documents": {}, "chunks": [], "index": None}
            return self._sessions[session_id]

    def add_document(self, session_id: str, filename: str, pages: list[dict], chunks: list[dict], model_name: str) -> str:
        document_id = str(uuid.uuid4())
        texts = [chunk["text"] for chunk in chunks]
        embeddings = generate_embeddings(texts, model_name)
        if embeddings.shape[0] == 0:
            raise ValueError("No valid text chunks were created.")

        with self._lock:
            session = self._get_session(session_id)
            session["documents"][document_id] = {
                "filename": filename,
                "page_count": len(pages),
            }
            for chunk in chunks:
                chunk["document_id"] = document_id
                chunk["filename"] = filename
            session["chunks"].extend(chunks)
            dimension = embeddings.shape[1]
            all_embeddings = generate_embeddings([c["text"] for c in session["chunks"]], model_name)
            session["index"] = faiss.IndexFlatIP(dimension)
            session["index"].add(all_embeddings)
        return document_id

    def search(self, session_id: str, question: str, document_ids: list[str], model_name: str, k: int = 5) -> list[dict]:
        with self._lock:
            session = self._get_session(session_id)
            index = session["index"]
            if index is None:
                return []
            allowed = set(document_ids)
            candidates = [c for c in session["chunks"] if not allowed or c["document_id"] in allowed]
            if not allowed:
                candidates = []
            if not candidates:
                return []
            candidate_embeddings = generate_embeddings([c["text"] for c in candidates], model_name)
            query_embedding = generate_embeddings([question], model_name)
            temporary = faiss.IndexFlatIP(candidate_embeddings.shape[1])
            temporary.add(candidate_embeddings)
            distances, indices = temporary.search(query_embedding, min(k, len(candidates)))

        results = []
        for score, position in zip(distances[0].tolist(), indices[0].tolist()):
            if position >= 0:
                item = candidates[position].copy()
                item["score"] = float(score)
                results.append(item)
        return results

    def delete_document(self, session_id: str, document_id: str) -> bool:
        with self._lock:
            session = self._get_session(session_id)
            if document_id not in session["documents"]:
                return False
            del session["documents"][document_id]
            session["chunks"] = [c for c in session["chunks"] if c["document_id"] != document_id]
            if not session["chunks"]:
                session["index"] = None
            else:
                texts = [c["text"] for c in session["chunks"]]
                embeddings = generate_embeddings(texts, __import__("app.config", fromlist=["settings"]).settings.embedding_model)
                session["index"] = faiss.IndexFlatIP(embeddings.shape[1])
                session["index"].add(embeddings)
        return True

    def clear_session(self, session_id: str):
        with self._lock:
            self._sessions.pop(session_id, None)

    def get_document(self, session_id: str, document_id: str) -> dict | None:
        with self._lock:
            return self._get_session(session_id)["documents"].get(document_id)

    def get_document_chunks(self, session_id: str, document_ids: list[str]) -> list[dict]:
        with self._lock:
            chunks = self._get_session(session_id)["chunks"]
            allowed = set(document_ids)
            return [c for c in chunks if not allowed or c["document_id"] in allowed]
