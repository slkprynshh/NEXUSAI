import io
import re
import uuid
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select

from ..auth import IdentityDep
from ..database import get_db
from ..models.workspace import Chunk, Document, Workspace

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt", ".docx"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB limit


class DocumentOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    filename: str
    page_count: int
    status: str
    created_at: str

    model_config = {"from_attributes": True}


def parse_pdf_bytes(content: bytes) -> List[tuple[int, str]]:
    """Extract page-by-page text from PDF content."""
    pages = []
    # Try pypdf / PyPDF2 if installed
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(content))
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            pages.append((i + 1, text))
        if pages:
            return pages
    except ImportError:
        pass

    # Basic regex fallback for raw PDF text stream extraction
    text_blocks = re.findall(rb"\((.*?)\)\s*TJ", content) or re.findall(rb"Tj\s*\((.*?)\)", content)
    if text_blocks:
        extracted = "\n".join([b.decode("utf-8", errors="ignore") for b in text_blocks])
        return [(1, extracted)]
    
    # Fallback to plain string extraction
    decoded = content.decode("utf-8", errors="ignore")
    # Clean non-printable chars
    clean_text = "".join(c for c in decoded if c.isprintable() or c in "\n\r\t")
    return [(1, clean_text[:10000])]


def parse_docx_bytes(content: bytes) -> List[tuple[int, str]]:
    """Extract text from DOCX file bytes."""
    try:
        import docx
        doc = docx.Document(io.BytesIO(content))
        full_text = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
        return [(1, full_text)]
    except Exception:
        # Fallback XML text extraction
        decoded = content.decode("utf-8", errors="ignore")
        text = re.sub(r"<[^>]+>", " ", decoded)
        clean_text = " ".join(text.split())
        return [(1, clean_text)]


def chunk_text(text: str, page_num: int = 1, chunk_size: int = 600, overlap: int = 100) -> List[dict]:
    """Heading-aware & paragraph-aware chunker with character offset tracking."""
    chunks = []
    if not text.strip():
        return chunks

    paragraphs = re.split(r"\n\s*\n", text)
    current_chunk = ""
    start_offset = 0
    current_offset = 0

    for para in paragraphs:
        para_str = para.strip()
        if not para_str:
            continue

        if len(current_chunk) + len(para_str) > chunk_size and current_chunk:
            chunks.append({
                "page": page_num,
                "char_start": start_offset,
                "char_end": start_offset + len(current_chunk),
                "text": current_chunk.strip()
            })
            # Start new chunk with overlap
            overlap_text = current_chunk[-overlap:] if len(current_chunk) > overlap else ""
            start_offset = current_offset - len(overlap_text)
            current_chunk = overlap_text + "\n\n" + para_str
        else:
            if not current_chunk:
                start_offset = current_offset
            current_chunk += ("\n\n" if current_chunk else "") + para_str

        current_offset += len(para) + 2

    if current_chunk.strip():
        chunks.append({
            "page": page_num,
            "char_start": start_offset,
            "char_end": start_offset + len(current_chunk),
            "text": current_chunk.strip()
        })

    return chunks


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    workspace_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    identity: IdentityDep = IdentityDep,
):
    filename = file.filename or "uploaded_document"
    ext = "." + filename.split(".")[-1].lower() if "." in filename else ""

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed extensions: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds maximum limit of 20MB")

    # Extract page-by-page text
    pages_data: List[tuple[int, str]] = []
    if ext == ".pdf":
        pages_data = parse_pdf_bytes(content)
    elif ext == ".docx":
        pages_data = parse_docx_bytes(content)
    else:  # .md or .txt
        text = content.decode("utf-8", errors="ignore")
        pages_data = [(1, text)]

    page_count = len(pages_data)

    async with get_db(identity) as session:
        # Check workspace ownership
        ws_result = await session.execute(
            select(Workspace).where(
                Workspace.id == workspace_id,
                Workspace.tenant_id == identity.tenant_id
            )
        )
        if not ws_result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Workspace not found")

        doc = Document(
            tenant_id=identity.tenant_id,
            workspace_id=workspace_id,
            filename=filename,
            page_count=page_count,
            status="indexed"
        )
        session.add(doc)
        await session.flush()

        # Generate and save chunks
        all_chunks = []
        for page_num, page_text in pages_data:
            page_chunks = chunk_text(page_text, page_num=page_num)
            for c in page_chunks:
                chunk_obj = Chunk(
                    tenant_id=identity.tenant_id,
                    document_id=doc.id,
                    workspace_id=workspace_id,
                    page=c["page"],
                    char_start=c["char_start"],
                    char_end=c["char_end"],
                    text=c["text"]
                )
                session.add(chunk_obj)
                all_chunks.append(chunk_obj)

        await session.commit()
        await session.refresh(doc)

        return DocumentOut(
            id=doc.id,
            workspace_id=doc.workspace_id,
            filename=doc.filename,
            page_count=doc.page_count,
            status=doc.status,
            created_at=doc.created_at.isoformat()
        )


@router.get("", response_model=List[DocumentOut])
async def list_documents(
    workspace_id: Optional[uuid.UUID] = None,
    identity: IdentityDep = IdentityDep
):
    async with get_db(identity) as session:
        query = select(Document).where(Document.tenant_id == identity.tenant_id)
        if workspace_id:
            query = query.where(Document.workspace_id == workspace_id)
        query = query.order_by(Document.created_at.desc())

        result = await session.execute(query)
        docs = result.scalars().all()

        return [
            DocumentOut(
                id=d.id,
                workspace_id=d.workspace_id,
                filename=d.filename,
                page_count=d.page_count,
                status=d.status,
                created_at=d.created_at.isoformat()
            )
            for d in docs
        ]
