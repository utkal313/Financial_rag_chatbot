# 📊 Financial RAG Chatbot - Complete Documentation

**Status:** ✅ Production Ready | **Last Updated:** December 4, 2025

---

## 🎯 Quick Start

### Setup
```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

### Test Query
```bash
curl -X POST "http://127.0.0.1:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the revenue?"}'
```

---

## 📁 Project Structure

```
Financial_rag_chatbot/
├── main.py                    # FastAPI routes (116 lines)
├── views.py                   # Business logic - RAGService (229 lines)
├── config.py                  # Centralized configuration (193 lines)
├── prompts.txt                # LLM prompts (externalized)
├── requirements.txt           # Python dependencies
├── .env                       # Environment variables (not in repo)
│
├── services/
│   ├── query_engine.py        # RAG pipeline orchestration (324 lines)
│   ├── pdf_processor.py       # PDF extraction & chunking (69 lines)
│   ├── embeddings.py          # Azure OpenAI embeddings (35 lines)
│   └── vector_stores.py       # Azure AI Search integration (225 lines)
│
└── README.md                  # This file
```

---

## 🏗️ Architecture

### Design Pattern: MVC (Model-View-Controller)

```
HTTP Request
    ↓
┌─────────────────────────────────────┐
│    main.py (Controller/Router)      │
│  • Validate requests                │
│  • Call RAGService methods          │
│  • Return HTTP responses            │
└──────────────┬──────────────────────┘
               ↓
┌─────────────────────────────────────┐
│   views.py (Model/Business Logic)   │
│  • RAGService orchestration         │
│  • Error handling                   │
│  • Workflow coordination            │
└──────────────┬──────────────────────┘
               ↓
┌─────────────────────────────────────┐
│    services/ (Dependencies)         │
│  • PDFProcessor                     │
│  • EmbeddingService                 │
│  • VectorStore                      │
│  • QueryEngine                      │
└─────────────────────────────────────┘
```

---

## 🔌 API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | API information |
| GET | `/health` | Service health check |
| POST | `/upload` | Upload PDF document |
| POST | `/query` | Query financial documents |
| GET | `/documents` | Get document count |
| DELETE | `/documents` | Delete all documents |

### Request/Response Examples

**Query Request:**
```json
{
  "query": "What is the total revenue for Q1 2025?"
}
```

**Query Response:**
```json
{
  "answer": "Based on the financial documents, total revenue for Q1 2025 was ₹206,084 lakhs...",
  "sources": [
    {
      "company": "Happiest Minds",
      "filename": "Happiest-Minds-IR25.pdf",
      "quarter": "Q1",
      "year": "2025",
      "score": 0.82
    }
  ],
  "confidence": 0.82
}
```

---

## ⚙️ Configuration

### config.py Overview

**Location:** `config.py` (193 lines)

**Configuration Classes:**

1. **AzureOpenAIConfig**
   - `api_key`: Azure OpenAI API key
   - `endpoint`: API endpoint URL
   - `deployment_embedding`: text-embedding-ada-002
   - `deployment_chat`: gpt-4o-mini
   - `api_version`: 2025-01-01-preview

2. **AzureSearchConfig**
   - `endpoint`: Azure Search endpoint
   - `api_key`: API key for authentication
   - `index_name`: financial_docs

3. **RAGConfig**
   - `temperature`: 1.0 (creativity level)
   - `max_tokens`: 1000 (max response length)
   - `chunk_size`: 1000 (text chunk size)
   - `chunk_overlap`: 200 (overlap between chunks)
   - `default_top_k`: 5 (documents to retrieve)

4. **APIConfig**
   - `host`: 127.0.0.1
   - `port`: 8000

### Environment Variables (.env)

```env
AZURE_OPENAI_API_KEY=your_key
AZURE_OPENAI_ENDPOINT=https://xxx.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_EMBEDDING=text-embedding-ada-002
AZURE_OPENAI_DEPLOYMENT_CHAT=gpt-4o-mini
AZURE_OPENAI_API_VERSION=2025-01-01-preview

AZURE_SEARCH_ENDPOINT=https://xxx.search.windows.net/
AZURE_SEARCH_API_KEY=your_key
AZURE_SEARCH_INDEX_NAME=financial_docs
```

---

## 🔄 Data Pipelines

### Upload Pipeline (with Auto-Delete)
```
PDF File
  ↓
[main.py: upload_pdf()]
  ├─ Validate: .pdf extension
  └─ Read: file bytes
  ↓
[views.RAGService.process_pdf_upload()]
  ├─ STEP 0 (NEW): Check if documents exist
  │  ├─ YES → Delete all previous documents first (auto-cleanup)
  │  └─ NO → Continue
  ├─ STEP 1: Extract text from PDF [PDFProcessor]
  ├─ STEP 2: Split into chunks [PDFProcessor]
  ├─ STEP 3: Generate embeddings for each chunk [EmbeddingService]
  └─ STEP 4: Store chunks + embeddings in Azure Search [VectorStore]
  ↓
