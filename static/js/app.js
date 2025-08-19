class MedicalChatbot {
    constructor() {
        this.initialized = false;
        this.currentQuestion = '';
        this.chatHistory = [];
        this.sessionId = this.generateSessionId();
        this.initializeElements();
        this.bindEvents();
        this.loadExampleQuestions();
        this.checkSystemStatus();
        this.loadChatHistory();
    }

    generateSessionId() {
        return 'session_' + Math.random().toString(36).substr(2, 9) + '_' + Date.now();
    }

    initializeElements() {
        // Get DOM elements
        this.quickInitBtn = document.getElementById('quickInitBtn');
        this.fullInitBtn = document.getElementById('fullInitBtn');
        this.statusIndicator = document.getElementById('statusIndicator');
        this.statusDot = this.statusIndicator.querySelector('.status-dot');
        this.statusText = this.statusIndicator.querySelector('.status-text');
        this.questionInput = document.getElementById('questionInput');
        this.askBtn = document.getElementById('askBtn');
        this.clearBtn = document.getElementById('clearBtn');
        this.voiceBtn = document.getElementById('voiceBtn');
        this.chatContainer = document.getElementById('chatContainer');
        this.searchMethod = document.getElementById('searchMethod');
        this.numResults = document.getElementById('numResults');
        this.sliderValue = document.querySelector('.slider-value');
        this.loadingModal = document.getElementById('loadingModal');
        this.loadingTitle = document.getElementById('loadingTitle');
        this.loadingMessage = document.getElementById('loadingMessage');
        this.progressFill = document.getElementById('progressFill');
        this.exampleQuestions = document.getElementById('exampleQuestions');
        this.chatStats = document.getElementById('chatStats');
    }

    bindEvents() {
        // Initialize buttons
        this.quickInitBtn.addEventListener('click', () => this.quickInitialize());
        this.fullInitBtn.addEventListener('click', () => this.fullInitialize());
        
        // Ask button
        this.askBtn.addEventListener('click', () => this.askQuestion());
        
        // Enter key in textarea
        this.questionInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.askQuestion();
            }
        });
        
        // Clear chat
        this.clearBtn.addEventListener('click', () => this.clearChat());
        
        // Voice input (placeholder)
        this.voiceBtn.addEventListener('click', () => this.toggleVoiceInput());
        
        // Slider value update
        this.numResults.addEventListener('input', (e) => {
            this.sliderValue.textContent = e.target.value;
        });
        
        // Auto-resize textarea
        this.questionInput.addEventListener('input', () => {
            this.autoResizeTextarea();
        });
    }

    async loadExampleQuestions() {
        try {
            const response = await fetch('/api/examples');
            const data = await response.json();
            
            this.exampleQuestions.innerHTML = '';
            data.examples.slice(0, 6).forEach(question => {
                const btn = document.createElement('button');
                btn.className = 'example-question';
                btn.textContent = question;
                btn.addEventListener('click', () => {
                    this.questionInput.value = question;
                    this.autoResizeTextarea();
                });
                this.exampleQuestions.appendChild(btn);
            });
        } catch (error) {
            console.error('Error loading examples:', error);
        }
    }

    async checkSystemStatus() {
        try {
            const response = await fetch('/api/status');
            const status = await response.json();
            this.updateStatus(status);
        } catch (error) {
            console.error('Error checking status:', error);
        }
    }

    async quickInitialize() {
        this.showLoadingModal('Quick Start', 'Loading sample medical data for immediate use...');
        this.disableInitButtons();
        
        try {
            const response = await fetch('/api/initialize', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ mode: 'quick' })
            });
            
            const status = await response.json();
            this.updateStatus(status);
            
            // Poll for status updates
            this.pollInitializationStatus();
            
        } catch (error) {
            console.error('Error initializing system:', error);
            this.hideLoadingModal();
            this.showError('Failed to initialize system. Please try again.');
            this.enableInitButtons();
        }
    }

    async fullInitialize() {
        this.showLoadingModal('Full Dataset', 'Downloading complete MedQuAD dataset...');
        this.disableInitButtons();
        
        try {
            const response = await fetch('/api/initialize', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ mode: 'full' })
            });
            
            const status = await response.json();
            this.updateStatus(status);
            
            // Poll for status updates
            this.pollInitializationStatus();
            
        } catch (error) {
            console.error('Error initializing system:', error);
            this.hideLoadingModal();
            this.showError('Failed to initialize system. Please try again.');
            this.enableInitButtons();
        }
    }

    disableInitButtons() {
        this.quickInitBtn.disabled = true;
        this.fullInitBtn.disabled = true;
    }

    enableInitButtons() {
        this.quickInitBtn.disabled = false;
        this.fullInitBtn.disabled = false;
    }

    async pollInitializationStatus() {
        const pollInterval = setInterval(async () => {
            try {
                const response = await fetch('/api/status');
                const status = await response.json();
                
                this.updateStatus(status);
                this.updateLoadingModal(status);
                
                if (status.initialized || status.status === 'error') {
                    clearInterval(pollInterval);
                    this.hideLoadingModal();
                    this.enableInitButtons();
                    
                    if (status.initialized) {
                        this.enableChat();
                        const mode = status.quick_mode ? 'Quick mode' : 'Full dataset';
                        this.showSuccess(`${mode} initialized successfully! You can now ask medical questions.`);
                        this.hideWelcomeMessage();
                    } else {
                        this.showError(status.message || 'Initialization failed');
                    }
                }
            } catch (error) {
                console.error('Error polling status:', error);
                clearInterval(pollInterval);
                this.hideLoadingModal();
                this.initBtn.disabled = false;
            }
        }, 2000);
    }

    updateStatus(status) {
        this.initialized = status.initialized;
        
        // Update status indicator
        this.statusDot.className = 'status-dot';
        if (status.initialized) {
            this.statusDot.classList.add('initialized');
            this.statusText.textContent = 'Ready';
            this.enableChat();
        } else if (status.status === 'error') {
            this.statusText.textContent = 'Error';
            this.disableChat();
        } else if (['downloading', 'processing', 'finalizing'].includes(status.status)) {
            this.statusDot.classList.add('initializing');
            this.statusText.textContent = 'Initializing...';
            this.disableChat();
        } else {
            this.statusText.textContent = 'Not Initialized';
            this.disableChat();
        }
        
        // Update chat stats
        if (status.initialized) {
            this.chatStats.textContent = 'System ready - Ask your medical questions!';
        } else {
            this.chatStats.textContent = 'Please initialize the system to start asking questions';
        }
    }

    updateLoadingModal(status) {
        const progressMap = {
            'downloading': 25,
            'processing': 50,
            'finalizing': 75,
            'completed': 100
        };
        
        this.loadingMessage.textContent = status.message || 'Initializing...';
        const progress = progressMap[status.status] || 0;
        this.progressFill.style.width = `${progress}%`;
    }

    enableChat() {
        this.questionInput.disabled = false;
        this.askBtn.disabled = false;
        this.questionInput.placeholder = 'Type your medical question here... (e.g., What are the symptoms of diabetes?)';
        this.questionInput.focus();
    }

    disableChat() {
        this.questionInput.disabled = true;
        this.askBtn.disabled = true;
        this.questionInput.placeholder = 'Please initialize the system first...';
    }

    async askQuestion() {
        const question = this.questionInput.value.trim();
        if (!question || !this.initialized) return;

        this.currentQuestion = question;
        this.addQuestionToChat(question);
        this.showTypingIndicator();
        
        // Disable input while processing
        this.questionInput.disabled = true;
        this.askBtn.disabled = true;
        
        try {
            const response = await fetch('/api/ask', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    question: question,
                    method: this.searchMethod.value,
                    top_k: parseInt(this.numResults.value),
                    session_id: this.sessionId
                })
            });
            
            const data = await response.json();
            
            this.hideTypingIndicator();
            
            if (data.status === 'success') {
                this.addAnswerToChat(data);
                this.questionInput.value = '';
                this.autoResizeTextarea();
                
                // Show cache status
                if (data.from_cache) {
                    this.showSuccess(`Answer retrieved from cache in ${data.response_time.toFixed(2)}s`);
                }
            } else {
                this.showError(data.error || 'An error occurred while processing your question.');
            }
            
        } catch (error) {
            console.error('Error asking question:', error);
            this.hideTypingIndicator();
            this.showError('Network error. Please check your connection and try again.');
        } finally {
            // Re-enable input
            this.questionInput.disabled = false;
            this.askBtn.disabled = false;
            this.questionInput.focus();
        }
    }

    addQuestionToChat(question) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message';
        messageDiv.innerHTML = `
            <div class="message-question">
                <strong>You asked:</strong><br>
                ${this.escapeHtml(question)}
            </div>
        `;
        
        // Remove welcome message if it exists
        const welcomeMsg = this.chatContainer.querySelector('.welcome-message');
        if (welcomeMsg) {
            welcomeMsg.remove();
        }
        
        this.chatContainer.appendChild(messageDiv);
        this.scrollToBottom();
    }

    addAnswerToChat(data) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message';
        
        let entitiesHtml = '';
        if (this.hasEntities(data.entities)) {
            entitiesHtml = this.formatEntities(data.entities);
        }
        
        let resultsHtml = '';
        if (data.results && data.results.length > 0) {
            resultsHtml = this.formatResults(data.results, data.from_cache, data.response_time);
        } else {
            resultsHtml = '<div class="error-message"><i class="fas fa-exclamation-circle"></i>No relevant answers found. Try rephrasing your question.</div>';
        }
        
        messageDiv.innerHTML = `
            <div class="message-answer">
                ${entitiesHtml}
                ${resultsHtml}
            </div>
        `;
        
        this.chatContainer.appendChild(messageDiv);
        this.scrollToBottom();
        
        // Update chat history
        this.chatHistory.push({
            question: data.question,
            results: data.results,
            entities: data.entities,
            timestamp: new Date(),
            from_cache: data.from_cache,
            response_time: data.response_time
        });
        
        this.updateChatStats();
    }

    hasEntities(entities) {
        return entities.symptoms.length > 0 || 
               entities.diseases.length > 0 || 
               entities.treatments.length > 0;
    }

    formatEntities(entities) {
        if (!this.hasEntities(entities)) return '';
        
        let entitiesHtml = `
            <div class="entities-section">
                <div class="entities-title">
                    <i class="fas fa-tags"></i>
                    Detected Medical Entities
                </div>
                <div class="entities-grid">
        `;
        
        if (entities.symptoms.length > 0) {
            entitiesHtml += `
                <div class="entity-group">
                    <h4>Symptoms</h4>
                    <div class="entity-tags">
                        ${entities.symptoms.map(s => `<span class="entity-tag">${this.escapeHtml(s)}</span>`).join('')}
                    </div>
                </div>
            `;
        }
        
        if (entities.diseases.length > 0) {
            entitiesHtml += `
                <div class="entity-group">
                    <h4>Diseases</h4>
                    <div class="entity-tags">
                        ${entities.diseases.map(d => `<span class="entity-tag">${this.escapeHtml(d)}</span>`).join('')}
                    </div>
                </div>
            `;
        }
        
        if (entities.treatments.length > 0) {
            entitiesHtml += `
                <div class="entity-group">
                    <h4>Treatments</h4>
                    <div class="entity-tags">
                        ${entities.treatments.map(t => `<span class="entity-tag">${this.escapeHtml(t)}</span>`).join('')}
                    </div>
                </div>
            `;
        }
        
        entitiesHtml += '</div></div>';
        return entitiesHtml;
    }

    formatResults(results, fromCache = false, responseTime = 0) {
        let cacheIndicator = fromCache ? 
            `<span style="background: #c6f6d5; color: #2f855a; padding: 4px 8px; border-radius: 10px; font-size: 0.75rem; margin-left: 10px;"><i class="fas fa-bolt"></i> Cached (${responseTime.toFixed(2)}s)</span>` :
            `<span style="background: #e2e8f0; color: #4a5568; padding: 4px 8px; border-radius: 10px; font-size: 0.75rem; margin-left: 10px;"><i class="fas fa-search"></i> Live (${responseTime.toFixed(2)}s)</span>`;
        
        let resultsHtml = `
            <div class="results-section">
                <div class="results-title">
                    <i class="fas fa-brain"></i>
                    Relevant Medical Answers
                    ${cacheIndicator}
                </div>
        `;
        
        results.forEach((result, index) => {
            const scorePercentage = Math.round(result.score * 100);
            resultsHtml += `
                <div class="result-card" onclick="this.classList.toggle('expanded')">
                    <div class="result-header">
                        <span class="result-score">${scorePercentage}% Match</span>
                    </div>
                    <div class="result-question">
                        <strong>Q:</strong> ${this.escapeHtml(result.question)}
                    </div>
                    <div class="result-answer">
                        <strong>A:</strong> ${this.escapeHtml(result.answer)}
                    </div>
                    <div class="result-meta">
                        <span class="result-source">Source: ${this.escapeHtml(result.source)}</span>
                        <span class="result-method">${result.method}</span>
                    </div>
                </div>
            `;
        });
        
        resultsHtml += '</div>';
        return resultsHtml;
    }

    showTypingIndicator() {
        const typingDiv = document.createElement('div');
        typingDiv.className = 'typing-indicator';
        typingDiv.id = 'typingIndicator';
        typingDiv.innerHTML = `
            <i class="fas fa-robot"></i>
            <span>Searching medical knowledge base</span>
            <div class="typing-dots">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        `;
        
        this.chatContainer.appendChild(typingDiv);
        this.scrollToBottom();
    }

    hideTypingIndicator() {
        const typingIndicator = document.getElementById('typingIndicator');
        if (typingIndicator) {
            typingIndicator.remove();
        }
    }

    clearChat() {
        this.chatContainer.innerHTML = `
            <div class="welcome-message">
                <div class="welcome-icon">
                    <i class="fas fa-user-md"></i>
                </div>
                <h3>Welcome to the Medical Q&A Assistant</h3>
                <p>I'm here to help answer your medical questions using a comprehensive medical knowledge base. 
                   Please initialize the system and then ask your question below.</p>
            </div>
        `;
        this.chatHistory = [];
        this.updateChatStats();
    }

    toggleVoiceInput() {
        if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            const recognition = new SpeechRecognition();
            
            recognition.continuous = false;
            recognition.interimResults = false;
            recognition.lang = 'en-US';
            
            recognition.onstart = () => {
                this.voiceBtn.innerHTML = '<i class="fas fa-stop"></i> Stop Listening';
                this.voiceBtn.classList.add('btn-primary');
                this.voiceBtn.classList.remove('btn-secondary');
            };
            
            recognition.onresult = (event) => {
                const transcript = event.results[0][0].transcript;
                this.questionInput.value = transcript;
                this.autoResizeTextarea();
            };
            
            recognition.onend = () => {
                this.voiceBtn.innerHTML = '<i class="fas fa-microphone"></i> Voice Input';
                this.voiceBtn.classList.remove('btn-primary');
                this.voiceBtn.classList.add('btn-secondary');
            };
            
            recognition.onerror = (event) => {
                console.error('Speech recognition error:', event.error);
                this.showError('Voice recognition failed. Please try typing your question.');
                this.voiceBtn.innerHTML = '<i class="fas fa-microphone"></i> Voice Input';
                this.voiceBtn.classList.remove('btn-primary');
                this.voiceBtn.classList.add('btn-secondary');
            };
            
            recognition.start();
        } else {
            this.showError('Voice recognition is not supported in your browser.');
        }
    }

    autoResizeTextarea() {
        this.questionInput.style.height = 'auto';
        this.questionInput.style.height = Math.min(this.questionInput.scrollHeight, 150) + 'px';
    }

    showLoadingModal(title = 'Initializing System', message = 'Please wait...') {
        this.loadingModal.classList.add('show');
        this.loadingTitle.textContent = title;
        this.loadingMessage.textContent = message;
        this.progressFill.style.width = '0%';
    }

    hideWelcomeMessage() {
        const welcomeMsg = this.chatContainer.querySelector('.welcome-message');
        if (welcomeMsg) {
            welcomeMsg.style.display = 'none';
        }
    }

    hideLoadingModal() {
        this.loadingModal.classList.remove('show');
    }

    async loadChatHistory() {
        try {
            const response = await fetch('/api/history?limit=10');
            const data = await response.json();
            
            if (data.status === 'success' && data.history.length > 0) {
                // Load recent history into chat (optional - can be enabled/disabled)
                console.log(`Loaded ${data.history.length} previous conversations`);
            }
        } catch (error) {
            console.error('Error loading chat history:', error);
        }
    }

    updateChatStats() {
        const totalQuestions = this.chatHistory.length;
        if (totalQuestions > 0) {
            this.chatStats.textContent = `${totalQuestions} question${totalQuestions !== 1 ? 's' : ''} asked this session`;
        } else if (this.initialized) {
            this.chatStats.textContent = 'System ready - Ask your medical questions!';
        }
    }

    scrollToBottom() {
        this.chatContainer.scrollTop = this.chatContainer.scrollHeight;
    }

    showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'error-message';
        errorDiv.innerHTML = `
            <i class="fas fa-exclamation-circle"></i>
            ${this.escapeHtml(message)}
        `;
        
        this.chatContainer.appendChild(errorDiv);
        this.scrollToBottom();
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (errorDiv.parentNode) {
                errorDiv.remove();
            }
        }, 5000);
    }

    showSuccess(message) {
        const successDiv = document.createElement('div');
        successDiv.className = 'success-message';
        successDiv.innerHTML = `
            <i class="fas fa-check-circle"></i>
            ${this.escapeHtml(message)}
        `;
        
        this.chatContainer.appendChild(successDiv);
        this.scrollToBottom();
        
        // Auto-remove after 3 seconds
        setTimeout(() => {
            if (successDiv.parentNode) {
                successDiv.remove();
            }
        }, 3000);
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Initialize the chatbot when the page loads
document.addEventListener('DOMContentLoaded', () => {
    window.medicalChatbot = new MedicalChatbot();
});

// Add some utility functions for enhanced UX
document.addEventListener('DOMContentLoaded', () => {
    // Add smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
    
    // Add keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        // Ctrl/Cmd + Enter to ask question
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            e.preventDefault();
            if (window.medicalChatbot && window.medicalChatbot.initialized) {
                window.medicalChatbot.askQuestion();
            }
        }
        
        // Escape to clear chat
        if (e.key === 'Escape') {
            if (window.medicalChatbot) {
                window.medicalChatbot.clearChat();
            }
        }
    });
    
    // Add loading states for better UX
    const originalFetch = window.fetch;
    window.fetch = function(...args) {
        const promise = originalFetch.apply(this, args);
        
        // Add loading class to body during API calls
        document.body.classList.add('loading');
        
        promise.finally(() => {
            document.body.classList.remove('loading');
        });
        
        return promise;
    };
});
