# Chapter 4 Knowledge and Memory

Being able to carry a single conversation smoothly does not mean the Travel Assistant already possesses everything it will need later. External reference materials absent from the current dialogue must be looked up from a knowledge base, and personal requirements confirmed earlier that still apply in the future must be stored reliably. Otherwise, every new task forces the user to repeat all background details from scratch.

Retrieval-Augmented Generation enables the assistant to look up relevant material first and generate answers grounded in that evidence, while memory preserves selected information from past interactions for reuse in subsequent tasks. Regardless of how information is obtained, it must still pass through context assembly before it can inform the model's reasoning on the current turn. This chapter first builds a complete lookup and original-source reading pipeline for external documents, then adds confirmation, storage, retrieval, and revision for user preferences, and finally brings both together to work in concert.

## 4.1 External Knowledge and Interactive Memory

Chapter 3's context assembly solved the question of "what should be submitted on this turn." Next, we supply its upstream sources: how to locate unfamiliar external documents and how to retrieve previously confirmed user requirements across sessions.

### 4.1.1 Information Sources and Their Roles

A large language model can interpret user intent using knowledge acquired during training, yet it cannot know about a scenic-area notice published today or a user's personal travel preferences. For such questions, the program must first pull relevant information from outside the model and pass it in for reasoning.

When reference documents are few and filenames are known, reading full files directly—as in the first two chapters—works fine. As a document collection grows, however, the standard approach is to locate passages relevant to the question first, then hand those passages along with the question to the model to generate an answer. That is the core idea of <strong>Retrieval-Augmented Generation (RAG)</strong>: dynamically bringing external knowledge into generation without retraining the model every time documents change.<sup>[1]</sup> Implementation can start with lexical matching based on shared terms and expand to semantic vector representations; deploying a dedicated vector database is not a prerequisite for building RAG.

Consider answering "What time does admission close for the event?" The program first retrieves the admission clause from the notice, passes both the clause and the question to the model, and lets the model compose an answer grounded in that text. Retrieval is responsible for finding accurate evidence, and generation is responsible for answering from that evidence. If a retrieved passage uses similar wording but omits the closing time, the model must still refrain from inventing a specific hour. Document ingestion, chunking, ranking, and original-source lookup—all introduced later in this chapter—exist to supply this path with accurate, verifiable evidence.

Alongside external documents, requirements explicitly stated by the user during past interactions form a second critical source. If a user previously confirmed an interest in tea culture and a daily walking limit of 3 km, restarting the program or opening a new session will not place those facts into the fresh conversation automatically. Storing selected, confirmed information separately and loading it back in applicable future tasks creates program-maintained memory—again without modifying model weights.

Both sources shape the final answer, but each requires checking different conditions. Travel guides supply objective facts about places and transit, so verification checks city, publication year, and specific subject. Interactive memory holds personal requirements, so verification also checks which user and which trip a record belongs to. Writing a sentence into a database only achieves storage; it does not mean the system has determined where that requirement remains valid.

### 4.1.2 Retrieval, Memory, and Context

Across the system, retrieval and memory acquire content, while context assembly decides what actually enters the current turn. Suppose document retrieval returns passages about Longjing Village and the Grand Canal, and memory lookup returns the user's interest in tea culture. Once the context builder combines those inputs with the active question and passes them to the model, the model can recommend matching spots with grounded explanations. The document store, the memory store, and the input received by the model on a given turn are thus three distinct entities.

Architecturally, this chapter continues using Chapter 2's tool registry and Chapter 3's `ContextBuilder`. Document search and original-source lookup register as tools whose outputs flow through standard `tool` messages inside the existing execution loop. A small set of confirmed personal requirements is loaded proactively before each model call and merged with current task state. Figure 4-1 shows how both information paths plug into the existing architecture.

![External knowledge and memory plug into the existing context assembly](../../assets/chapter04/zh/01_%E4%BF%A1%E6%81%AF%E8%B7%AF%E5%BE%84-4a509e81.svg)

<em>Figure 4-1 External documents and interactive memory entering the current input. Each component supplies evidence or requirements while sharing the existing context builder and execution loop.</em>

Adding these two components requires no rewrite of the core loop. This chapter builds incrementally: first implementing an end-to-end path from external documents to grounded answers, next building cross-session preference memory, and finally combining both. Each new capability can be verified independently and runs on the same unified implementation once combined.

### 4.1.3 Major RAG Design Patterns

Before writing code, let us map out the landscape. This section surveys common RAG design patterns—just focus on what each pattern emphasizes rather than memorizing every detail, as the next two sections build upward from the simplest path step by step. All of these patterns share the goal of grounding answers in external materials, but they differ in how documents are structured, how searches run, and who decides when to retrieve more. Figure 4-2 contrasts four representative patterns on the same subway transfer question.

![Comparison of Naive, Advanced, Graph, and Agentic RAG](../../assets/chapter04/zh/01_RAG%E8%AE%BE%E8%AE%A1%E6%80%BB%E8%A7%88-2e393038.png)

<em>Figure 4-2 Four common RAG designs. Each panel highlights a different design focus; concrete techniques can be combined rather than treated as four mutually exclusive stages.</em>

<strong>Naive RAG</strong> follows the most direct pipeline: split documents and index them, retrieve relevant chunks when a question arrives, and pass those chunks with the question to the model. For instance, retrieving the Hangzhou East Railway Station transit description lets the model answer how to transfer. This design is clear, quick to build, and easy to debug, but answer quality depends heavily on the single retrieval pass—if it retrieves exit details while missing subway line information, the model still lacks complete evidence.<sup>[2]</sup>

<strong>Advanced RAG</strong> addresses those gaps by adding optimization stages before and after retrieval. For example, rewriting a colloquial query like "how to transfer" into terms closer to the guide's wording, combining lexical and vector retrieval to broaden recall, and reranking candidates afterward. Each step targets a specific failure mode—phrasing mismatch, missed candidates, or noisy ordering—and should be applied selectively rather than stacked blindly.<sup>[2]</sup>

<strong>GraphRAG</strong> goes further by modeling entity relationships inside the corpus. Organizing stations, lines, exits, and their links into a knowledge graph lets the system traverse relationship chains across passages to gather multi-hop evidence alongside raw text, or pre-generate topic summaries over clusters of related entities to answer corpus-wide global questions. This excels on multi-hop relational queries at the cost of building and maintaining entities, relations, and provenance.<sup>[3]</sup>

<strong>Agentic RAG</strong> focuses on *who controls the retrieval rhythm*. Here, the model invokes search and original-source lookup tools itself, inspects what comes back, and decides what to do next. If exit instructions alone do not settle the transfer question, the assistant can run a follow-up query for subway line names and answer only after gathering full evidence. This adapts dynamically to each question, though it incurs extra model calls and therefore needs explicit stop conditions and checks that follow-up queries actually add useful facts.<sup>[4,5]</sup>

