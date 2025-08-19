import re
from typing import List, Dict, Optional
import spacy
from collections import defaultdict

class AnswerGenerator:
    """Enhanced answer generation with context-aware synthesis"""
    
    def __init__(self, nlp_model: str = "en_core_web_sm"):
        self.nlp = spacy.load(nlp_model)
        self.qa_patterns = {
            'treatment': ["how to treat", "treatment for", "how is .* treated", "what's the treatment for"],
            'symptoms': ["symptoms of", "signs of", "how to know if", "how to tell if"],
            'causes': ["what causes", "why do people get", "reasons for", "risk factors for"],
            'prevention': ["how to prevent", "prevention of", "how to avoid", "ways to prevent"],
            'diagnosis': ["how is .* diagnosed", "tests for", "diagnosis of", "how to diagnose"]
        }
    
    def get_question_type(self, question: str) -> str:
        """Classify the type of question to determine answer structure"""
        question = question.lower()
        for q_type, patterns in self.qa_patterns.items():
            if any(re.search(pattern, question) for pattern in patterns):
                return q_type
        return 'general'
    
    def synthesize_answer(self, question: str, search_results: List[Dict]) -> Dict:
        """Generate a comprehensive answer by synthesizing multiple search results"""
        if not search_results:
            return {
                'answer': "I couldn't find a specific answer to your question in my medical database. "
                         "Please consult a healthcare professional for medical advice.",
                'sources': [],
                'confidence': 0.0
            }
        
        question_type = self.get_question_type(question)
        answer_parts = []
        seen_answers = set()
        sources = []
        total_confidence = 0.0
        
        # Process each result and extract relevant information
        for result in search_results:
            answer = result.get('answer', '').strip()
            if not answer or answer in seen_answers:
                continue
                
            seen_answers.add(answer)
            score = result.get('score', 0.0)
            source = result.get('source', 'Medical Database')
            
            # Clean and format the answer
            answer = self._clean_answer(answer, question_type)
            if answer:
                answer_parts.append(answer)
                if source not in sources:
                    sources.append(source)
                total_confidence += score
        
        # Combine answers and calculate overall confidence
        if not answer_parts:
            return {
                'answer': "I don't have enough information to answer that question accurately. "
                         "Please consult a healthcare professional for specific medical advice.",
                'sources': [],
                'confidence': 0.0
            }
        
        combined_answer = self._combine_answers(question_type, answer_parts)
        avg_confidence = total_confidence / len(answer_parts) if answer_parts else 0.0
        
        return {
            'answer': combined_answer,
            'sources': sources[:3],  # Limit to top 3 sources
            'confidence': min(1.0, avg_confidence * 1.5),  # Boost confidence for combined answers
            'entities': self._extract_entities(combined_answer)
        }
    
    def _clean_answer(self, answer: str, question_type: str) -> str:
        """Clean and format answer based on question type"""
        # Remove citations and references
        answer = re.sub(r'\[\d+\]', '', answer)
        answer = re.sub(r'\([^)]*\)', '', answer)  # Remove parentheses content
        
        # Clean up whitespace
        answer = ' '.join(answer.split())
        
        # Format based on question type
        if question_type == 'symptoms' and not answer.lower().startswith(('symptoms', 'signs')):
            answer = f"Symptoms may include: {answer}"
        elif question_type == 'treatment' and not answer.lower().startswith(('treatment', 'treat')):
            answer = f"Treatment options include: {answer}"
            
        return answer
    
    def _combine_answers(self, question_type: str, answers: List[str]) -> str:
        """Combine multiple answers into a coherent response"""
        if not answers:
            return ""
            
        if len(answers) == 1:
            return answers[0]
            
        # Remove duplicates while preserving order
        unique_answers = []
        seen = set()
        for ans in answers:
            if ans.lower() not in seen:
                seen.add(ans.lower())
                unique_answers.append(ans)
        
        # Combine based on question type
        if question_type == 'symptoms':
            return self._combine_symptoms(unique_answers)
        elif question_type == 'treatment':
            return self._combine_treatments(unique_answers)
        else:
            return self._combine_general(unique_answers)
    
    def _combine_symptoms(self, answers: List[str]) -> str:
        """Combine symptom-related answers"""
        symptoms = set()
        for ans in answers:
            # Extract symptoms from each answer
            doc = self.nlp(ans)
            for sent in doc.sents:
                sent_text = sent.text.lower()
                if 'symptom' in sent_text or 'sign' in sent_text:
                    symptoms.update([chunk.text for chunk in sent.noun_chunks])
        
        if symptoms:
            symptom_list = ", ".join(sorted(list(symptoms)))
            return f"Common symptoms may include: {symptom_list}."
        return ". ".join(answers[:3])  # Fallback to first few answers
    
    def _combine_treatments(self, answers: List[str]) -> str:
        """Combine treatment-related answers"""
        treatments = defaultdict(list)
        for ans in answers:
            doc = self.nlp(ans)
            for sent in doc.sents:
                sent_text = sent.text.lower()
                if any(word in sent_text for word in ['treat', 'treatment', 'therapy', 'medication']):
                    # Simple extraction of treatment phrases
                    for chunk in sent.noun_chunks:
                        if 'treatment' in chunk.text.lower():
                            continue
                        treatments[chunk.root.lemma_].append(chunk.text)
        
        if treatments:
            unique_treatments = []
            for lemma, forms in treatments.items():
                # Take the most common form of each treatment
                unique_treatments.append(max(set(forms), key=forms.count))
            
            treatment_list = ", ".join(unique_treatments[:5])  # Limit to top 5 treatments
            return f"Treatment options may include: {treatment_list}."
        
        return ". ".join(answers[:3])  # Fallback to first few answers
    
    def _combine_general(self, answers: List[str]) -> str:
        """Combine general answers"""
        # Simple concatenation with some basic de-duplication
        combined = []
        seen = set()
        
        for ans in answers:
            # Simple deduplication by checking if answer is a substring of any existing answer
            is_duplicate = any(ans.lower() in existing.lower() or existing.lower() in ans.lower() 
                              for existing in combined)
            if not is_duplicate:
                combined.append(ans)
                if len(combined) >= 3:  # Limit to top 3 unique answers
                    break
        
        return " ".join(combined)
    
    def _extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract medical entities from text"""
        doc = self.nlp(text)
        entities = {
            'symptoms': set(),
            'diseases': set(),
            'treatments': set()
        }
        
        # Simple rule-based entity extraction
        for ent in doc.ents:
            if ent.label_ in ['DISEASE', 'CONDITION']:
                entities['diseases'].add(ent.text)
            elif ent.label_ == 'SYMPTOM':
                entities['symptoms'].add(ent.text)
        
        # Also look for treatment-related terms
        for token in doc:
            if token.pos_ in ['NOUN', 'PROPN'] and token.text.lower() in ['treatment', 'therapy', 'medication', 'surgery']:
                for child in token.children:
                    if child.pos_ in ['NOUN', 'PROPN']:
                        entities['treatments'].add(child.text)
        
        # Convert sets to lists for JSON serialization
        return {k: list(v) for k, v in entities.items() if v}
