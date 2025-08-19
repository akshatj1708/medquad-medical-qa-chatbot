from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
import json
import os
import logging
from pathlib import Path
import threading
import time
import uuid

# from quick_retriever import QuickRetriever  # Removed as we'll use HybridRetriever
# from quick_data_loader import QuickMedicalDataLoader  # Not used in hybrid mode
from database import ChatDatabase
from medical_entity_recognizer import MedicalEntityRecognizer
# from optimized_retriever import OptimizedMedicalRetriever  # Not used in hybrid mode
from hybrid_retriever import HybridRetriever  # Using hybrid retriever for all operations
from answer_generator import AnswerGenerator  # For enhanced answer generation

app = Flask(__name__, static_folder='static', template_folder='templates')
CORS(app)

# Global variables for the chatbot components
downloader = None
retriever = None
entity_recognizer = None
answer_generator = AnswerGenerator()
db = ChatDatabase()
initialization_status = {
    "initialized": False,
    "status": "not_started",
    "message": "System not initialized",
    "quick_mode": True
}

def quick_initialize_system():
    """Quick initialization with sample data for immediate testing"""
    global downloader, retriever, entity_recognizer, answer_generator, initialization_status
    
    try:
        initialization_status["status"] = "initializing"
        initialization_status["message"] = "Initializing hybrid retriever (quick mode)..."
        
        # Initialize with minimal data first
        retriever = HybridRetriever(
            data_dir='data',
            use_gpu=False,
            quick_mode=True  # Use faster but less accurate model
        )
        
        # Load a small sample of data (first 100 examples) for quick start
        initialization_status["status"] = "loading_data"
        initialization_status["message"] = "Loading sample medical data (quick mode)..."
        
        # Load minimal data for quick start
        retriever.initialize_sample_data(sample_size=100)  # Reduced from default 1000
        
        # Initialize lightweight components first
        initialization_status["status"] = "finalizing"
        initialization_status["message"] = "Setting up core components..."
        
        # Lazy load non-essential components
        def lazy_load_components():
            global entity_recognizer, answer_generator
            entity_recognizer = MedicalEntityRecognizer()
            answer_generator = AnswerGenerator()
            
            # Continue loading more data in the background
            initialization_status["message"] = "Loading additional data in background..."
            retriever.continue_loading_data()
        
        # Start lazy loading in a separate thread
        import threading
        threading.Thread(target=lazy_load_components, daemon=True).start()
        
        initialization_status["initialized"] = True
        initialization_status["status"] = "completed"
        initialization_status["message"] = "System ready! Loading more data in background..."
        initialization_status["quick_mode"] = True
        
        logger.info("Quick initialization completed successfully")
        
    except Exception as e:
        error_msg = f"Error during quick initialization: {str(e)}"
        initialization_status["status"] = "error"
        initialization_status["message"] = error_msg
        logger.error(error_msg, exc_info=True)
        raise