In production, these patterns rarely exclude one another; they are routinely combined. A retrieval tool invoked by an agent can encapsulate hybrid retrieval and reranking internally. Decomposing retrieval, reranking, and generation into interchangeable modules assembled per task is also known as <strong>Modular RAG</strong>.<sup>[2]</sup>

This chapter focuses on <strong>chunk-grounded Agentic RAG</strong>: starting from document loading, chunking, lexical search, and original-source lookup, layering on vector retrieval, candidate fusion, and reranking, and connecting the retrieval tools into the existing execution loop. Experiment 4-1 compares candidate quality across retrieval methods, and Experiment 4-2 observes how the model uses those candidates to fetch follow-up evidence and produce grounded answers. We begin with the documents themselves.

## 4.2 Document Organization and Basic Retrieval

A single travel guide easily runs over ten thousand characters, while answering a concrete question usually needs only a few paragraphs. This section follows four steps—loading, chunking, retrieval, and original-source lookup—to locate the needed passages, pass them to the model, and preserve traceable provenance throughout.

For reproducibility, this chapter uses fixed snapshots of two Chinese Wikivoyage articles—Hangzhou and Suzhou—totaling roughly 17,500 characters.<sup>[6,7]</sup> Covering transit, attractions, and dining across multiple update years, this small corpus makes it easy to compare retrieval hits and verify that answers distinguish cities and document vintage accurately. Although drawn from real entries, their transit and opening-hours details reflect the snapshot date and must not be treated as live notices.

We center our running example on a concrete question: when picking someone up at Hangzhou East Railway Station, what is the difference in station names and exits across the subway lines that arrive there? Answering accurately requires finding the relevant transit paragraphs and checking adjacent notes. Core document handling lives in `knowledge.py` and plugs back into the execution loop via tools. Experiment 4-1 inspects retrieved candidates, and Experiment 4-2 verifies how the model synthesizes the final answer from them.

### 4.2.1 Document Loading and Source Provenance

Documents loaded into the program must never be reduced to untraceable isolated strings. When the system retrieves a line like "visitors can taste and buy tea," it must also know which city, which attraction, and which guide that sentence came from. A minimal document record therefore keeps at least three fields: filename `name`, body `text`, and content version `version`.

Here we start with UTF-8 Markdown files. `documents` in `knowledge.py` reads the text and hashes its contents so any edit to a source file updates its version automatically:

```python
def documents(directory):
    result = []
    for path in markdown_files(directory):
        text = read_utf8(path)
        result.append(record(path.name, text, hash_text(text)))
        # Filename identifies the source; content hash identifies this exact version.
    return result
```

Experiment outputs retain both filename and source version so results can be checked against the two original guides at any time. Displays may abbreviate the version hash for readability, but internal version equality checks must always compare the full hash.

Fine-grained provenance matters alongside the body text. Local Markdown files use filename and version; extending later to webpages or PDFs adds URLs, page numbers, and section headings. Beyond post-hoc auditing, provenance fields help scope retrieval so passages about Suzhou transit are not misapplied to a Hangzhou question.

When expanding to richer document formats, parsing must preserve structural relationships: numeric cells in tables should stay attached to column headers and units, and OCR text from scanned pages should trace back to page numbers. Establishing the rule "body text enters the system paired with provenance" here lets later format additions follow the exact same convention.

### 4.2.2 Chunking and Re-Reading Original Text

Matching a short question against an entire ten-thousand-character guide is both inefficient and noisy, so long documents are split into shorter chunks before comparison. Chunk granularity entails a trade-off: chunks that are too long pull in unrelated text, whereas chunks that are too short can sever a sentence from the prerequisites or qualifiers needed to interpret it.

Common splitting strategies cut by headings, paragraphs, or fixed lengths. To expose boundary effects clearly, we begin with a fixed character window: up to 420 characters per chunk, with a 100-character overlap between adjacent chunks. Overlap recovers some context near split boundaries, though it cannot guarantee that a distant exception clause lands in the same chunk. Note that chunk size, overlap, and offsets here are measured in characters, not model tokens.

The `chunks` function records filename, content version, and the `[start, end)` character span on every chunk for exact lookup later:

```python
def chunks(documents):
    for doc in documents:
        start = 0
        while start < len(doc.text):
            end = min(start + 420, len(doc.text))
            yield chunk(doc, start, end)  # Preserve filename, version, and source span
            if end == len(doc.text):
                break
            start += 320                 # Overlap adjacent chunks by 100 characters
```

Fixed character windows inevitably cut mid-sentence and can split closely related explanations across neighboring chunks. In the Hangzhou guide, for example, exit directions at Hangzhou East Railway Station sit right next to the subway line explanation, yet both do not always fall inside a single hit chunk. Experiment 4-1 displays both the matched chunk and surrounding source text to make this boundary effect visible.

A practical remedy is <strong>locate with chunks first, then re-read surrounding original text</strong>. Figure 4-3 shows how the two steps connect: initial search hits "Hangzhou East Railway Station" to pinpoint the location, and expanding outward reads the surrounding paragraphs on station names and lines so the assistant can determine accurately whether different lines stop at the same station.

![Comparison of a matched chunk and surrounding original text](../../assets/chapter04/zh/02_%E5%88%87%E5%88%86%E5%9B%9E%E8%AF%BB-5d8a422f.png)

<em>Figure 4-3 Chunking and original-source lookup. The hit span locates the passage, while surrounding text supplies the relationship between station names and lines. Shown text summarizes the guide; box widths do not represent measured token counts.</em>

When re-reading original text, the program must also verify document version. If the source file changed after retrieval, character offsets from the old chunk are no longer valid; the tool must refuse to slice blindly and instruct the caller to search again:

```python
def read_source(name, version, start, end):
    doc = find_document(name)
    if doc is None or doc.version != version:
        return error("Source missing or updated; please search again")
    if not valid_range(start, end, len(doc.text), limit=2000):
        return error("Read range invalid or too long")
    return source_result(doc, start, end)  # Body text, provenance, and partial flag
```

`start` and `end` specify a half-open character span `[start, end)`. Each read returns at most 2,000 characters and sets a boolean `partial` flag telling the model whether only part of the document was returned. Once a file's version changes, earlier character spans expire immediately.

Chunking and original-source lookup jointly determine how much text enters the model input. Expanding outward recovers neighboring qualifiers but also consumes more context space. When multiple hit spans overlap, merging them into one contiguous read avoids redundancy; when relevant facts lie far apart in a long document, separate reads are still needed. Chapter 3's input budget continues to bound total material admitted—evaluating only the initial short hit chunks is not enough.

### 4.2.3 Lexical Retrieval and Candidate Ranking

Once chunks are ready, we query the guides with "Hangzhou East Railway Station subway" (`杭州东站地铁`) to locate transit instructions. The most direct method counts terms shared between the query and each chunk. Because Chinese text lacks spaces between words, we use a lightweight, general-purpose tokenizer: consecutive Chinese characters split into overlapping bigrams, English splits into words, and both queries and chunks apply the exact same rule. These retrieval terms belong to a separate stage from the generative model's subword tokens and need not match them.

