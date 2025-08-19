import re
import nltk
from nltk.tokenize import word_tokenize, sent_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
import spacy
from typing import List, Dict, Set

class MedicalEntityRecognizer:
    def __init__(self):
        # Download required NLTK data
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            nltk.download('punkt')
        
        try:
            nltk.data.find('corpora/stopwords')
        except LookupError:
            nltk.download('stopwords')
            
        try:
            nltk.data.find('corpora/wordnet')
        except LookupError:
            nltk.download('wordnet')
        
        self.lemmatizer = WordNetLemmatizer()
        self.stop_words = set(stopwords.words('english'))
        
        # Load spaCy model (fallback to basic if not available)
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            print("spaCy model 'en_core_web_sm' not found. Using basic entity recognition.")
            self.nlp = None
        
        # Medical entity dictionaries
        self.symptoms = {
            'fever', 'headache', 'cough', 'fatigue', 'nausea', 'vomiting', 'diarrhea',
            'constipation', 'abdominal pain', 'chest pain', 'shortness of breath',
            'dizziness', 'weakness', 'joint pain', 'muscle pain', 'sore throat',
            'runny nose', 'congestion', 'rash', 'itching', 'swelling', 'bruising',
            'bleeding', 'numbness', 'tingling', 'vision problems', 'hearing loss',
            'memory loss', 'confusion', 'anxiety', 'depression', 'insomnia',
            'weight loss', 'weight gain', 'loss of appetite', 'increased appetite',
            'frequent urination', 'painful urination', 'blood in urine', 'back pain',
            'neck pain', 'stiffness', 'tremor', 'seizure', 'fainting', 'palpitations'
        }
        
        self.diseases = {
            'diabetes', 'hypertension', 'asthma', 'copd', 'pneumonia', 'bronchitis',
            'influenza', 'covid-19', 'coronavirus', 'heart disease', 'stroke',
            'cancer', 'tumor', 'arthritis', 'osteoporosis', 'fibromyalgia',
            'migraine', 'epilepsy', 'alzheimer', 'parkinson', 'multiple sclerosis',
            'lupus', 'rheumatoid arthritis', 'crohn disease', 'ulcerative colitis',
            'irritable bowel syndrome', 'gastroesophageal reflux', 'peptic ulcer',
            'kidney disease', 'liver disease', 'thyroid disorder', 'anemia',
            'leukemia', 'lymphoma', 'melanoma', 'breast cancer', 'lung cancer',
            'prostate cancer', 'colon cancer', 'skin cancer', 'brain tumor',
            'depression', 'anxiety disorder', 'bipolar disorder', 'schizophrenia',
            'adhd', 'autism', 'eating disorder', 'substance abuse', 'addiction'
        }
        
        self.treatments = {
            'medication', 'surgery', 'therapy', 'physical therapy', 'chemotherapy',
            'radiation therapy', 'immunotherapy', 'antibiotics', 'antiviral',
            'antifungal', 'pain medication', 'anti-inflammatory', 'steroid',
            'insulin', 'blood pressure medication', 'cholesterol medication',
            'antidepressant', 'antihistamine', 'decongestant', 'cough suppressant',
            'expectorant', 'bronchodilator', 'inhaler', 'nebulizer', 'oxygen therapy',
            'dialysis', 'transplant', 'vaccination', 'immunization', 'screening',
            'biopsy', 'x-ray', 'ct scan', 'mri', 'ultrasound', 'endoscopy',
            'colonoscopy', 'mammography', 'blood test', 'urine test', 'ecg',
            'ekg', 'stress test', 'holter monitor', 'pacemaker', 'stent',
            'bypass surgery', 'angioplasty', 'catheterization', 'ablation'
        }
        
        # Compile regex patterns for better matching
        self.symptom_patterns = self._compile_patterns(self.symptoms)
        self.disease_patterns = self._compile_patterns(self.diseases)
        self.treatment_patterns = self._compile_patterns(self.treatments)
    
    def _compile_patterns(self, entities: Set[str]) -> List[re.Pattern]:
        """Compile regex patterns for entity matching"""
        patterns = []
        for entity in entities:
            # Create pattern that matches the entity with word boundaries
            pattern = re.compile(r'\b' + re.escape(entity) + r'\b', re.IGNORECASE)
            patterns.append((pattern, entity))
        return patterns
    
    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract medical entities from text"""
        entities = {
            'symptoms': [],
            'diseases': [],
            'treatments': [],
            'general_entities': []
        }
        
        # Clean and preprocess text
        text = text.lower().strip()
        
        # Extract symptoms
        for pattern, entity in self.symptom_patterns:
            if pattern.search(text):
                entities['symptoms'].append(entity)
        
        # Extract diseases
        for pattern, entity in self.disease_patterns:
            if pattern.search(text):
                entities['diseases'].append(entity)
        
        # Extract treatments
        for pattern, entity in self.treatment_patterns:
            if pattern.search(text):
                entities['treatments'].append(entity)
        
        # Use spaCy for general entity recognition if available
        if self.nlp:
            doc = self.nlp(text)
            for ent in doc.ents:
                if ent.label_ in ['PERSON', 'ORG', 'GPE', 'DATE', 'TIME', 'MONEY', 'QUANTITY']:
                    entities['general_entities'].append({
                        'text': ent.text,
                        'label': ent.label_
                    })
        
        # Remove duplicates
        entities['symptoms'] = list(set(entities['symptoms']))
        entities['diseases'] = list(set(entities['diseases']))
        entities['treatments'] = list(set(entities['treatments']))
        
        return entities
    
    def preprocess_text(self, text: str) -> str:
        """Preprocess text for better matching"""
        # Convert to lowercase
        text = text.lower()
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Remove special characters but keep medical terms
        text = re.sub(r'[^\w\s\-]', ' ', text)
        
        return text
    
    def get_key_terms(self, text: str) -> List[str]:
        """Extract key medical terms from text"""
        preprocessed = self.preprocess_text(text)
        tokens = word_tokenize(preprocessed)
        
        # Remove stopwords and lemmatize
        key_terms = []
        for token in tokens:
            if token not in self.stop_words and len(token) > 2:
                lemmatized = self.lemmatizer.lemmatize(token)
                key_terms.append(lemmatized)
        
        return key_terms