def full_initialize_system():
    """Full initialization with complete MedQuAD dataset"""
    global downloader, retriever, entity_recognizer, answer_generator, initialization_status, logger
    
    try:
        # Check if data directory exists, create if not
        data_dir = 'data'
        os.makedirs(data_dir, exist_ok=True)
        
        initialization_status["status"] = "checking_data"
        initialization_status["message"] = "Checking for existing dataset..."
        initialization_status["quick_mode"] = False
        
        # Check if we already have processed data
        data_files = [f for f in os.listdir(data_dir) if f.endswith('.json')]
        
        if not data_files:
            # If no data files found, try to download
            initialization_status["status"] = "downloading"
            initialization_status["message"] = "Downloading MedQuAD dataset..."
            
            try:
                from data_downloader import MedQuADDownloader
                downloader = MedQuADDownloader()
                if not downloader.process_and_save():
                    raise Exception("Failed to download or process MedQuAD dataset")
                data_files = [f for f in os.listdir(data_dir) if f.endswith('.json')]
            except Exception as e:
                logger.error(f"Error downloading data: {str(e)}")
                initialization_status["status"] = "error"
                initialization_status["message"] = "Failed to download dataset. Using sample data instead."
                
                # Fall back to quick initialization with sample data
                quick_initialize_system()
                return
        
        # Initialize with hybrid retriever using data directory
        try:
            initialization_status["status"] = "processing"
            initialization_status["message"] = "Initializing hybrid retriever with medical data..."
            
            # Initialize the hybrid retriever with data directory
            retriever = HybridRetriever(data_dir=data_dir, use_gpu=False)  # Disable GPU for compatibility
            
            # If no data was loaded, initialize with sample data
            if not retriever.qa_data:
                logger.warning("No valid data found in data directory. Initializing with sample data.")
                retriever.initialize_sample_data()
            
            # Initialize entity recognizer and answer generator
            entity_recognizer = MedicalEntityRecognizer()
            answer_generator = AnswerGenerator()
            
            initialization_status["initialized"] = True
            initialization_status["status"] = "completed"
            initialization_status["message"] = f"System initialized with {len(retriever.qa_data)} medical Q&A pairs!"
            
            logger.info(f"Full initialization completed with {len(retriever.qa_data)} Q&A pairs")
            
        except Exception as e:
            error_msg = f"Error initializing hybrid retriever: {str(e)}"
            logger.error(error_msg, exc_info=True)
            
            # Fall back to quick initialization if full init fails
            initialization_status["status"] = "warning"
            initialization_status["message"] = "Using sample data due to initialization error"
            quick_initialize_system()
            
    except Exception as e:
        error_msg = f"Unexpected error during initialization: {str(e)}"
        logger.error(error_msg, exc_info=True)
        initialization_status["status"] = "error"
        initialization_status["message"] = "System initialization failed. Please check the logs."

@app.route('/')
def index():
    """Serve the main HTML page"""
    return render_template('index.html')

@app.route('/api/initialize', methods=['POST'])
def api_initialize():
    """Initialize the medical Q&A system"""
    global initialization_status
    
    data = request.get_json() or {}
    mode = data.get('mode', 'quick')  # 'quick' or 'full'
    
    if not initialization_status["initialized"] and initialization_status["status"] not in ["downloading", "processing", "finalizing", "quick_loading", "building_index"]:
        # Start initialization in background thread
        if mode == 'quick':
            thread = threading.Thread(target=quick_initialize_system)
        else:
            thread = threading.Thread(target=full_initialize_system)
        
        thread.daemon = True
        thread.start()
    
    return jsonify(initialization_status)

@app.route('/api/status', methods=['GET'])
def api_status():
    """Get initialization status"""
    return jsonify(initialization_status)

@app.route('/api/ask', methods=['POST'])
def api_ask():
    """Handle medical questions with enhanced answer generation and caching"""
    global retriever, entity_recognizer, answer_generator, initialization_status, db, logger
    
    if not initialization_status["initialized"]:
        return jsonify({
            "error": "System not initialized. Please initialize first.",
            "status": "not_initialized"
        }), 400
    
    data = request.get_json()
    question = data.get('question', '').strip()
    method = data.get('method', 'hybrid')
    top_k = data.get('top_k', 3)
    session_id = data.get('session_id', str(uuid.uuid4()))
    
    if not question:
        return jsonify({
            "error": "Question cannot be empty",
            "status": "invalid_input"
        }), 400
    
    start_time = time.time()
    
    try:
        # Check cache first
        try:
            cached = db.get_cached_response(question)
            if cached and 'answer' in cached:
                response_time = int((time.time() - start_time) * 1000)
                return jsonify({
                    'status': 'success',
                    'answer': cached['answer'],
                    'sources': [cached.get('source', 'Cached Response')],
                    'from_cache': True,
                    'response_time': response_time / 1000,
                    'search_method': 'cached',
                    'confidence': 0.9  # High confidence for cached answers
                })
        except Exception as e:
            logger.error(f"Error checking cache: {str(e)}")
            # Continue with normal processing
        
        logger.info(f"Processing new question: {question}")
        
        # Search for relevant answers using the retriever
        search_results = retriever.search(question, top_k=top_k)
        
        # Generate enhanced answer using the AnswerGenerator
        response = answer_generator.synthesize_answer(question, search_results)
        
        # If we have a low confidence answer, try to enhance it
        if response.get('confidence', 0) < 0.3 and search_results:
            # Try to get more context by expanding the search
            expanded_results = retriever.search(question, top_k=top_k*2)
            if expanded_results and len(expanded_results) > len(search_results):
                enhanced_response = answer_generator.synthesize_answer(question, expanded_results)
                if enhanced_response.get('confidence', 0) > response.get('confidence', 0):
                    response = enhanced_response
        
        # Store in database and cache if we have a good answer
        if response.get('answer') and response.get('confidence', 0) > 0.2:
            db.save_chat_history(
                question=question,
                response_data={
                    'answer': response['answer'],
                    'source': response['sources'][0] if response.get('sources') else 'Generated'
                },
                method=method,
                num_results=len(search_results)
            )
        
        response_time = int((time.time() - start_time) * 1000)
        logger.info(f"Answered question in {response_time}ms with confidence {response.get('confidence', 0):.2f}")
        
        # Prepare the response
        response.update({
            'status': 'success',
            'from_cache': False,
            'response_time': response_time / 1000,
            'search_method': method,
            'results': search_results[:5]  # Include top results for reference
        })
        
        return jsonify(response)
        
    except Exception as e:
        logging.error(f"Error processing question: {str(e)}", exc_info=True)
        return jsonify({
            'error': 'An error occurred while processing your question',
            'details': str(e)
        }), 500