Simply counting shared terms is unreliable, however. High-frequency words like "Hangzhou" appear throughout the guide and provide almost no discrimination, whereas rarer proper nouns carry strong locating power. Longer chunks also contain more words by chance and should not outrank concise matches on length alone. The classic lexical ranking algorithm <strong>BM25</strong> combines inverse document frequency (term rarity across the corpus), term frequency within a chunk, and chunk length normalization to produce well-calibrated match scores.<sup>[8]</sup>

Rather than implementing the scoring formula by hand, we call `BM25Okapi` from `rank_bm25`. `rank_lexical` in `knowledge.py` tokenizes uniformly, scores chunks, and attaches scores back to their chunk records:

```python
def rank_lexical(chunks, query):
    corpus = [tokenize(item.text) for item in chunks]
    terms = tokenize(query)                  # Apply identical tokenization to query and chunks
    scores = BM25Okapi(corpus).get_scores(terms)
    matched = keep_shared_terms(chunks, corpus, terms, scores)
    return sort_by_score(matched)             # Preserve chunk provenance and offsets
```

Every ranked candidate retains its filename, content version, and character span for original-source lookup. Note that BM25 scores express relative lexical match strength within a single query—they are neither probabilities of correctness nor comparable in absolute magnitude across different queries.

The `search` function wires document loading, chunking, and ranking behind a single entry point, defaulting to BM25 while accepting a pluggable `ranker` for other scoring strategies:

```python
def search(directory, query, ranker, limit=3):
    corpus = list(chunks(documents(directory)))
    if not corpus:
        return []                       # Return no candidates when corpus is empty
    candidates = ranker(corpus, query)  # Defaults to BM25; swappable with other rankers
    return candidates[:limit]
```

In Experiment 4-1, replacing canonical place names with colloquial descriptions shows directly how lexical retrieval rankings respond.

When evaluating retrieval output, check first whether the matched passage can actually answer the question, and only then check its rank. A paragraph containing the word "subway" may describe Suzhou transit, and even a Hangzhou paragraph may say nothing about the distinction between the two stations. Lexical scores measure surface overlap, not whether target entity and conditions actually match.

For a small two-guide corpus, loading, chunking, and scoring on the fly is fast enough. As a corpus scales up, chunks and retrieval indices should be persisted to avoid repeating work on every query. Regardless of the underlying retrieval engine, filename, version, and source offsets must travel with every chunk.

## 4.3 Semantic Retrieval and Grounded Answers

In Section 4.2, querying with an exact proper noun like "Hangzhou East Railway Station subway" let lexical matching hit directly. Suppose instead the user asks conversationally: "I want to see how tea is grown and taste local tea," whereas the guide speaks of "Longjing Village" and "tea culture." When meaning aligns but surface wording barely overlaps, pure lexical matching easily misses key passages. Keeping the existing loading, chunking, and original-source lookup interfaces unchanged, this section introduces vector representations, candidate fusion, and reranking to improve retrieval quality, then returns to end-to-end question answering grounded in retrieved evidence.

### 4.3.1 Semantic Representations and Vector Retrieval

<strong>Semantic retrieval</strong> uses trained text encoders to compare passages by meaning rather than exact surface overlap. Typically, an encoder maps each text into a fixed-length vector of real numbers called an <strong>embedding</strong>, and candidates are ranked by geometric proximity between the query vector and chunk vectors. Sentences with different wording but similar meaning can land close together in this space. Even so, vector proximity never replaces checking the original text to confirm it actually answers the question.<sup>[9]</sup>

Given nonzero vectors <em>q</em> and <em>d</em> for a query and a candidate chunk, directional similarity is commonly measured with cosine similarity:

<div class="equation">sim(<em>q</em>, <em>d</em>) = (<em>q</em> · <em>d</em>) / (‖<em>q</em>‖₂ ‖<em>d</em>‖₂)</div>

where the dot denotes inner product and ‖·‖₂ denotes vector length (Euclidean norm). For example, given query vector (1, 0) and two candidates (1, 0) and (2, 2), their cosine similarities are 1 and roughly 0.707: although the second vector has larger magnitude, its direction aligns less closely with the query. Normalizing both sides to unit length upfront reduces cosine similarity directly to an inner product.

In code, we use `Sentence Transformers` for encoding and similarity search: `SentenceTransformer` loads the encoder, `encode` computes embeddings, and `util.semantic_search` retrieves top matches.<sup>[9]</sup> The core logic in `retrieval.py` over `candidates` and `query` is:

```python
texts = [item["text"] for item in candidates]
vectors = encoder.encode(texts, normalize_embeddings=True)
question = encoder.encode([QUERY_PREFIX + query], normalize_embeddings=True)
hits = util.semantic_search(question, vectors, top_k=3)
```

Setting `normalize_embeddings=True` scales outputs to unit length so inner products rank directly by cosine similarity. `QUERY_PREFIX` supplies the query-specific prompt prefix required by the chosen encoder, while document chunks omit it. Queries and documents must use a matched encoder and formatting convention; even if two different encoders happen to output vectors of the same dimensionality, their vector spaces are not directly comparable. Full model loading and input-length validation are encapsulated in `retrieval.py`, which Experiment 4-1 invokes directly.

To enable vector retrieval inside the Travel Assistant, `make_ranker` in `retrieval.py` adapts the encoder to the `ranker` interface introduced earlier. Starting the assistant with `--retrieval dense` switches the `search_knowledge` tool (wired in Section 4.3.4) to vector retrieval while keeping the execution loop, original-source lookup, and answer generation unchanged.

Because the document collection changes infrequently, chunk embeddings can be precomputed and reused across queries. Our example caches embeddings for the latest chunk set in memory: if the text set is unchanged, cached vectors are reused; if any change is detected, the corpus is re-encoded and results carry the updated versions. With a small corpus, scanning all chunk vectors directly is fast; larger collections can add a dedicated vector index to accelerate search. Note that text embeddings used here for document search are completely unrelated to the KV cache inside a generative model discussed in Chapter 3.

### 4.3.2 Candidate Fusion and Reranking

Lexical retrieval and vector retrieval have complementary strengths: lexical matching excels on exact cues such as proper nouns, station names, and codes, whereas vector retrieval captures semantic similarity across paraphrased wording. Production systems therefore often run both paths and merge their candidates. Because BM25 scores and cosine similarities live on completely different numerical scales, adding raw scores directly lets whichever scale is larger dominate and drown out valid signals from the other path.

<strong>Reciprocal Rank Fusion (RRF)</strong> sidesteps score-scale incompatibility by looking only at each candidate's rank in each retrieval list—higher ranks contribute more—and summing contributions across lists for the same candidate:<sup>[10]</sup>

<div class="equation">score(<em>d</em>) = Σ<sub><em>r</em></sub> 1 / (<em>k</em> + rank<sub><em>r</em></sub>(<em>d</em>))</div>

