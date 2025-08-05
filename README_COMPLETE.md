# 🤖 Intelligent UWV/Werk.nl Scraper voor RAG Chatbot

**Complete productie-klare oplossing voor het verzamelen van Nederlandse arbeidsmarkt data**

Deze tool combineert open data, intelligente scraping, en JavaScript-rendering om een perfecte dataset te creëren voor je RAG (Retrieval-Augmented Generation) chatbot.

## 🎯 Wat doet deze tool?

✅ **Open Data Integration** - Automatisch checken van data.overheid.nl datasets  
✅ **Sitemap-based Scraping** - Efficiënt crawlen via XML sitemaps  
✅ **JavaScript Support** - Playwright voor moderne websites  
✅ **Clean Content Extraction** - Trafilatura voor perfect cleane tekst  
✅ **Smart Chunking** - Intelligente text splitting voor vector embeddings  
✅ **Vector Database Ready** - Direct importeerbare JSON chunks  
✅ **Rich Metadata** - Categorisatie, datum, bron info voor filtering  

## 🚀 Quick Start

### 1. Installatie
```bash
# Clone of download de bestanden
cd scrapers/

# Installeer dependencies
pip install -r requirements.txt

# Installeer Playwright browser (voor JS sites)
playwright install chromium
```

### 2. Basis gebruik
```bash
# Volledig scrapen (UWV + Werk.nl)
python run_intelligent_scraper.py --uwv-pages 500 --werk-pages 200

# Alleen UWV.nl
python run_intelligent_scraper.py --uwv-pages 1000 --werk-pages 0

# Snel scrapen (lagere delay)
python run_intelligent_scraper.py --uwv-pages 300 --delay 0.5
```

### 3. Resultaat bekijken
```bash
# Toon statistieken
python run_intelligent_scraper.py --stats-only

# Check output bestanden
ls intelligent_data/vector_chunks/
```

## 📊 Output Bestanden

Na het scrapen krijg je deze bestanden:

```
intelligent_data/
├── scraped_content/
│   └── raw_data_YYYYMMDD_HHMMSS.json     # Complete ruwe data
├── vector_chunks/
│   └── chunks_YYYYMMDD_HHMMSS.json       # RAG-ready chunks
└── stats_YYYYMMDD_HHMMSS.json            # Scraping statistieken
```

### Vector Chunks Format (Perfect voor RAG):
```json
{
  \"id\": \"abc123_0\",
  \"text\": \"UWV biedt werkloosheiduitkeringen aan mensen die...\",
  \"metadata\": {
    \"url\": \"https://www.uwv.nl/particulieren/ww\",
    \"title\": \"WW Uitkering Aanvragen\",
    \"category\": \"uitkeringen\",
    \"source_date\": \"2024-01-15\",
    \"chunk_type\": \"paragraph_group\",
    \"chunk_index\": 0,
    \"extracted_at\": \"2025-08-04T13:53:27\"
  }
}
```

## 🧠 RAG Integration Voorbeelden

### Met Pinecone
```python
import json
import pinecone
from sentence_transformers import SentenceTransformer

# Load chunks
with open('intelligent_data/vector_chunks/chunks_latest.json', 'r') as f:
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

### Met ChromaDB
```python
import chromadb
import json