Response: {"status": "uploaded", "chunks": 45, "previous_deleted": true, ...}
```

**Key Feature:** When uploading a new PDF, the system automatically deletes all previous documents first, ensuring clean analysis with only one PDF at a time.

### Query Pipeline
```
User Query: "What is revenue?"
  ↓
[main.py: query_documents()]
  └─ Validate: query not empty
  ↓
[views.RAGService.process_query()]
  ├─ Generate: embedding for query [EmbeddingService]
  ├─ Search: similar documents [VectorStore]
  └─ Call: QueryEngine.query()
  ↓
[services.QueryEngine.query()]
  1. Embed: query to vector [EmbeddingService]
  2. Retrieve: top-k documents [VectorStore]
  3. Build: context from documents
  4. Generate: answer from LLM [Azure OpenAI]
  5. Format: response with sources
  ↓
Response: {"answer": "...", "sources": [...], "confidence": 0.82}
```

---

## 🤖 LLM Prompts

### prompts.txt Structure

**SYSTEM_PROMPT** - Triage Logic
- Categorizes queries into 4 types:
  1. **GREETING**: Hello, Hi, How are you?
  2. **OUT_OF_SCOPE**: Questions about non-financial topics (water, food, etc.)
  3. **FOLLOW_UP**: "Tell me more", "Explain further"
  4. **FINANCIAL_QUESTION**: Revenue, profit, ratios, growth metrics

**USER_PROMPT_TEMPLATE**
- Contains `{query}` placeholder for user question
- Contains `{context}` placeholder for retrieved documents

---

## ✅ Response Formatting

### The Issue (Resolved)
LLM returns literal `\n` escape sequences in JSON:
```
"answer": "Text\n\nMore text"  ❌ (not readable)
```

### The Solution
In `services/query_engine.py`, `_format_response()` method:
```python
# Convert escape sequences to actual newlines
formatted_answer = answer.replace('\\n', '\n').strip()
```

### Result
```
"answer": "Text\n\nMore text"  ✅ (proper formatting)
```

Displays as:
```
Text

More text
```

---

## 🎯 Intelligent Triage System

### Purpose
Identify non-financial questions BEFORE retrieving documents, avoiding:
- Unnecessary vector search operations
- Irrelevant sources appearing in response
- Confusion from high-scoring irrelevant documents

### How It Works

1. **Quick Triage Check** (Before retrieval)
   - Ask LLM: "Is this a financial question?"
   - LLM categories: GREETING, OUT_OF_SCOPE, FOLLOW_UP, FINANCIAL_QUESTION

2. **Conditional Retrieval** (Only for financial questions)
   - If FINANCIAL_QUESTION → Retrieve documents
   - If OUT_OF_SCOPE → Return triage response immediately

3. **Relevance Threshold** (If retrieval happens)
   - Only include sources with score ≥ 0.75
   - Filters out marginal matches

### Example: "What is water?"

**Before Triage:**
```json
{
  "answer": "I can only answer finance questions",
  "sources": [
    {"company": "HM", "score": 0.82},  ❌ Irrelevant!
    {"company": "HM", "score": 0.81},  ❌ Irrelevant!
    ...
  ]
}
```

**After Triage:**
```json
{
  "answer": "I'm a specialized Financial Analysis Bot. I can only answer questions related to financial statements, revenue, profits, ratios, growth metrics, and company performance.",
  "sources": []  ✅ No irrelevant sources!
}
```

---

## 📊 Key Services

### QueryEngine (query_engine.py)

**Purpose:** Orchestrate RAG pipeline

**Methods:**
- `_load_prompts()`: Load SYSTEM_PROMPT and USER_PROMPT_TEMPLATE from prompts.txt
- `_quick_triage()`: Classify query as GREETING, OUT_OF_SCOPE, FOLLOW_UP, or FINANCIAL
- `_embed_query()`: Generate embedding for query
- `_retrieve_documents()`: Search vector store
- `_build_context()`: Format documents as context
- `_generate_answer()`: Call Azure OpenAI LLM
- `_format_response()`: Format response with sources

**Configuration (from config.py):**
- `temperature`: 1.0
- `max_tokens`: 1000
- `default_top_k`: 5

### PDFProcessor (pdf_processor.py)

**Purpose:** Extract and chunk PDF text

**Methods:**
- `extract_text()`: Extract text from PDF using PyPDF2
- `chunk_text()`: Split text into chunks at sentence boundaries

**Configuration (from config.py):**
- `chunk_size`: 1000 characters
- `chunk_overlap`: 200 characters

### EmbeddingService (embeddings.py)

**Purpose:** Generate embeddings using Azure OpenAI

**Methods:**
- `generate_embedding()`: Single embedding
- `generate_embeddings_batch()`: Multiple embeddings

**Model:** text-embedding-ada-002 (1536-dimensional vectors)

### VectorStore (vector_stores.py)

**Purpose:** Manage Azure AI Search index

**Methods:**
- `add_document()`: Store chunk + embedding
- `search()`: Vector similarity search
- `clear_index()`: Delete all documents
- `count_documents()`: Get document count
- `is_initialized()`: Check index status

**Search Configuration:**
- Algorithm: HNSW (Hierarchical Navigable Small World)
- Similarity: Cosine distance
- Metadata: company_name, filename, quarter, year

---

## 🔧 Configuration Management

### Single Source of Truth

All defaults are in `config.py`:

```python
@dataclass
class RAGConfig:
    temperature: float = 1.0
    max_tokens: int = 1000
    chunk_size: int = 1000
    chunk_overlap: int = 200
    default_top_k: int = 5