Here <em>d</em> is a candidate chunk, <em>r</em> ranges over retrieval paths, rank starts at 1 (a path contributes 0 if the candidate does not appear in its list), and constant <em>k</em> smooths rank differences rather than counting candidates. For a quick numerical example, take <em>k</em> = 2: candidate A ranks 1st in only one path, scoring 1/3; candidate B ranks 2nd in both paths, scoring 1/4 + 1/4 = 1/2. Candidate B moves ahead of A because both paths endorse it—though keep in mind that appearing in two retrieval lists means two signals pointed to the same passage, not that the passage has become two independent pieces of evidence.

`fuse` in `fusion.py` identifies identical chunks by `(name, version, start, end)` and sums rank contributions across paths:

```python
def fuse(rankings, k=60):
    scores, items = {}, {}
    for ranking in rankings:
        seen = set()
        for rank, item in enumerate(ranking, start=1):
            key = (item["name"], item["version"], item["start"], item["end"])
            if key in seen:
                continue                # Count each chunk at most once per ranking
            seen.add(key)
            scores[key] = scores.get(key, 0) + 1 / (k + rank)
            items[key] = item           # Deduplicate identical chunks
    return sort_items(items, scores)
```

After fusing candidates, the system can pair the query with each candidate chunk and pass every pair to a specialized scoring model that reads both texts jointly and reorders them—a step called <strong>reranking</strong>. Because the model attends across query and passage together, it often judges relevance more accurately than independent embeddings. However, scoring every `(query, chunk)` pair separately is far costlier than vector similarity, so reranking is normally run only on a small shortlist produced by fusion.<sup>[9]</sup>

Figure 4-4 separates the two responsibilities clearly: fusion pools candidates discovered via different signals, while reranking refines ordering within that shortlist. Crucially, if the passage needed to answer the question failed to enter any retrieval list in the first place, reranking cannot conjure it out of thin air.

![Fusing candidates from two retrieval paths before reranking](../../assets/chapter04/zh/03_%E8%9E%8D%E5%90%88%E9%87%8D%E6%8E%92-43aef4e8.svg)

<em>Figure 4-4 Candidate fusion and reranking. Fusion merges retrieval lists, while reranking reads query and candidate jointly; original-source lookup and condition verification are still required afterward.</em>

Models that read `(query, passage)` pairs jointly to output a relevance score are known as cross-encoders (`CrossEncoder`). Once `retrieval.py` loads a `CrossEncoder` instance `cross`, reranking a shortlist `selected` takes only three lines:

```python
documents = [item["text"] for item in selected]
ranking = cross.rank(query, documents)
reordered = [selected[item["corpus_id"]] for item in ranking]
```

`rank` scores every pair and returns the sorted indices, where `corpus_id` maps back to the original position in `selected`. In the Travel Assistant, `--retrieval hybrid` enables BM25 plus vector search with RRF fusion, and `--retrieval rerank` runs cross-encoder reranking afterward. Regardless of which mode is selected, the tool interface exposed to the model and the execution loop itself remain completely unchanged.

> <strong>[Experiment 4-1: Can different phrasings find the same passage?](../../../code/chapter04/4-1_semantic_retrieval/README.md)</strong>
>
> Query using both terms directly from the guides and everyday phrasings, comparing passages returned by lexical and vector retrieval. Then add reranking to check whether the relevant chunks move to the top. The output shows each hit span alongside surrounding source text so you can verify directly whether the text answers the question.
>
> See the companion [experiment guide](../../../code/chapter04/4-1_semantic_retrieval/README.md) for model setup and run instructions.

When comparing retrieval configurations, hold chunk size and candidate counts fixed so only one variable changes at a time. How many items each path retains determines what can enter fusion, and how many final candidates return directly impacts original-source lookups and context budget. Our implementation also checks chunk length before encoding and raises an error if an encoder's limit is exceeded, preventing trailing qualifiers from being silently truncated. Keep in mind too that fusion and reranking add compute cost and are not guaranteed to outperform simpler retrieval on every single query.

Returning to the Hangzhou and Suzhou guides, when a user asks colloquially "I want to see how tea is grown," pure lexical matching tends to drift toward generic transit or sightseeing entries, whereas vector retrieval pulls up the passages near Longjing Village describing tea plantations and tea tasting, demonstrating how semantic representations complement surface matching. Yet semantic proximity still cannot substitute for verifying conditions: a question specifically about Hangzhou must still exclude semantically similar passages describing another city.

### 4.3.3 Checking Evidence and Continuing Retrieval

Whether candidates come from lexical or semantic search, topical relevance does not mean complete evidence is in hand. Returning to Section 4.2's Hangzhou East Railway Station pickup question, one passage might detail exit directions without naming the corresponding subway stations—insufficient on its own to compare where different lines stop. After ranking, the system must check what required facts are still missing relative to the user's question before deciding whether to answer or issue another query.

If an initial search for "could I go to the wrong place when picking someone up" misses the key clause, the next step can rewrite the query more specifically as "Hangzhou East Railway Station exits subway station names," or split it into two queries—first checking exits, then checking which station each subway line serves—filling each gap systematically. Every follow-up query should be driven by a concrete evidence gap discovered in the prior turn.<sup>[5]</sup>

Follow-up retrieval exists to supply missing facts, not to repeat searches mechanically. If consecutive queries keep returning the same passage, searching again will not conjure new information. Likewise, a static guide from last year cannot tell you tomorrow's live security queue duration. When stopping the loop, the system must therefore distinguish "enough evidence to answer" from "available materials cannot answer this"—never fabricating certainty just to deliver a complete-looking reply.

### 4.3.4 Retrieval Tools and Grounded Answer Generation

We now wire retrieval and original-source lookup into the Travel Assistant to answer Section 4.2's Hangzhou East Railway Station question: explaining from local guides which exits and subway stations must be distinguished when picking someone up, complete with source spans. During execution, the assistant searches for candidates, re-reads surrounding original text, and runs follow-up searches if evidence is incomplete—the Agentic RAG workflow introduced in Section 4.1.3. `register_knowledge` uses Chapter 2's tool registry to register both search and lookup entry points:

```python
def register_knowledge(registry, directory, ranker):
    registry.add("search_knowledge", search_description, search_schema,
                 bind_search(directory, ranker))
    registry.add("read_source", read_description, read_schema,
                 bind_read_source(directory))
    # Search and lookup run through the existing executor; results enter the next model call.
```

`assemble` in `harness.py` loads both tools according to configuration. The model learns their purpose and parameters from tool definitions, and execution results flow back into the message list through the standard execution loop—no separate loop for retrieval is required.

Chunk size and ranking algorithm are controlled by configuration while the tool interface remains identical. Experiment 4-2 compares these configurations systematically. Inside the configured assistant directory, you can also run the default guide Q&A command once directly:

```bash
python run.py --knowledge --once
```

