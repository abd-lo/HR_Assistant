import re
import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.policy import PolicyChunk, PolicyDocument
from app.models.user import User
from app.services.audit_service import log_audit
from app.services.gemini_client import embed_texts

_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+(.+)|(\d+(?:\.\d+)+\.?\s+\S.*|\d+\.\s+\S.*))$"
)


def chunk_policy_text(
    content: str, max_chars: int = 800, overlap: int = 100
) -> list[tuple[str | None, str]]:
    """Split policy text by headings, then sub-chunk long sections with overlap."""
    sections: list[tuple[str | None, list[str]]] = []
    current_section: str | None = None
    current_lines: list[str] = []

    for raw_line in content.splitlines():
        line = raw_line.strip()
        match = _HEADING_RE.match(line)
        if match and len(line) <= 120:
            if current_lines:
                sections.append((current_section, current_lines))
                current_lines = []
            current_section = (match.group(1) or match.group(2)).strip()
            current_lines.append(line)
        elif line:
            current_lines.append(line)

    if current_lines:
        sections.append((current_section, current_lines))

    chunks: list[tuple[str | None, str]] = []
    for section_title, lines in sections:
        text = "\n".join(lines).strip()
        if not text:
            continue
        if len(text) <= max_chars:
            chunks.append((section_title, text))
            continue

        start = 0
        while start < len(text):
            end = start + max_chars
            if end < len(text):
                split_at = text.rfind(" ", start, end)
                if split_at > start:
                    end = split_at
            piece = text[start:end].strip()
            if piece:
                chunks.append((section_title, piece))
            if end >= len(text):
                break
            start = max(end - overlap, start + 1)

    return chunks


def list_policies(db: Session) -> list[PolicyDocument]:
    return list(
        db.scalars(select(PolicyDocument).order_by(PolicyDocument.updated_at.desc()))
    )


async def create_policy(
    db: Session, *, title: str, content: str, hr_user: User
) -> PolicyDocument:
    clean_title = title.strip()
    clean_content = content.strip()
    if not clean_title or not clean_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Policy title and content cannot be empty",
        )

    chunks = chunk_policy_text(clean_content)
    vectors, _ = await embed_texts(
        db,
        texts=[c[1] for c in chunks],
        user_id=hr_user.id,
        task_type="RETRIEVAL_DOCUMENT",
    )

    doc = PolicyDocument(
        title=clean_title,
        content=clean_content,
        uploaded_by=hr_user.id,
    )
    db.add(doc)
    db.flush()

    for idx, ((section_title, chunk_text), vec) in enumerate(zip(chunks, vectors)):
        db.add(
            PolicyChunk(
                document_id=doc.id,
                chunk_index=idx,
                section_title=section_title,
                content=chunk_text,
                embedding=vec,
            )
        )

    log_audit(
        db,
        actor=hr_user,
        action="POLICY_UPLOADED",
        resource_type="policy",
        resource_id=doc.id,
        details={"title": doc.title, "chunk_count": len(chunks)},
    )
    db.commit()
    db.refresh(doc)
    return doc


async def update_policy(
    db: Session,
    *,
    policy_id: uuid.UUID,
    title: str,
    content: str,
    hr_user: User,
) -> PolicyDocument:
    doc = db.get(PolicyDocument, policy_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy document not found",
        )

    clean_title = title.strip()
    clean_content = content.strip()
    if not clean_title or not clean_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Policy title and content cannot be empty",
        )

    # Embed first so old chunks stay intact if Gemini fails
    chunks = chunk_policy_text(clean_content)
    vectors, _ = await embed_texts(
        db,
        texts=[c[1] for c in chunks],
        user_id=hr_user.id,
        task_type="RETRIEVAL_DOCUMENT",
    )

    db.execute(delete(PolicyChunk).where(PolicyChunk.document_id == doc.id))
    doc.title = clean_title
    doc.content = clean_content

    for idx, ((section_title, chunk_text), vec) in enumerate(zip(chunks, vectors)):
        db.add(
            PolicyChunk(
                document_id=doc.id,
                chunk_index=idx,
                section_title=section_title,
                content=chunk_text,
                embedding=vec,
            )
        )

    log_audit(
        db,
        actor=hr_user,
        action="POLICY_UPDATED",
        resource_type="policy",
        resource_id=doc.id,
        details={"title": doc.title, "chunk_count": len(chunks)},
    )
    db.commit()
    db.refresh(doc)
    return doc


def delete_policy(
    db: Session, *, policy_id: uuid.UUID, hr_user: User
) -> None:
    doc = db.get(PolicyDocument, policy_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Policy document not found",
        )

    title = doc.title
    db.delete(doc)  # ON DELETE CASCADE removes all PolicyChunk vectors immediately
    log_audit(
        db,
        actor=hr_user,
        action="POLICY_DELETED",
        resource_type="policy",
        resource_id=policy_id,
        details={"title": title},
    )
    db.commit()


async def search_policy_chunks(
    db: Session,
    *,
    query: str,
    user_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
) -> tuple[list[dict[str, Any]], int]:
    vectors, tokens = await embed_texts(
        db,
        texts=[query],
        user_id=user_id,
        task_type="RETRIEVAL_QUERY",
        session_id=session_id,
    )
    query_vec = vectors[0]
    distance_col = PolicyChunk.embedding.cosine_distance(query_vec).label("distance")

    rows = db.execute(
        select(PolicyChunk, PolicyDocument, distance_col)
        .join(PolicyDocument, PolicyChunk.document_id == PolicyDocument.id)
        .order_by(distance_col.asc())
        .limit(settings.RAG_TOP_K)
    ).all()

    matches: list[dict[str, Any]] = []
    for chunk, doc, distance in rows:
        score = round(1.0 - float(distance), 4)
        if score >= settings.RAG_SIMILARITY_THRESHOLD:
            matches.append(
                {
                    "document_id": str(doc.id),
                    "document_title": doc.title,
                    "section_title": chunk.section_title,
                    "chunk_id": str(chunk.id),
                    "content": chunk.content,
                    "score": score,
                }
            )
    return matches, tokens
