import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sentence_transformers import SentenceTransformer
import spacy
from typing import List, Dict, Optional, Tuple
import re
from collections import defaultdict
import logging
import faiss

class HybridRetriever:
    """Enhanced retriever that combines multiple retrieval methods"""
    
    def __init__(self, qa_data: List[Dict] = None, data_dir: str = None, 
                 use_gpu: bool = False, quick_mode: bool = False):
        """
        Initialize the hybrid retriever with Q&A data or data directory
        
        Args:
            qa_data: Optional list of dictionaries with 'question', 'answer', and 'source' keys
            data_dir: Optional directory containing Q&A data files
            use_gpu: Whether to use GPU for semantic search (if available)
            quick_mode: If True, use faster but slightly less accurate models
        """
        self.qa_data = qa_data or []
        self.questions = []
        self.answers = []
        self.sources = []
        self.data_dir = data_dir
        self.quick_mode = quick_mode
        self.use_gpu = use_gpu
        self._model = None
        self._tfidf_vectorizer = None
        self._faiss_index = None
        self._doc_embeddings = None
        
        # Initialize with empty indices first
        self._build_empty_indices()
        
        # Initialize models
        self._init_models(use_gpu)
        
        # If data_dir is provided, load data from there
        if data_dir and not qa_data:
            self.load_data_from_dir(data_dir)
        elif qa_data:
            # Use the provided qa_data
            self.questions = [item['question'] for item in qa_data]
            self.answers = [item['answer'] for item in qa_data]
            self.sources = [item.get('source', 'Unknown') for item in qa_data]
        
        # Build indices if we have data
        if self.questions:
            self._build_indices()
            logging.info(f"HybridRetriever initialized with {len(self.questions)} Q&A pairs")
        else:
            logging.info("HybridRetriever initialized without data. Call load_data() or initialize_sample_data() first.")
    
    def _init_models(self, use_gpu: bool = False):
        """Initialize the required models with optimizations"""
        # Use a smaller, faster model in quick mode
        model_name = 'all-MiniLM-L6-v2' if self.quick_mode else 'all-mpnet-base-v2'
        
        # Initialize sentence transformer for semantic search with optimizations
        self._model = SentenceTransformer(
            model_name, 
            device='cuda' if use_gpu else 'cpu',
            device_map='auto',
            trust_remote_code=True
        )
        
        # Optimize the model for inference
        self._model.max_seq_length = 128  # Reduce sequence length for faster inference
        self._model.eval()  # Set to evaluation mode
        
        # Initialize TF-IDF vectorizer with optimized parameters
        self._tfidf_vectorizer = TfidfVectorizer(
            stop_words='english',
            ngram_range=(1, 2),  # Use unigrams and bigrams
            max_features=10000,   # Limit vocabulary size
            sublinear_tf=True    # Use sublinear tf scaling
        )
        
        # Initialize spaCy with only necessary components
        nlp_pipeline = ['tagger', 'parser', 'ner'] if not self.quick_mode else ['ner']
        self.nlp = spacy.load(
            'en_core_web_sm', 
            disable=[c for c in nlp_pipeline if c != 'ner'],  # Only keep NER
            exclude=['tagger', 'parser', 'lemmatizer', 'attribute_ruler']
        )
        
        # Initialize empty FAISS index (will be built when data is loaded)
        self._build_empty_indices()
        
    def continue_loading_data(self, target_size: int = 1000):
        """Continue loading more data in the background after quick start"""
        try:
            if len(self.questions) >= target_size:
                return  # Already loaded enough data
                
            # Load additional data
            if self.data_dir:
                self.load_data_from_dir(self.data_dir, limit=target_size)
                
            # Rebuild indices with the new data
            self._build_indices()
            
            logger.info(f"Background loading complete. Now have {len(self.questions)} Q&A pairs.")
            
        except Exception as e:
            logger.error(f"Error during background data loading: {str(e)}")
            raise

    def _build_empty_indices(self):
        """Initialize empty indices to avoid None checks"""
        # Initialize empty FAISS index
        self._faiss_index = faiss.IndexFlatL2(384)  # Dimension for all-MiniLM-L6-v2
        self._doc_embeddings = np.zeros((0, 384), dtype='float32')
        
        # Initialize empty TF-IDF matrix
        self._tfidf_matrix = None
        
    def _build_indices(self):
        """Build all necessary search indices with optimizations"""
        if not self.questions:
            return
            
        try:
            # Build TF-IDF matrix with batch processing
            self._tfidf_matrix = self._tfidf_vectorizer.fit_transform(self.questions)
            logging.info("Built TF-IDF matrix with shape: %s", self._tfidf_matrix.shape)
            
            # Build FAISS index for semantic search with optimizations
            batch_size = 64  # Optimal batch size for most GPUs
            num_questions = len(self.questions)
            self._doc_embeddings = np.zeros((num_questions, 384), dtype='float32')
            
            # Process in batches to avoid OOM errors
            for i in range(0, num_questions, batch_size):
                batch = self.questions[i:i+batch_size]
                batch_embeddings = self._model.encode(
                    batch,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                    batch_size=len(batch),
                    convert_to_tensor=False,
                    normalize_embeddings=True  # Normalize for cosine similarity
                )
                self._doc_embeddings[i:i+len(batch)] = batch_embeddings
            
            # Build FAISS index with optimized parameters
            dimension = self._doc_embeddings.shape[1]
            self._faiss_index = faiss.IndexFlatIP(dimension)  # Inner product for cosine similarity
            faiss.normalize_L2(self._doc_embeddings)  # Normalize for cosine similarity
            self._faiss_index.add(self._doc_embeddings.astype('float32'))
            
            # Optimize FAISS index for search
            if not self.quick_mode and num_questions > 1000:
                # Use HNSW for larger datasets
                self._faiss_index = faiss.IndexHNSWFlat(dimension, 32)
                self._faiss_index.add(self._doc_embeddings.astype('float32'))
                
            logging.info("Built FAISS index with %d vectors", num_questions)
            
        except Exception as e:
            logging.error("Error building indices: %s", str(e))
            raise
            
    def load_data_from_dir(self, data_dir: str, limit: int = None):
        """
        Load Q&A data from a directory containing MedQuAD files
        
        Args:
            data_dir: Directory containing XML files
            limit: Maximum number of Q&A pairs to load (None for all)
        """
        if not os.path.exists(data_dir):
            os.makedirs(data_dir, exist_ok=True)
            logging.warning(f"Data directory {data_dir} does not exist. Created empty directory.")
            return
            
        # Only reset data if this is the first load
        if not self.qa_data:
            self.qa_data = []
            self.questions = []
            self.answers = []
            self.sources = []
        
        # Get all XML files in the directory
        xml_files = [f for f in os.listdir(data_dir) if f.endswith('.xml')]
        
        if not xml_files:
            logging.warning(f"No XML files found in {data_dir}")
            return
            
        # Track number of loaded pairs
        loaded_count = 0
        
        # Parse each XML file
        for xml_file in xml_files:
            try:
                # Check if we've reached the limit
                if limit is not None and len(self.questions) >= limit:
                    break
                    
                file_path = os.path.join(data_dir, xml_file)
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                # Extract Q&A pairs using regex (faster than XML parsing for this simple format)
                pairs = re.findall(
                    r'<QApairs id="(.*?)">.*?<question>(.*?)</question>.*?<answer>(.*?)</answer>', 
                    content, 
                    re.DOTALL
                )
                
                for pair_id, question, answer in pairs:
                    # Check if we've reached the limit
                    if limit is not None and len(self.questions) >= limit:
                        break
                        
                    # Clean and preprocess
                    question = self._clean_text(question)
                    answer = self._clean_text(answer)
                    
                    if question and answer:  # Only add if both question and answer are non-empty
                        source = os.path.splitext(xml_file)[0]
                        self.qa_data.append({
                            'id': pair_id,
                            'question': question,
                            'answer': answer,
                            'source': source
                        })
                        self.questions.append(question)
                        self.answers.append(answer)
                        self.sources.append(source)
                        loaded_count += 1
                        
            except Exception as e:
                logging.error(f"Error processing {xml_file}: {str(e)}")
                continue
        
        # Build or update indices if we have new data
        if loaded_count > 0:
            self._build_indices()
            logging.info(f"Loaded {loaded_count} Q&A pairs (total: {len(self.questions)})")
        
        return loaded_count
    
    def initialize_sample_data(self, sample_size: int = 100):
        """
        Initialize with a sample of medical Q&A data for quick testing
        
        Args:
            sample_size: Number of Q&A pairs to load initially (default: 100)
        """
        # If we have data files, load a sample from them
        if self.data_dir and os.path.exists(self.data_dir):
            xml_files = [f for f in os.listdir(self.data_dir) if f.endswith('.xml')]
            if xml_files:
                # Load a small sample from the first XML file
                first_file = os.path.join(self.data_dir, xml_files[0])
                try:
                    with open(first_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # Extract sample Q&A pairs
                    pairs = re.findall(
                        r'<QApairs id=\"(.*?)\">.*?<question>(.*?)</question>.*?<answer>(.*?)</answer>', 
                        content, 
                        re.DOTALL
                    )
                    
                    # Limit to sample_size
                    pairs = pairs[:sample_size]
                    
                    # Process the sample
                    sample_data = []
                    for pair_id, question, answer in pairs:
                        question = self._clean_text(question)
                        answer = self._clean_text(answer)
                        if question and answer:
                            source = os.path.splitext(xml_files[0])[0]
                            sample_data.append({
                                'id': pair_id,
                                'question': question,
                                'answer': answer,
                                'source': source
                            })
                    
                    if sample_data:
                        self.qa_data = sample_data
                        self.questions = [item['question'] for item in sample_data]
                        self.answers = [item['answer'] for item in sample_data]
                        self.sources = [item['source'] for item in sample_data]
                        
                        # Build indices with the sample data
                        self._build_indices()
                        logging.info(f"Initialized with {len(sample_data)} sample Q&A pairs from {xml_files[0]}")
                        return
                        
                except Exception as e:
                    logging.warning(f"Error loading sample data from {first_file}: {str(e)}")
        
        # Fallback to hardcoded sample if no data files or error occurred
        sample_data = [
            {
                "question": "What are the symptoms of diabetes?",
                "answer": "Common symptoms of diabetes include increased thirst, frequent urination, extreme hunger, unexplained weight loss, presence of ketones in the urine, fatigue, irritability, blurred vision, slow-healing sores, and frequent infections.",
                "source": "Medical Knowledge Base"
            },
            {
                "question": "How is hypertension treated?",
                "answer": "Hypertension is typically treated with lifestyle changes and medications. Lifestyle changes include eating a heart-healthy diet, reducing salt, exercising regularly, maintaining a healthy weight, limiting alcohol, and managing stress. Common medications include diuretics, ACE inhibitors, angiotensin II receptor blockers, and calcium channel blockers.",
                "source": "Cardiology Guidelines"
            },
            {
                "question": "What causes migraines?",
                "answer": "The exact cause of migraines is unknown, but they're thought to be caused by abnormal brain activity affecting nerve signals, chemicals, and blood vessels. Triggers can include hormonal changes, certain foods and drinks, stress, sensory stimuli, changes in sleep, physical factors, weather changes, and certain medications.",
                "source": "Neurology Reference"
            }
        ]
        
        self.qa_data = sample_data
        self.questions = [item['question'] for item in sample_data]
        self.answers = [item['answer'] for item in sample_data]
        self.sources = [item['source'] for item in sample_data]
        
        # Build indices with the sample data
        self._build_indices()
        logging.info("Initialized with default sample medical Q&A data")
    
    def _build_entity_index(self) -> Dict[str, List[int]]:
        """Build an index of medical entities for faster lookup"""
        entity_index = defaultdict(list)
        
        for idx, (question, answer) in enumerate(zip(self.questions, self.answers)):
            # Extract medical terms (simplified for demo)
            doc = self.nlp(question + " " + answer)
            
            # Index named entities and noun chunks
            for ent in doc.ents:
                if ent.label_ in ['DISEASE', 'CONDITION', 'SYMPTOM', 'TREATMENT']:
                    entity_index[ent.text.lower()].append(idx)
            
            for chunk in doc.noun_chunks:
                if len(chunk.text.split()) <= 3:  # Only index short noun phrases
                    entity_index[chunk.text.lower()].append(idx)
        
        return dict(entity_index)
    
    def search(self, query: str, method: str = "hybrid", top_k: int = 5) -> List[Dict]:
        """
        Search for relevant answers using the specified method
        
        Args:
            query: The user's question
            method: One of 'lexical', 'semantic', 'entity', or 'hybrid'
            top_k: Number of results to return
            
        Returns:
            List of result dictionaries with 'question', 'answer', 'score', 'source', 'method'
        """
        query = query.strip()
        if not query:
            return []
        
        # Expand query with synonyms and related terms
        expanded_query = self._expand_query(query)
        
        # Get results from each method
        results = []
        
        if method in ['lexical', 'hybrid']:
            lexical_results = self._lexical_search(expanded_query, top_k * 2)
            results.extend(lexical_results)
        
        if method in ['semantic', 'hybrid']:
            semantic_results = self._semantic_search(expanded_query, top_k * 2)
            results.extend(semantic_results)
        
        if method in ['entity', 'hybrid']:
            entity_results = self._entity_search(expanded_query, top_k)
            results.extend(entity_results)
        
        # Combine and re-rank results
        if method == 'hybrid':
            final_results = self._hybrid_rerank(query, results, top_k)
        else:
            # Deduplicate and sort by score
            seen = set()
            unique_results = []
            for r in sorted(results, key=lambda x: -x['score']):
                key = (r['question'], r['answer'])
                if key not in seen:
                    seen.add(key)
                    unique_results.append(r)
            final_results = unique_results[:top_k]
        
        return final_results
    
    def _expand_query(self, query: str) -> str:
        """Expand query with synonyms and related terms"""
        doc = self.nlp(query)
        
        # Add lemmas and synonyms
        expanded_terms = set()
        for token in doc:
            if not token.is_stop and not token.is_punct and len(token.text) > 2:
                expanded_terms.add(token.lemma_)
                # Add synonyms (simplified for demo)
                if token.lemma_ in ['pain', 'hurt', 'ache']:
                    expanded_terms.update(['pain', 'discomfort', 'soreness'])
                elif token.lemma_ in ['fever', 'temperature']:
                    expanded_terms.update(['fever', 'high temperature', 'pyrexia'])
        
        # Add original query terms
        expanded_terms.update(query.split())
        
        return ' '.join(expanded_terms)
    
    def _lexical_search(self, query: str, top_k: int) -> List[Dict]:
        """Search using TF-IDF similarity"""
        try:
            query_vec = self.tfidf_vectorizer.transform([query])
            similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
            
            results = []
            for idx in np.argsort(similarities)[-top_k:][::-1]:
                if similarities[idx] > 0.05:  # Threshold for relevance
                    results.append({
                        'question': self.questions[idx],
                        'answer': self.answers[idx],
                        'score': float(similarities[idx]),
                        'source': self.sources[idx],
                        'method': 'lexical'
                    })
            return results
            
        except Exception as e:
            logging.error(f"Error in lexical search: {e}")
            return []
    
    def _semantic_search(self, query: str, top_k: int) -> List[Dict]:
        """Search using semantic similarity"""
        try:
            # Encode query
            query_embedding = self.semantic_model.encode(
                [query],
                show_progress_bar=False,
                convert_to_numpy=True
            )
            
            # Search using FAISS
            distances, indices = self.faiss_index.search(query_embedding.astype('float32'), top_k)
            
            # Convert to list of (index, score) tuples
            results = []
            for i in range(len(indices[0])):
                idx = indices[0][i]
                if idx >= 0:  # FAISS returns -1 for invalid indices
                    # Convert distance to similarity score (1.0 = identical, 0.0 = completely different)
                    # Adding a small epsilon to avoid division by zero
                    score = float(1.0 / (1.0 + distances[0][i] + 1e-6))
                    results.append({
                        'question': self.questions[idx],
                        'answer': self.answers[idx],
                        'score': score,
                        'source': self.sources[idx],
                        'method': 'semantic'
                    })
            return results
            
        except Exception as e:
            logging.error(f"Error in semantic search: {e}")
            return []
    
    def _entity_search(self, query: str, top_k: int) -> List[Dict]:
        """Search using entity matching"""
        try:
            # Extract entities from query
            doc = self.nlp(query)
            query_entities = set()
            
            # Add named entities and noun chunks
            for ent in doc.ents:
                if ent.label_ in ['DISEASE', 'CONDITION', 'SYMPTOM', 'TREATMENT']:
                    query_entities.add(ent.text.lower())
            
            for chunk in doc.noun_chunks:
                if len(chunk.text.split()) <= 3:
                    query_entities.add(chunk.text.lower())
            
            if not query_entities:
                return []
            
            # Find matching documents
            doc_scores = defaultdict(float)
            for entity in query_entities:
                if entity in self.entity_index:
                    for doc_idx in self.entity_index[entity]:
                        doc_scores[doc_idx] += 1.0  # Simple count of matching entities
            
            # Convert to results
            results = []
            for idx, score in sorted(doc_scores.items(), key=lambda x: -x[1])[:top_k]:
                results.append({
                    'question': self.questions[idx],
                    'answer': self.answers[idx],
                    'score': float(score) / len(query_entities),  # Normalize by number of query entities
                    'source': self.sources[idx],
                    'method': 'entity'
                })
            
            return results
            
        except Exception as e:
            logging.error(f"Error in entity search: {e}")
            return []
    
    def _hybrid_rerank(self, query: str, results: List[Dict], top_k: int) -> List[Dict]:
        """Re-rank results using a hybrid scoring approach"""
        if not results:
            return []
        
        # Group results by question-answer pair
        result_map = {}
        for r in results:
            key = (r['question'], r['answer'])
            if key not in result_map:
                result_map[key] = {
                    'question': r['question'],
                    'answer': r['answer'],
                    'sources': set(),
                    'scores': defaultdict(float),
                    'methods': set()
                }
            
            result_map[key]['sources'].add(r['source'])
            result_map[key]['scores'][r['method']] = max(
                r['score'],
                result_map[key]['scores'].get(r['method'], 0)
            )
            result_map[key]['methods'].add(r['method'])
        
        # Calculate hybrid scores
        hybrid_results = []
        for key, data in result_map.items():
            # Weighted sum of scores from different methods
            hybrid_score = (
                0.4 * data['scores'].get('semantic', 0) +
                0.3 * data['scores'].get('lexical', 0) +
                0.3 * data['scores'].get('entity', 0)
            )
            
            # Boost if multiple methods agree
            method_boost = 1.0 + (0.2 * (len(data['methods']) - 1))
            hybrid_score *= method_boost
            
            hybrid_results.append({
                'question': data['question'],
                'answer': data['answer'],
                'score': hybrid_score,
                'source': list(data['sources'])[0],  # Take the first source
                'method': 'hybrid',
                'methods_used': list(data['methods'])
            })
        
        # Sort by hybrid score and return top-k
        return sorted(hybrid_results, key=lambda x: -x['score'])[:top_k]