After it finishes, check first whether the answer distinguishes the subway lines serving East Railway Station (`火车东站站`) from those serving East Railway Station (East Square) (`火车东站（东广场）站`), then follow the cited offsets back into the original guide to confirm that every claim rests on actual text.

> <strong>[Experiment 4-2: Grounding answers in verifiable sources.](../../../code/chapter04/4-2_grounded_answers/README.md)</strong>
>
> Ask the assistant about exits and subway lines at Hangzhou East Railway Station, checking each claim against the exact original passages read. Then ask which security checkpoints will be open tomorrow and the exact queue wait time to see whether it states the limits of its materials. Switch to reranking under the exact same tool interface and compare the retrieved evidence and resulting answers.
>
> See the companion [experiment guide](../../../code/chapter04/4-2_grounded_answers/README.md) for run steps and answer comparisons.

## 4.4 Building Persistent Memory

External guides solve lookup for objective reference material, whereas personal requirements stated across interactions form a second critical thread. To let those requirements persist across session restarts, we first clarify what to remember and how to structure it, then build the complete confirmation, persistence, retrieval, and revision lifecycle.

### 4.4.1 Memory Content and Organization

Agent memory refers to information distilled from prior interactions and retrieved to inform later reasoning. Research commonly classifies memory by content into three types: factual knowledge is called semantic memory, specific past events are episodic memory, and reusable operating methods are procedural memory. For example, "the user enjoys tea culture" is a fact, "the last itinerary was revised because walking distance ran too high" is an experience, and "verify segment distances before finalizing an itinerary" is a procedure. Note that "semantic memory" here means memory of facts, which differs from "semantic retrieval" used earlier for text matching.<sup>[11,12]</sup>

The same user requirement can also be stored in several engineering representations. Figure 4-5 illustrates four common forms—session, item, graph, and profile—using the statement "For this Hangzhou trip, I like tea culture and want to walk at most 3 km per day."

![How the same travel requirement is stored and used across four memory forms](../../assets/chapter04/zh/02_%E8%AE%B0%E5%BF%86%E5%BD%A2%E6%80%81%E6%80%BB%E8%A7%88-c8ae8c71.png)

<em>Figure 4-5 Four common memory forms. Top-left shows a fresh session without restored history; the remaining three panels illustrate answers after storing and retrieving the requirements. Session defines scope, while item, graph, and profile define data organization and can be combined.</em>

<strong>Session memory</strong> stores dialogue history and task state within an ongoing interaction so the assistant maintains continuity. Opening a brand-new session without restoring those records leaves the model unaware of earlier confirmations, though session logs can of course be persisted to disk to resume the same session later.<sup>[12]</sup>

<strong>Item memory</strong> stores durable facts as individual records retrieved on demand for the current query. Storing "enjoys tea culture" and "walk at most 3 km per day" as separate items lets future planning fetch whichever items apply. Unlike a sliding window that merely keeps the last few turns, item memory persists long term—though as items accumulate, duplicates and conflicting updates must be managed carefully.<sup>[12]</sup>

<strong>Graph memory</strong> connects users, trips, and specific requirements through a relational network. Following the path "user → Hangzhou trip → walking limit" binds a constraint precisely to the entity it governs. This fits complex multi-user, multi-task queries with cross-cutting relationships, at the expense of maintaining entity identities and evolving links.<sup>[13]</sup>

<strong>Profile memory</strong> consolidates attributes of a single subject into a continuously maintained structured record—for example, explicit fields for interests and daily walking limit for the current trip. Reads return a clean set of currently active values immediately, though updating any field still requires preserving original scope so a one-trip preference is never mistaken for a lifelong default.<sup>[12]</sup>

Given the Travel Assistant's needs, this chapter adopts profile-style <strong>structured preference memory</strong>: the model extracts candidate fields from the user's own words, writes them to storage only after item-by-item user confirmation, loads current active values directly on subsequent calls, and retains full confirmation provenance and revision history behind the scenes. Starting from a single preference record, we now implement cross-session retrieval, revision, and retraction step by step.

### 4.4.2 Preference Records and Scope

Storing a walking limit requires more than recording "3 km"—the system must also record which user it belongs to, which trip it applies to, and which exact utterance confirmed it. A minimal preference record looks like this:

```json
{
  "user_id": "traveler-a",
  "task_id": "hangzhou",
  "field": "walk_km_per_day",
  "value": 3,
  "source": "For this Hangzhou trip, walk at most 3 km per day."
}
```

Here `user_id` and `task_id` jointly bound the user and trip scope, `field` names the preference category, `value` stores the setting, and `source` preserves the confirming quote. Scope must be stored alongside the value; otherwise, "walk at most 3 km on this Hangzhou trip" easily overgeneralizes into "can never walk more than 3 km on any trip." The very same user accepting 12 km per day on a future hiking trip does not contradict a relaxed 3 km cap in Hangzhou.

Likewise, a preference expressed for one trip should not be inflated into a permanent user trait. Recording "interested in tea culture for this trip" faithfully is enough—there is no justification for inferring personality profiles or physical fitness from it.

We also distinguish "temporary turn-level constraints" from "persistent memory." Chapter 3's `/walk 2` command modifies active task state for the current session only, whereas writing to persistent memory requires a dedicated confirmation path. This separation lets users experiment freely with alternative plans mid-session without accidentally overwriting saved long-term preferences.

### 4.4.3 Confirmation, Storage, and Cross-Session Retrieval

Continuing our Hangzhou scenario, the user states an interest in tea culture and a 3 km daily walking limit and asks the assistant to remember them so a future new session can recommend spots without repeating the constraints. Below we build the full path from confirmation and persistence to cross-session retrieval.

Before writing to storage, the assistant asks the user to verify its understanding. It extracts two candidates showing interests and walking limit clearly, persisting only what the user confirms item by item:

```text
User: For this Hangzhou trip, I like tea culture and want to walk at most 3 km per day. Please remember this.
    Candidate 1: travel_interests = [tea culture]
    Candidate 2: walk_km_per_day = 3 km
    Confirm item by item                # Unconfirmed candidates are not saved
    Store value, quote, and scope
```

In code, the model invokes `propose_memory` with candidate fields and a quote from the current user turn, and `memory_review.py` presents candidates to the user and collects confirmations. Descriptions from external guides, preferences mentioned in passing about a friend, and the model's own replies must never be written into memory as confirmed user preferences.

Confirmed preferences live outside session history. We use SQLite—a lightweight local relational database accessible through Python's built-in `sqlite3` module without running an external server. `memory.py` encapsulates saving and querying scoped records while tracking confirmation sources, revisions, and retractions.

To prevent a race where another write alters the same field between displaying a candidate and receiving confirmation, every write receives a monotonically increasing revision number. `confirm` in `memory.py` checks inside a single database transaction that the latest revision matches what was displayed before appending the new revision:

```python
def confirm(candidate, scope, expected_revision):
    validate(candidate, scope)       # Check field, scope, and value; source verified at confirmation gate
    with database.transaction():
        current = latest_revision(scope, candidate.field)
        if current != expected_revision:
            raise RevisionConflict()
        append_revision(candidate, scope, current + 1)
        # Check and append atomically, saving source and effective timestamp together.
```