client = chromadb.Client()
collection = client.create_collection(\"uwv_knowledge\")

with open('intelligent_data/vector_chunks/chunks_latest.json', 'r') as f:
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

### RAG Query Voorbeeld
```python
def ask_uwv_question(question, top_k=5):
    # Search vector database
    results = collection.query(
        query_texts=[question],
        n_results=top_k,
        where={\"category\": \"uitkeringen\"}  # Filter op categorie
    )
    
    # Format context for LLM
    context = \"\"
    for i, doc in enumerate(results['documents'][0]):
        metadata = results['metadatas'][0][i]
        context += f\"Bron: {metadata['title']}\\n\"
        context += f\"URL: {metadata['url']}\\n\" 
        context += f\"Content: {doc}\\n\\n\"
    
    # Send to LLM with context
    prompt = f\"\"\"
    Beantwoord de vraag op basis van de officiële UWV informatie:
    
    Vraag: {question}
    
    Context:
    {context}
    
    Antwoord:\"\"\"
    
    return llm.generate(prompt)

# Gebruik
answer = ask_uwv_question(\"Hoe lang duurt een WW uitkering?\")
```

## ⚙️ Geavanceerde Opties

### Alle CLI parameters:
```bash
python run_intelligent_scraper.py \\
  --uwv-pages 1000 \\        # Max UWV pagina's
  --werk-pages 500 \\        # Max Werk.nl pagina's  
  --delay 0.8 \\             # Seconds tussen requests
  --force-js \\              # Altijd JavaScript gebruiken
  --output-dir my_data \\    # Custom output directory
  --skip-opendata \\         # Skip open data check
  --stats-only               # Alleen statistieken tonen
```

### Custom configuratie in code:
```python
from intelligent_scraper import IntelligentScraper

scraper = IntelligentScraper(output_dir=\"custom_data\")

# Scrape specific URLs
urls = [\"https://www.uwv.nl/particulieren/ww\", \"https://www.uwv.nl/werkgevers\"]
for url in urls:
    data = scraper.scrape_url(url, use_js=True)
    if data:
        chunks = scraper.create_vector_chunks(data, chunk_size=800)
        print(f\"Created {len(chunks)} chunks from {url}\")
```

## 📋 Content Categorieën

De scraper categoriseert automatisch content:

- **uitkeringen** - WW, WIA, WAO, bijstand
- **werkgevers** - Werkgever informatie, regelgeving  
- **particulieren** - Burger/werkzoekende informatie
- **werk** - Vacatures, carrière, werk zoeken
- **nieuws** - Persberichten, actualiteiten
- **organisatie** - Over UWV, contact, beleid
- **algemeen** - Overige content

## 🔍 Zoeken & Filteren

Gebruik metadata voor geavanceerd zoeken:

```python
# Zoek alleen werkgeversinformatie
results = collection.query(
    query_texts=[\"ontslag procedure\"],
    where={\"category\": \"werkgevers\"}
)

# Zoek alleen recente content
results = collection.query(
    query_texts=[\"nieuwe regelgeving\"],
    where={\"extracted_at\": {\"$gte\": \"2024-01-01\"}}
)

# Combineer filters
results = collection.query(
    query_texts=[\"ww uitkering duur\"],
    where={
        \"$and\": [
            {\"category\": \"uitkeringen\"},
            {\"url\": {\"$regex\": \".*ww.*\"}}
        ]
    }
)
```

## 🛠️ Troubleshooting

### JavaScript errors
```bash
# Herinstalleer Playwright
playwright install chromium

# Test JS scraping
python -c \"from intelligent_scraper import IntelligentScraper; s=IntelligentScraper(); print(s.scrape_url('https://www.uwv.nl/', use_js=True))\"
```

### Lege chunks
```bash
# Check trafilatura versie
pip show trafilatura

# Test extraction
python -c \"import trafilatura; print(trafilatura.extract('<html><body>Test</body></html>'))\"
```

### Rate limiting
```bash
# Verhoog delay
python run_intelligent_scraper.py --uwv-pages 200 --delay 2.0

# Minder concurrent requests
# (wordt automatisch gehandeld door de scraper)
```

## 📈 Performance Tips

### Voor snelheid:
- Gebruik `--delay 0.5` voor sneller scrapen
- Skip `--force-js` als site geen JavaScript nodig heeft
- Limiteer pagina's: `--uwv-pages 200`

### Voor kwaliteit:
- Gebruik `--force-js` voor complete content
- Hogere delay: `--delay 1.5` voor stabiele resultaten
- Meer pagina's: `--uwv-pages 1000` voor completere dataset

## 🎯 Productie Deployment

### 1. Server Setup
```bash
# Install op server
pip install -r requirements.txt
playwright install chromium

# Run als daemon
nohup python run_intelligent_scraper.py --uwv-pages 2000 > scraper.log 2>&1 &
```

### 2. Monitoring
```bash
# Check progress
tail -f scraper.log

# Check disk usage
du -sh intelligent_data/

# Check statistics
python run_intelligent_scraper.py --stats-only
```

### 3. Automation
```bash
# Daily cron job
0 2 * * * cd /path/to/scrapers && python run_intelligent_scraper.py --uwv-pages 500 >> daily_scrape.log 2>&1
```

## 🔄 Data Updates

### Incremental Updates
```python
# Check voor nieuwe content
last_scrape = datetime(2024, 1, 1)
new_urls = scraper.get_sitemap_urls('https://www.uwv.nl/')

# Filter nieuwe URLs (implementeer zelf based on last modified)
# Scrape alleen nieuwe/gewijzigde content
```

### Vector Database Sync
```python
# Update bestaande chunks
existing_ids = set(collection.get()['ids'])
new_chunks = [chunk for chunk in chunks if chunk['id'] not in existing_ids]

# Add nieuwe chunks
if new_chunks:
    collection.add(...)
```

## 📊 Statistieken

Na scraping krijg je uitgebreide stats:

```
📊 FINAL SCRAPING STATISTICS
============================================
⏱️ Total time: 2:34:12
📄 Pages scraped: 847
🧩 Chunks created: 2,156
📈 Avg chunks per page: 2.5

📋 Content categories:
   - uitkeringen: 892 chunks
   - werkgevers: 654 chunks  
   - particulieren: 432 chunks
   - nieuws: 178 chunks

🌐 Domains:
   - www.uwv.nl: 1,678 chunks
   - www.werk.nl: 478 chunks

🔧 Extraction methods:
   - trafilatura: 743 pages
   - playwright+trafilatura: 104 pages
```

## 🤖 Next Steps: Je RAG Chatbot Bouwen

Met de gegenereerde data kun je nu:

1. **Vector Database** - Import chunks in Pinecone/Chroma/Weaviate
2. **Embeddings** - Genereer met OpenAI/Sentence-Transformers
3. **RAG Pipeline** - Bouw met LangChain/LlamaIndex
4. **Chatbot Interface** - Streamlit/Gradio frontend
5. **Production** - Deploy met FastAPI/Flask

### Voorbeeld RAG Stack:
```python
# 1. Vector Database (ChromaDB)
collection = chromadb.Client().create_collection(\"uwv_kb\")

# 2. Embeddings (SentenceTransformers)
model = SentenceTransformer('all-MiniLM-L6-v2')

# 3. RAG Pipeline (LangChain)
from langchain.vectorstores import Chroma
from langchain.llms import OpenAI

vectorstore = Chroma.from_documents(documents, model)
llm = OpenAI()

# 4. Query
def chat(question):
    docs = vectorstore.similarity_search(question, k=5)
    context = \"\\n\".join([doc.page_content for doc in docs])
    
    prompt = f\"Beantwoord op basis van UWV informatie:\\n{context}\\n\\nVraag: {question}\"
    return llm(prompt)
```

## 📞 Support

Voor vragen of problemen:
1. Check de logs: `tail -f scraper.log`
2. Test individuele componenten
3. Check requirements en dependencies
4. Verhoog delays bij rate limiting

## 🎉 Klaar!

Je hebt nu een complete, productie-klare scraping oplossing die:
- ✅ UWV.nl en Werk.nl intelligent scraped
- ✅ Vector database ready chunks genereert
- ✅ Rijke metadata bewaard voor filtering
- ✅ Geschikt is voor professionele RAG chatbots

**Happy Building! 🚀**