```

All services import from config:

```python
# query_engine.py
DEFAULT_TEMPERATURE = config.rag.temperature
DEFAULT_MAX_TOKENS = config.rag.max_tokens

# pdf_processor.py
DEFAULT_CHUNK_SIZE = config.rag.chunk_size
DEFAULT_CHUNK_OVERLAP = config.rag.chunk_overlap
```

**Benefits:**
- ✅ No duplication
- ✅ Easy to change (one place)
- ✅ Consistent across services

---

## 🚀 Deployment

### Local Development
```bash
uvicorn main:app --reload
```

### Production
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Docker (Optional)
```dockerfile
FROM python:3.11
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 📋 Testing

### Test Endpoints

**Health Check:**
```bash
curl http://127.0.0.1:8000/health
```

**Financial Query:**
```bash
curl -X POST "http://127.0.0.1:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the revenue?"}'
```

**Out-of-Scope Query:**
```bash
curl -X POST "http://127.0.0.1:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is water?"}'
```

**Upload PDF:**
```bash
curl -X POST "http://127.0.0.1:8000/upload" \
  -F "file=@document.pdf"
```

**Get Document Count:**
```bash
curl http://127.0.0.1:8000/documents
```

**Delete All Documents:**
```bash
curl -X DELETE http://127.0.0.1:8000/documents
```

---

## 🐛 Common Issues & Solutions

### Issue 1: Import Errors
**Solution:** Ensure all packages are installed
```bash
pip install -r requirements.txt
```

### Issue 2: Azure Credentials Error
**Solution:** Check .env file has correct API keys and endpoints
```bash
cat .env  # Verify all AZURE_* variables are set
```

### Issue 3: No Documents Found
**Solution:** Upload PDF first using `/upload` endpoint

### Issue 4: Response Formatting Issues
**Solution:** Already fixed! The `_format_response()` method now converts escape sequences properly.

---

## 📚 Technologies Used

| Technology | Purpose | Version |
|------------|---------|---------|
| Python | Programming language | 3.11+ |
| FastAPI | Web framework | 0.104.1 |
| Uvicorn | ASGI server | 0.24.0 |
| Azure OpenAI | LLM (gpt-4o-mini) | 1.12.0 |
| Azure Search | Vector database | 11.4.0 |
| PyPDF2 | PDF processing | 3.0.1 |
| Pydantic | Data validation | 2.5.0 |
| python-dotenv | Environment config | 1.0.0 |

---

## 📝 Code Quality

- ✅ Type hints throughout
- ✅ Docstrings for all methods
- ✅ Error handling with try-except
- ✅ Centralized configuration
- ✅ MVC architecture separation
- ✅ DRY principle (no duplication)
- ✅ Proper logging

---

## 🎓 How the RAG Pipeline Works

### RAG = Retrieval-Augmented Generation

1. **Retrieval Phase**
   - User asks: "What is the revenue?"
   - System converts query to embedding (vector)
   - Searches Azure Search for similar documents
   - Returns top-5 most relevant documents

2. **Augmentation Phase**
   - Combines retrieved documents into context
   - Prepends to user query as additional information

3. **Generation Phase**
   - Sends: SYSTEM_PROMPT + context + user query to LLM
   - LLM generates answer based on provided context
   - Response is formatted with sources and confidence

### Why This Works
- ✅ LLM uses latest financial data (not pre-trained)
- ✅ Answers are grounded in actual documents
- ✅ Sources are traceable for verification
- ✅ Reduces hallucinations

---

## 🔐 Security Considerations

**Current:**
- ✅ API keys in .env (not committed to git)
- ✅ CORS enabled for specified origins
- ✅ Input validation with Pydantic

**Production Recommendations:**
- [ ] Use Azure Key Vault for secrets
- [ ] Implement API authentication/authorization
- [ ] Add rate limiting
- [ ] Enable HTTPS/TLS
- [ ] Add request logging and monitoring
- [ ] Implement audit trail for queries

---

## 📞 Support

For issues or questions:
1. Check this README
2. Review the source code comments
3. Check Azure credentials in .env
4. Restart uvicorn server with `uvicorn main:app --reload`

---

## 📜 License

Internal Use Only - Happiest Minds Technologies Limited

---

**Last Updated:** December 4, 2025  
**Status:** ✅ Production Ready  
**Next Steps:** Deploy and monitor in production environment