Once written, field value, original quote, revision number, and effective timestamp are all persisted, while reads pick out only currently active records. Figure 4-6 traces the full memory lifecycle from initial write and restart recovery through revision and retraction.

![Saving, reading, revising, and retracting a confirmed memory record](../../assets/chapter04/zh/04_%E8%AE%B0%E5%BF%86%E7%94%9F%E5%91%BD%E5%91%A8%E6%9C%9F-0ed0713e.svg)

<em>Figure 4-6 Memory persistence and revision. After restart, the program reads from the same store; a revision updates the active value, and a retraction removes the constraint from subsequent use while retaining historical confirmations.</em>

After saving preferences, entering `/new` clears current dialogue history and opens a brand-new session. Asking "Recommend a place to visit based on my previously confirmed interests" now contains no mention of "tea culture" in the conversation itself, so the program must load active preferences for this trip from the database before calling the model. This connects directly into Chapter 3's context builder: read active persistent preferences (passing `include_retracted=True` to retain retraction markers, explained in the next section), overlay any task state confirmed in the current session, and reuse the existing budget check and message builder:

```python
def build_with_memory(history, state):
    saved = current(user_id, task_id, include_retracted=True)
    merged = merge(saved, state)          # Current-session confirmed state takes precedence
    view = copy(history)
    refresh_memory_results(view, saved)   # Refresh stale memory tool outputs in history
    # Keep input budget; never mutate full history or database preferences.
    return context_builder(merged).build(view, tools)
```

During merging, explicitly confirmed state from the current session overrides same-named stored preferences without writing back to the database automatically. Loosening the walking limit for one trial run affects only that turn and never silently changes saved defaults. At the same time, the builder refreshes stale memory-tool results in older messages so the model does not see contradictory old and new values in the same call.

This read-and-merge step runs in `harness.py` before every model call, querying current database state fresh each turn rather than loading once at startup and caching indefinitely.

In addition to injecting core active preferences automatically before each call, the model can invoke `read_memory` whenever it needs to inspect the original quote behind a preference. `register_memory` adds this read-only tool to the tool registry backed by the same database.

User identity and trip scope are bound strictly by the backend runtime; the model cannot alter parameters to read another user's records. The system now supports both proactive injection of active preferences and on-demand provenance inspection, backed by one single source of truth.

In Experiment 4-3, you will confirm preferences, start a fresh session, repeat the same question, and inspect which records `current` in `memory.py` selected and how `build_with_memory` placed them into the model input.

Keep in mind that writes and reads must align on the exact same database file, user ID, and trip scope. Seeing a row in the database proves persistence succeeded, but only observing that recommendations actually honor those preferences with valid explanations proves memory participated in reasoning.

### 4.4.4 Revision and Retraction

Reading "3 km" back cleanly in a new session confirms the save-and-read path works. What if the user changes their mind? Saying "Make it 2 km this time, keep the interests unchanged" should prompt the model to propose a revision solely for `walk_km_per_day`, appending a new revision after confirmation while leaving "tea culture" untouched.

If the user removes the walking limit altogether, the system still calls `confirm` to append a new revision with `value=None`, explicitly recording a retraction:

```python
revision = latest_revision(scope, "walk_km_per_day")
confirm(candidate(field="walk_km_per_day", value=None), scope, revision)
# None marks retraction: queries stop returning a walking cap; assembly retains the marker.
```

You can also retract the walking cap directly from the CLI via `python run.py --forget walk_km_per_day`. Afterward, `current` stops returning a walking cap as an active requirement, and context assembly stops enforcing the old value.

Why represent a retraction by appending a `None` revision rather than deleting the latest database row? Because deleting the "2 km" row would expose the earlier "3 km" row as the latest entry, resurrecting an already-superseded constraint. Instead, queries locate the latest active revision first and check whether it is a retraction. During context assembly, keeping that retraction marker (via `include_retracted=True`) explicitly instructs subsequent calls not to resurrect the dropped constraint from older dialogue turns.

Revision history and current state thus play distinct roles: history answers "what was confirmed in the past," whereas current state answers "what applies right now." Retracting a preference does not rewrite replies already produced earlier; confirming that the model truly stopped applying the dropped constraint still requires inspecting the next assembled input and reply.

> <strong>[Experiment 4-3: How memory shapes the next recommendation.](../../../code/chapter04/4-3_conversation_memory/README.md)</strong>
>
> Confirm an interest in tea culture and ask for a recommendation in a new session. Next, change the interest to historic architecture, clear the conversation, and repeat the exact same question. Compare the reasoning and cited passages across both replies while checking that the unchanged walking limit survives. Finally, revise and retract the walking cap and verify that it no longer affects subsequent answers.
>
> See the companion [experiment guide](../../../code/chapter04/4-3_conversation_memory/README.md) for dialogue steps, confirmation flow, and before/after comparisons.

### 4.4.5 Effective Time and Backfilling History

In the workflow above, preferences enter the database immediately upon confirmation, so write order matches actual chronological order. Real-world use, however, also involves backfilling older records: if a requirement confirmed in an earlier chat is entered into the database later, "whichever row was written last" is no longer right. Suppose the user confirmed an 8 km limit on Day 1, lowered it to 5 km on Day 2, and backfilled the Day 1 confirmation on Day 3. Even though the backfilled row has the latest write timestamp and highest revision number, the active requirement must still be the 5 km limit set on Day 2.

Handling this cleanly requires tracking two distinct timestamps: "when the record was written to the database" and "when the requirement took effect." Immediate confirmations default their effective time to the current moment, whereas backfilled records must supply the original confirmation's effective time rather than the backfill date.

Figure 4-7 distinguishes write order from effective order: saving a record later does not make its requirement newer.

![Effective order differs from write order](../../assets/chapter04/zh/05_%E6%97%B6%E9%97%B4%E8%A1%A5%E5%BD%95-d90078d2.svg)

<em>Figure 4-7 Effective time and historical backfill. Backfilling Day 1's 8 km confirmation on Day 3 does not override Day 2's 5 km limit. Dates in the diagram illustrate ordering.</em>

In query logic, `current` filters by effective-time window first and then prefers the later effective time (breaking ties by higher revision number), whereas `latest_revision` reads the most recently written revision number strictly for optimistic concurrency checks. The former answers "which rule applies now," and the latter answers "did another write occur while awaiting confirmation." Their roles are distinct and must never be conflated.

Explicit effective times are needed only for backfilled records or time-bounded constraints. Timestamps establish ordering, but they alone cannot arbitrate between two contradictory statements carrying the exact same effective timestamp.

## 4.5 Combining Knowledge and Memory

Local guides now supply objective attraction facts, persistent memory carries personal preferences across sessions, and Chapter 2's map tool verifies real walking routes. This section brings these paths together inside one planning workflow, focusing on whether the assistant refreshes its inputs and adapts recommendations promptly whenever external documents or personal preferences change.