@app.route('/api/indices/build', methods=['POST'])
def build_indices():
    """Build and save search indices for faster loading"""
    try:
        output_dir = Path("models/indices")
        retriever.save_indices(output_dir)
        return jsonify({
            'status': 'success',
            'message': f'Indices saved to {output_dir}'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

def _add_context_to_answer(question: str, answer: str) -> str:
    """Enhance answer with additional context based on question type"""
    question_lower = question.lower()
    
    # Add context based on question type
    if any(word in question_lower for word in ['symptom', 'sign']):
        return f"Common symptoms include: {answer}"
    elif any(word in question_lower for word in ['treat', 'cure', 'therapy']):
        return f"Treatment options may include: {answer}"
    elif any(word in question_lower for word in ['cause', 'reason']):
        return f"Potential causes include: {answer}"
    elif any(word in question_lower for word in ['prevent', 'avoid']):
        return f"Prevention strategies include: {answer}"
    
    # Default formatting
    if not answer.endswith(('.', '!', '?')):
        answer += '.'
    return answer[0].upper() + answer[1:]

@app.route('/api/examples', methods=['GET'])
def api_examples():
    """Get example questions"""
    examples = [
        "What are the symptoms of diabetes?",
        "How is hypertension treated?",
        "What causes asthma attacks?",
        "What are the side effects of chemotherapy?",
        "How can I prevent heart disease?",
        "What is the difference between Type 1 and Type 2 diabetes?",
        "What are the risk factors for stroke?",
        "How is pneumonia diagnosed?",
        "What are the treatments for arthritis?",
        "What causes migraine headaches?"
    ]
    
    return jsonify({"examples": examples})

@app.route('/api/history', methods=['GET'])
def api_history():
    """Get chat history"""
    global db
    
    limit = request.args.get('limit', 20, type=int)
    history = db.get_chat_history(limit)
    
    return jsonify({
        "history": history,
        "status": "success"
    })

@app.route('/api/statistics', methods=['GET'])
def api_statistics():
    """Get system statistics"""
    global db
    
    stats = db.get_statistics()
    
    return jsonify({
        "statistics": stats,
        "status": "success"
    })

@app.route('/api/clear-cache', methods=['POST'])
def api_clear_cache():
    """Clear old cache entries"""
    global db
    
    days = request.get_json().get('days', 30)
    deleted_count = db.clear_old_cache(days)
    
    return jsonify({
        "deleted_count": deleted_count,
        "status": "success"
    })

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    
    print("Starting Medical Q&A Chatbot Server...")
    print("Open http://localhost:5000 in your browser")
    app.run(debug=True, host='0.0.0.0', port=5000)
