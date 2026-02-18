# import PyPDF2
# from io import BytesIO
# from typing import List
# from config import config


# class PDFProcessor:
#     """Handles PDF text extraction and chunking"""
    
#     # Configuration loaded from config.py
#     DEFAULT_CHUNK_SIZE = config.rag.chunk_size
#     DEFAULT_CHUNK_OVERLAP = config.rag.chunk_overlap
    
#     def extract_text(self, pdf_content: bytes) -> dict:
#         """
#         Extract text from PDF bytes with page number tracking.
        
#         Returns:
#             Dict with 'text' (full text) and 'page_mapping' (text_start -> page_number)
#         """
#         try:
#             pdf_file = BytesIO(pdf_content)
#             pdf_reader = PyPDF2.PdfReader(pdf_file)
            
#             text = ""
#             page_mapping = {}  # Maps character position to page number
#             current_pos = 0
            
#             for page_num, page in enumerate(pdf_reader.pages, 1):
#                 page_text = page.extract_text() + "\n"
#                 page_mapping[current_pos] = page_num
#                 text += page_text
#                 current_pos += len(page_text)
            
#             return {
#                 "text": text.strip(),
#                 "page_mapping": page_mapping,
#                 "total_pages": len(pdf_reader.pages)
#             }
        
#         except Exception as e:
#             raise Exception(f"Error extracting text from PDF: {str(e)}")
    
#     def chunk_text(
#         self,
#         text: str,
#         chunk_size: int = None,
#         chunk_overlap: int = None,
#         page_mapping: dict = None
#     ) -> List[dict]:
#         """
#         Split text into overlapping chunks with page tracking.
        
#         Args:
#             text: Text to chunk
#             chunk_size: Size of each chunk (uses config default if None)
#             chunk_overlap: Overlap between chunks (uses config default if None)
#             page_mapping: Maps character positions to page numbers
            
#         Returns:
#             List of dicts with 'text' and 'page_number'
#         """
#         # Use config defaults if not provided
#         if chunk_size is None:
#             chunk_size = self.DEFAULT_CHUNK_SIZE
#         if chunk_overlap is None:
#             chunk_overlap = self.DEFAULT_CHUNK_OVERLAP
            
#         chunks = []
#         start = 0
#         text_length = len(text)
        
#         while start < text_length:
#             end = start + chunk_size
#             chunk = text[start:end]
            
#             # Try to break at sentence boundary
#             if end < text_length:
#                 last_period = chunk.rfind('.')
#                 last_newline = chunk.rfind('\n')
#                 break_point = max(last_period, last_newline)
                
#                 if break_point > chunk_size * 0.5:
#                     chunk = text[start:start + break_point + 1]
#                     end = start + break_point + 1
            
#             # Determine page number for this chunk
#             page_num = 1
#             if page_mapping:
#                 for pos in sorted(page_mapping.keys(), reverse=True):
#                     if start >= pos:
#                         page_num = page_mapping[pos]
#                         break
            
#             chunk_text = chunk.strip()
#             if len(chunk_text) > 50:  # Filter out very small chunks
#                 chunks.append({
#                     "text": chunk_text,
#                     "page_number": page_num
#                 })
#             start = end - chunk_overlap
        
#         return chunks



































































from langchain_text_splitters import RecursiveCharacterTextSplitter
import PyPDF2
from io import BytesIO
from typing import List
from config import config

class PDFProcessor:
    DEFAULT_CHUNK_SIZE = config.rag.chunk_size
    DEFAULT_CHUNK_OVERLAP = config.rag.chunk_overlap
    
    def __init__(self):
        # Initialize LangChain splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.DEFAULT_CHUNK_SIZE,
            chunk_overlap=self.DEFAULT_CHUNK_OVERLAP,
            separators=[
                "\n\n",      # Paragraphs (highest priority)
                "\n",        # Lines
                ". ",        # Sentences
                ", ",        # Clauses
                " ",         # Words
                ""           # Characters (last resort)
            ],
            length_function=len,
        )
    
    def extract_text(self, pdf_content: bytes) -> dict:
        """Extract text with page tracking"""
        try:
            pdf_file = BytesIO(pdf_content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            text = ""
            page_mapping = {}
            current_pos = 0
            
            for page_num, page in enumerate(pdf_reader.pages, 1):
                page_text = page.extract_text() + "\n"
                page_mapping[current_pos] = page_num
                text += page_text
                current_pos += len(page_text)
            
            return {
                "text": text.strip(),
                "page_mapping": page_mapping,
                "total_pages": len(pdf_reader.pages)
            }
        except Exception as e:
            raise Exception(f"Error extracting text: {str(e)}")
    
    def chunk_text(
        self,
        text: str,
        page_mapping: dict = None,
        chunk_size: int = None,
        chunk_overlap: int = None
    ) -> List[dict]:
        """
        Split text using LangChain's RecursiveCharacterTextSplitter
        while maintaining page number tracking.
        """
        # Override splitter params if provided
        if chunk_size or chunk_overlap:
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size or self.DEFAULT_CHUNK_SIZE,
                chunk_overlap=chunk_overlap or self.DEFAULT_CHUNK_OVERLAP,
                separators=["\n\n", "\n", ". ", ", ", " ", ""]
            )
        else:
            splitter = self.text_splitter
        
        # Split text
        text_chunks = splitter.split_text(text)
        
        # Add page numbers to each chunk
        chunks_with_metadata = []
        current_search_pos = 0
        
        for chunk_text in text_chunks:
            # Find chunk position in original text
            chunk_start = text.find(chunk_text, current_search_pos)
            
            if chunk_start == -1:
                # Fallback if exact match not found
                chunk_start = current_search_pos
            
            # Determine page number
            page_num = 1
            if page_mapping:
                for pos in sorted(page_mapping.keys(), reverse=True):
                    if chunk_start >= pos:
                        page_num = page_mapping[pos]
                        break
            
            chunks_with_metadata.append({
                "text": chunk_text.strip(),
                "page_number": page_num
            })
            
            current_search_pos = chunk_start + len(chunk_text)
        
        return chunks_with_metadata
