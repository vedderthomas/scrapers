# RAG-Optimized Web Scraper

Een complete scraping oplossing geoptimaliseerd voor RAG (Retrieval-Augmented Generation) chatbots. Scraped UWV.nl en Werk.nl en maakt de data klaar voor vector databases.

## 🎯 Doel

Deze scraper is speciaal gebouwd om:
- **Cleane content** te extraheren (zonder navigatie, ads, footers)
- **Intelligente text chunking** voor vector embeddings
- **Rijke metadata** te bewaren voor context
- **Vector database ready format** te produceren

## 📁 Bestanden

```
scrapers/
├── rag_scraper.py          # Hoofdscraper met RAG optimalisaties
├── run_rag_scraper.py      # Runner script met monitoring
├── scraper_config.json     # Configuratie instellingen  
└── README_RAG.md           # Deze documentatie
```

## 🚀 Snel Starten

### 1. Basis Scraping
```bash
python rag_scraper.py
```

### 2. Met Monitoring
```bash
python run_rag_scraper.py
```

### 3. Alleen UWV.nl
```bash
python run_rag_scraper.py --sites uwv --uwv-pages 1500
```

### 4. Statistieken Bekijken
```bash
python run_rag_scraper.py --stats-only
```

## 📊 Output Formaten

### 1. Complete Dataset (`scraped_data_*.json`)
```json
{
  "url": "https://www.uwv.nl/werkgevers/ontslag",
  "title": "Ontslag aanvragen bij UWV",
  "content": "Volledige cleane text content...",
  "sections": [
    {
      "heading": "Wanneer ontslag aanvragen",
      "content": "Als werkgever moet u...",
      "level": 2
    }
  ],
  "chunks": [...],
  "metadata": {
    "domain": "www.uwv.nl",
    "category": "werkgevers",
    "language": "nl",
    "published_date": "2024-01-15"
  }
}
```

### 2. Vector Chunks (`vector_chunks_*.json`)
```json
{
  "id": "abc123_0",
  "text": "Ontslag aanvragen bij UWV. Als werkgever moet u...",
  "metadata": {
    "url": "https://www.uwv.nl/werkgevers/ontslag",
    "title": "Ontslag aanvragen bij UWV", 
    "heading": "Wanneer ontslag aanvragen",
    "category": "werkgevers",
    "domain": "www.uwv.nl",
    "language": "nl",
    "chunk_type": "section"
  }
}
```

## 🧩 RAG Integratie

### Vector Database Import

**Voor Pinecone:**
```python
import json
import pinecone
from sentence_transformers import SentenceTransformer

# Load chunks
with open('rag_data/vector_chunks_*.json', 'r') as f:
    chunks = json.load(f)

# Create embeddings
model = SentenceTransformer('all-MiniLM-L6-v2')

vectors = []
for chunk in chunks:
    embedding = model.encode(chunk['text'])
    vectors.append({
        'id': chunk['id'],
        'values': embedding.tolist(),
        'metadata': chunk['metadata']
    })

# Upload to Pinecone
index.upsert(vectors)
```

**Voor Chroma:**
```python
import chromadb
import json

client = chromadb.Client()
collection = client.create_collection("uwv_data")

with open('rag_data/vector_chunks_*.json', 'r') as f:
    chunks = json.load(f)

texts = [chunk['text'] for chunk in chunks]
metadatas = [chunk['metadata'] for chunk in chunks]
ids = [chunk['id'] for chunk in chunks]

collection.add(
    documents=texts,
    metadatas=metadatas,
    ids=ids
)
```

### RAG Query Example
```python
def search_uwv_info(query, top_k=5):
    # Search vector database
    results = collection.query(
        query_texts=[query],
        n_results=top_k,
        where={"domain": "www.uwv.nl"}  # Filter by domain
    )
    
    # Format context for LLM
    context = ""
    for i, doc in enumerate(results['documents'][0]):
        metadata = results['metadatas'][0][i]
        context += f"Bron: {metadata['title']}\n"
        context += f"URL: {metadata['url']}\n"
        context += f"Content: {doc}\n\n"
    
    return context
```

## ⚙️ Configuratie

Pas `scraper_config.json` aan voor:

- **Max pagina's** per site
- **Chunk grootte** (voor embeddings)
- **Content selectors** (CSS)
- **Categorieën** (automatische classificatie)
- **Output formaten**

## 🎛️ Geavanceerde Opties

### Custom Content Extraction
```python
scraper = RAGScraper()

# Voeg nieuwe site toe
scraper.content_selectors['nieuwe-site.nl'] = {
    'main_content': ['.content', '.main'],
    'title': ['h1', '.title'],
    'remove': ['.ads', '.navigation']
}
```

### Custom Chunking
```python
# Kleinere chunks voor specifieke content
chunks = scraper.chunk_content(
    content, 
    sections, 
    max_chunk_size=500  # Smaller chunks
)
```

## 📈 Monitoring

De runner toont real-time:
- Aantal gescrapede pagina's
- Gegenereerde chunks
- Categorieverdeling
- Voortgang per domein

## 🔍 Zoeken & Filteren

De metadata maakt geavanceerd zoeken mogelijk:

```python
# Zoek alleen werkgeversinformatie
results = collection.query(
    query_texts=["ontslag procedure"],
    where={"category": "werkgevers"}
)

# Zoek alleen recente content
results = collection.query(
    query_texts=["nieuwe regelgeving"],
    where={"scraped_at": {"$gte": "2024-01-01"}}
)

# Combine filters
results = collection.query(
    query_texts=["ww uitkering"],
    where={
        "$and": [
            {"domain": "www.uwv.nl"},
            {"category": "uitkeringen"}
        ]
    }
)
```

## 🚨 Best Practices

### Voor RAG Chatbots:
1. **Chunk size**: 500-1000 tokens optimaal voor most LLMs
2. **Metadata**: Gebruik voor bronvermelding en filtering
3. **Overlap**: 50-100 karakters tussen chunks voor context
4. **Deduplicatie**: Check content_hash voor duplicaten

### Voor Performance:
1. **Batch processing**: Upload chunks in batches van 100-1000
2. **Caching**: Cache embeddings om recomputation te voorkomen
3. **Incremental updates**: Scrape alleen nieuwe/gewijzigde content

## 🔧 Troubleshooting

**Te weinig content gevonden?**
- Check content_selectors in config
- Verhoog max_pages
- Controleer robots.txt compliance

**Chunks te groot/klein?**
- Pas chunk_size aan in config
- Check section extraction
- Overweeg custom chunking strategy

**Metadata incompleet?**
- Voeg CSS selectors toe voor metadata
- Check date extraction patterns
- Extend category keywords

## 📋 Checklist voor Vector Database

- [ ] Chunks gegenereerd (check vector_chunks_*.json)
- [ ] Embeddings model gekozen
- [ ] Vector database setup (Pinecone/Chroma/etc.)
- [ ] Metadata indexering geconfigureerd
- [ ] Search/filter queries getest
- [ ] RAG pipeline integration complete

## 🎯 Resultaat

Je krijgt een **productie-klare dataset** voor je RAG chatbot met:
- ✅ Cleane, gestructureerde content
- ✅ Intelligente text chunks
- ✅ Rijke metadata voor context
- ✅ Ready-to-use vector database format
- ✅ Geavanceerde zoek- en filtermogelijkheden

Perfect voor het bouwen van een UWV/Werk.nl kennisbot! 🤖