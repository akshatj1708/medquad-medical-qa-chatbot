import sqlite3
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

class ChatDatabase:
    def __init__(self, db_path="data/chatbot.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(exist_ok=True)
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Create chat_history table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question TEXT NOT NULL,
                    question_hash TEXT UNIQUE NOT NULL,
                    answer_data TEXT NOT NULL,
                    entities TEXT,
                    search_method TEXT,
                    num_results INTEGER,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    response_time REAL
                )
            ''')
            
            # Create query_cache table for faster responses
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS query_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question_hash TEXT UNIQUE NOT NULL,
                    question TEXT NOT NULL,
                    cached_response TEXT NOT NULL,
                    search_method TEXT,
                    num_results INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_accessed DATETIME DEFAULT CURRENT_TIMESTAMP,
                    access_count INTEGER DEFAULT 1
                )
            ''')
            
            # Create user_sessions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT UNIQUE NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_activity DATETIME DEFAULT CURRENT_TIMESTAMP,
                    total_questions INTEGER DEFAULT 0
                )
            ''')
            
            conn.commit()
    
    def get_question_hash(self, question: str, method: str = "hybrid", num_results: int = 3) -> str:
        """Generate a hash for the question to use as cache key"""
        cache_key = f"{question.lower().strip()}_{method}_{num_results}"
        return hashlib.md5(cache_key.encode()).hexdigest()
    
    def get_cached_response(self, question: str, method: str = "hybrid", num_results: int = 3) -> Optional[Dict]:
        """Get cached response for a question"""
        question_hash = self.get_question_hash(question, method, num_results)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT cached_response, access_count
                FROM query_cache 
                WHERE question_hash = ?
            ''', (question_hash,))
            
            result = cursor.fetchone()
            
            if result:
                # Update access statistics
                cursor.execute('''
                    UPDATE query_cache 
                    SET last_accessed = CURRENT_TIMESTAMP, access_count = access_count + 1
                    WHERE question_hash = ?
                ''', (question_hash,))
                conn.commit()
                
                cached_data = json.loads(result[0])
                cached_data['from_cache'] = True
                cached_data['cache_hits'] = result[1] + 1
                return cached_data
        
        return None
    
    def cache_response(self, question: str, response_data: Dict, method: str = "hybrid", num_results: int = 3):
        """Cache a response for future use"""
        question_hash = self.get_question_hash(question, method, num_results)
        cached_response = json.dumps(response_data, ensure_ascii=False)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO query_cache 
                (question_hash, question, cached_response, search_method, num_results)
                VALUES (?, ?, ?, ?, ?)
            ''', (question_hash, question, cached_response, method, num_results))
            
            conn.commit()
    
    def save_chat_history(self, question: str, response_data: Dict, method: str = "hybrid", 
                         num_results: int = 3, response_time: float = 0.0):
        """Save chat interaction to history"""
        question_hash = self.get_question_hash(question, method, num_results)
        answer_data = json.dumps(response_data, ensure_ascii=False)
        entities = json.dumps(response_data.get('entities', {}), ensure_ascii=False)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR IGNORE INTO chat_history 
                (question, question_hash, answer_data, entities, search_method, num_results, response_time)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (question, question_hash, answer_data, entities, method, num_results, response_time))
            
            conn.commit()
    
    def get_chat_history(self, limit: int = 50) -> List[Dict]:
        """Get recent chat history"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT question, answer_data, entities, search_method, timestamp, response_time
                FROM chat_history 
                ORDER BY timestamp DESC 
                LIMIT ?
            ''', (limit,))
            
            results = cursor.fetchall()
            
            history = []
            for row in results:
                history.append({
                    'question': row[0],
                    'answer_data': json.loads(row[1]),
                    'entities': json.loads(row[2]),
                    'search_method': row[3],
                    'timestamp': row[4],
                    'response_time': row[5]
                })
            
            return history
    
    def get_statistics(self) -> Dict:
        """Get database statistics"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Total questions
            cursor.execute('SELECT COUNT(*) FROM chat_history')
            total_questions = cursor.fetchone()[0]
            
            # Cache hits
            cursor.execute('SELECT COUNT(*) FROM query_cache')
            cached_queries = cursor.fetchone()[0]
            
            # Average response time
            cursor.execute('SELECT AVG(response_time) FROM chat_history WHERE response_time > 0')
            avg_response_time = cursor.fetchone()[0] or 0
            
            # Most common entities
            cursor.execute('''
                SELECT entities FROM chat_history 
                WHERE entities != '{}' AND entities IS NOT NULL
                ORDER BY timestamp DESC LIMIT 100
            ''')
            
            entity_counts = {'symptoms': {}, 'diseases': {}, 'treatments': {}}
            for row in cursor.fetchall():
                try:
                    entities = json.loads(row[0])
                    for category in entity_counts:
                        for entity in entities.get(category, []):
                            entity_counts[category][entity] = entity_counts[category].get(entity, 0) + 1
                except:
                    continue
            
            return {
                'total_questions': total_questions,
                'cached_queries': cached_queries,
                'avg_response_time': round(avg_response_time, 3),
                'top_entities': {
                    category: dict(sorted(entities.items(), key=lambda x: x[1], reverse=True)[:5])
                    for category, entities in entity_counts.items()
                }
            }
    
    def clear_old_cache(self, days: int = 30):
        """Clear cache entries older than specified days"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                DELETE FROM query_cache 
                WHERE created_at < datetime('now', '-{} days')
            '''.format(days))
            
            deleted_count = cursor.rowcount
            conn.commit()
            
            return deleted_count