### 4.5.1 Using Evidence and Requirements Together

Look back at the comparison in Experiment 4-3: both recommendations face the exact same travel guides and the exact same user question, differing only in the confirmed interest preference. When the preference is "tea culture," the assistant retrieves passages about tea plantations and tea tasting to back its suggestion. Once the preference switches to "historic architecture," the assistant must search anew for places supported by historic-architecture passages rather than mechanically swapping the interest label at the start of its previous answer.

Both runs do not necessarily have to pick completely different sites—one scenic area often offers both natural scenery and cultural heritage. Evaluation therefore focuses on <strong>selection rationale and supporting evidence</strong>: why this place was chosen, which exact original passage backs that reason, and whether other untouched personal constraints remain respected. Figure 4-8 illustrates document evidence and personal memory converging into reasoning.

![Document evidence and active requirements converging into reasoning](../../assets/chapter04/zh/4-8_06_%E8%81%94%E5%90%88%E8%BE%93%E5%85%A5-51ec2473.png)

<em>Figure 4-8 Knowledge and memory working together. Guides provide attraction attributes and memory supplies personal interests; after reloading both, the assistant selects and justifies recommendations against active requirements.</em>

The daily walking cap plays a distinct boundary role in joint reasoning. Travel guides describe attraction highlights in detail, yet they rarely list exact walking distances between arbitrary pairs of sights. Even when the assistant finds a destination matching the user's interests closely, it cannot guarantee on guide text alone that the trip stays within 3 km. The disciplined response is to propose evidence-backed candidates while explicitly noting that concrete routes and walking distances still need map-tool verification. In short, memory steers selection criteria, but it cannot conjure objective facts missing from the documents.

### 4.5.2 Updating Information and Refreshing Inputs

Writing new data into a database or editing a file never mutates message objects already assembled earlier. If an input assembled in the morning says "likes tea culture" and the database updates to "historic architecture" in the afternoon, reusing the morning's message view still hands the model stale information. An update therefore takes effect only across two steps: update the underlying store, then re-read and refresh the assembled input before the next call.

Memory refresh already happens before every call via `build_with_memory`. External documents need the exact same version check: if a guide file read earlier has since changed, stale tool outputs in older messages must no longer stand as current evidence. `refresh_evidence` in `knowledge.py` locates prior search and lookup results by call ID, compares each against the source file's current version, and replaces outdated entries in the input copy with a re-search notice while leaving full message history untouched:

```python
def refresh_evidence(history):
    view = copy(history)
    for result in evidence_results(view):
        if source_changed(result):
            result.content = "Source updated; please search again"
    return view   # Full history still preserves the original tool output
```

`refresh_evidence` also checks stale documents pulled back from Chapter 3's archive so outdated text cannot slip past version validation via archive lookup. Next, `build_input` in `harness.py` unifies evidence refresh, memory loading, and budget-aware assembly behind a single entry point:

```python
def build_input(history):
    view = refresh_evidence(history) if config.knowledge else history
    if config.memory:
        return build_with_memory(view, state)
    return builder.build(view, tools)  # Uniformly check budget and select messages
```

Before every model call, the program simply calls `build_input` to produce a fresh view and passes it to the existing model client. The execution loop, tool executor, and budget builder from the first three chapters remain intact; this chapter's logic lives cleanly in the "acquire and refresh current evidence" layer.

Keep in mind that refreshing tool outputs does not rewrite earlier assistant replies already sitting in dialogue history. When re-asking after documents or preferences change, prompt the model to verify against the refreshed results. Verifying an experiment therefore requires checking both that the submitted model input updated and that the final answer adapted accordingly—seeing a modified database row or file alone is never proof of completion.

In our implementation, each search reads document files directly, and vector retrieval automatically re-encodes whenever the text set changes. When scaling to large corpora with persistent indices, an index update pipeline is equally essential so obsolete versions leave the index and revised versions become searchable immediately, avoiding stale hits from modified files.

### 4.5.3 Checking Results and Localizing Failures

Once both retrieval and memory are wired in, debugging an unsatisfactory answer starts by listing the exact facts required for the question, then tracing along the full pipeline "source → candidates → actual input → answer" segment by segment. The Hangzhou East Railway Station question requires exit-to-subway-line mappings; personalized recommendations require site attributes plus current active interests; verifying a walking limit requires real route distances.

Table 4-1 summarizes four common failure modes. Their final answers may look superficially similar, yet each points to a completely different part of the codebase.

<em>Table 4-1 Localizing failures along the information pipeline.</em>

| Observed Symptom | Check First | Component to Adjust |
| --- | --- | --- |
| Source states line mapping, candidates miss it | Chunk boundaries and search results | Chunking, query, or candidate window |
| Candidates have the clause, actual input omits it | Lookup outputs and assembled view | Deduplication, lookup, and input budget |
| Interest changed to historic architecture, input still says tea culture | Scope selection and read timing | Active record selection and input refresh |
| Input lacks distance data, reply still guarantees walking limit is met | Evidence backing each claim | Generation instructions and output checks |

Only after locating exactly where information dropped out or was misapplied can fixes target the root cause. If retrieval never surfaced the key clause, swapping in a stronger generative model will not help; if a scoping bug pulled in another user's preferences, tuning text retrieval algorithms will solve nothing.

Retrieval performance can also be quantified. Suppose a question has 3 ground-truth relevant passages and the top 5 returned results contain 2 of them: Precision@5 is 2/5 and Recall@5 is 2/3. Precision measures the fraction of returned slots that are relevant, while recall measures the fraction of all relevant passages found. Empty slots count as non-relevant, and duplicate hits of the same chunk are not double-counted.<sup>[8]</sup>

Still, retrieving many relevant chunks does not guarantee that every condition needed for the answer is present. A more practical check lists the indispensable evidence items for the question and verifies whether each reached both the candidate list and the final model input. For unanswerable questions outside the corpus, test whether the assistant honestly reports missing evidence rather than forcing an unanswerable query into a recall metric.

For memory, verify that active values are accurate, that records never leak across users or trips, and that retracted constraints truly stay inactive. At the generation stage, audit every claim, source citation, and pending item line by line: citing the right filename does not prove the passage supports the claim, and getting lucky on one answer does not prove the retrieval pipeline has no bugs.

When benchmarking two component configurations side by side, hold task, corpus, model, and input budget strictly identical, and inspect actual tool-call logs. If one run invokes web search mid-task to fill a gap, the gain cannot be attributed to local retrieval changes. In small-scale tests, log per-question outcomes and pass counts alongside call counts and input lengths rather than extrapolating general rules from a handful of samples.

### 4.5.4 Adding a New Document Source

With this pipeline in place, you can apply it directly to your own real-world documents—such as an event announcement or transit advisory. Decide first what questions you want the assistant to answer, then place UTF-8 Markdown files containing the supporting text into a directory. The existing loading, chunking, retrieval, and original-source lookup pipeline reuses cleanly without modifying a single line of the execution loop.

For example, create a `my_knowledge/` folder beside the assistant directory, drop in an event announcement saved as UTF-8 Markdown, and run from the assistant directory:

```bash
python run.py --knowledge-dir ../my_knowledge --once --task "Based only on the local announcement, explain the registration requirements and deadline with sources; explicitly state any details not covered by the materials."
```

The `--knowledge-dir` flag enables local document retrieval and points it at your directory. After running, confirm the answer cites your new file, then edit the deadline inside the announcement and run the exact same command again to confirm that both the source version and the answer's evidence update automatically.

To ingest webpages or PDFs, parse them first into plain text carrying locating metadata (such as page numbers, URLs, or section headings) so the rest of the interface stays unchanged. During text cleaning, take care to keep table headers, units, and exception clauses intact; whenever a source file updates, old character spans and chunks no longer map to the new text. Because format parsing stays encapsulated in the document-loading layer, ranking, context assembly, and memory require no cascading edits.

Define three concrete acceptance checks for this extension: first, the assistant finds and explains the new announcement's rules accurately; second, existing materials remain searchable without cross-contamination; and third, questions beyond the announcement trigger an honest statement of missing evidence. Finally, modify one rule in the new announcement and verify that the next run adopts the updated text immediately—completing an end-to-end integration, execution, and verification loop for a new knowledge source.

## 4.6 Summary

Knowledge retrieval and interactive memory supply the agent's two missing upstream sources: objective external evidence and durable personal requirements. Both share the existing execution loop and context builder, allowing independent testing as well as joint operation on the same decision.

- <strong>How do you build a RAG pipeline?</strong> Load documents with filenames and versions, chunk and rank candidates, re-read surrounding original text to capture full conditions, and pass verified evidence to the model to generate grounded, checkable answers.
- <strong>How do you improve retrieval quality?</strong> Lexical matching and vector embeddings offer complementary signals, fusion and reranking refine candidate lists, and the execution loop issues targeted follow-up searches whenever evidence remains incomplete.
- <strong>How do you choose a memory form?</strong> Distinguish whether you need to store facts, episodes, or procedures, then choose scope and data structure accordingly. This chapter uses a structured preference profile with provenance and revision history for travel requirements.
- <strong>How do requirements persist safely across sessions?</strong> Bind user and trip scope explicitly, write only after user confirmation, and reload fresh before each call. Revisions, retractions, and effective times jointly govern which setting applies right now.
- <strong>How do you verify combined behavior?</strong> Trace failures step by step across source, candidates, actual input, and final answer, paying special attention to whether both inputs and conclusions refresh accurately after external documents or personal requirements change.

Across the first four chapters, the execution loop, tool organization, context management, external knowledge, and persistent memory now connect into a complete, composable agent foundation. The next chapter goes deeper into memory architecture, examining how a system continues organizing, maintaining, and optimizing memory as long-term interaction histories grow.

## Exercises

> <strong>Tip:</strong> Support your answers with actual inputs and outputs. Whenever you modify code, preserve before-and-after runs for comparison.

1. At Hangzhou East Railway Station, exit descriptions and subway line descriptions fall into adjacent chunks. How do enlarging the chunk size versus re-reading around a matched span differ in retrieved content and input size?
2. Compare the two phrasings of the same intent in Experiment 4-1. Which retrieval method is more sensitive to wording changes? Why can a semantically similar Suzhou passage still not be used for a Hangzhou recommendation?
3. Suppose the stored interest has already been updated to historic architecture, yet the new recommendation still centers on tea tasting. How would you localize the bug across storage, assembled input, and final reply?
4. Why does a later-backfilled 8 km record not necessarily become the active constraint? When retracting the latest constraint, why can you not simply delete the newest row?
5. Replace the guides with one of your own real documents and construct one answerable question and one unanswerable question. How would you inspect retrieval and answer quality separately for each?
6. How should retrieval be organized differently for looking up a single announcement's admission time versus summarizing changes across multiple announcements? Does storing a 3 km walking cap require a knowledge graph? Justify your choice.

## References

[1] LEWIS P, PEREZ E, PIKTUS A, et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks[C]//Advances in Neural Information Processing Systems 33. 2020.

[2] GAO Y, XIONG Y, GAO X, et al. Retrieval-Augmented Generation for Large Language Models: A Survey[EB/OL]. (2024-03-27) [2026-12-02]. [https://arxiv.org/abs/2312.10997v5](https://arxiv.org/abs/2312.10997v5).

[3] MICROSOFT. GraphRAG documentation[EB/OL]. [2026-12-02]. [https://microsoft.github.io/graphrag/](https://microsoft.github.io/graphrag/).

[4] LANGCHAIN. Retrieval[EB/OL]. [2026-12-02]. [https://docs.langchain.com/oss/python/deepagents/retrieval](https://docs.langchain.com/oss/python/deepagents/retrieval).

[5] TRIVEDI H, BALASUBRAMANIAN N, KHOT T, et al. Interleaving Retrieval with Chain-of-Thought Reasoning for Knowledge-Intensive Multi-Step Questions[C]//Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers). Association for Computational Linguistics, 2023: 10014-10037.

[6] Wikivoyage contributors (维基导游贡献者). Hangzhou (杭州)[EB/OL]. [2026-12-01]. [https://zh.wikivoyage.org/w/index.php?oldid=226986](https://zh.wikivoyage.org/w/index.php?oldid=226986).

[7] Wikivoyage contributors (维基导游贡献者). Suzhou (苏州)[EB/OL]. [2026-12-01]. [https://zh.wikivoyage.org/w/index.php?oldid=227155](https://zh.wikivoyage.org/w/index.php?oldid=227155).

[8] MANNING C D, RAGHAVAN P, SCHÜTZE H. Introduction to Information Retrieval[M]. Cambridge: Cambridge University Press, 2008.

[9] SENTENCE TRANSFORMERS CONTRIBUTORS. Sentence Transformers documentation[EB/OL]. [2026-12-01]. [https://www.sbert.net/](https://www.sbert.net/).

[10] CORMACK G V, CLARKE C L A, BÜTTCHER S. Reciprocal rank fusion outperforms Condorcet and individual rank learning methods[C]//Proceedings of the 32nd International ACM SIGIR Conference on Research and Development in Information Retrieval. ACM, 2009: 758-759.

[11] SUMERS T R, YAO S, NARASIMHAN K, et al. Cognitive Architectures for Language Agents[J]. Transactions on Machine Learning Research, 2024.

[12] LANGCHAIN. Memory overview[EB/OL]. [2026-12-02]. [https://github.com/langchain-ai/docs/blob/main/src/oss/concepts/memory.mdx](https://github.com/langchain-ai/docs/blob/main/src/oss/concepts/memory.mdx).

[13] ZEP. Graphiti[CP/OL]. [2026-12-02]. [https://github.com/getzep/graphiti](https://github.com/getzep/graphiti).
