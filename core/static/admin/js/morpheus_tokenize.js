/**
 * Morpheus Tokenize JavaScript functionality
 * 
 * Enhanced tokenize functionality using Morpheus morphological analysis engine
 * to generate all possible inflected forms instead of just attested ones.
 */

class MorpheusTokenize {
    constructor() {
        this.disambiguationData = {};
        this.analysisData = {};
    }

    /**
     * Tokenize a Greek lemma using Morpheus
     */
    async tokenizeGreek(lemma) {
        try {
            // Use the correct endpoint based on current page
            const isAutoPage = window.location.pathname.includes('/admin/auto/');
            const endpoint = isAutoPage ? '/admin/auto/tokenize-greek/' : '/admin/semi/tokenize-greek/';
            const response = await this.makeRequest(endpoint, {
                lemma: lemma
            });

            if (response.success) {
                this.disambiguationData = response.disambiguation || {};
                this.analysisData = response.analysis || {};
                
                return {
                    success: true,
                    tokens: response.tokens,
                    count: response.count,
                    disambiguation: response.disambiguation,
                    analysis: response.analysis,
                    source: 'morpheus'
                };
            } else {
                throw new Error(response.error || 'Failed to tokenize Greek lemma');
            }
        } catch (error) {
            console.error('Greek tokenize error:', error);
            throw error;
        }
    }

    /**
     * Tokenize a Latin lemma using Morpheus
     */
    async tokenizeLatin(lemma) {
        try {
            // Use the correct endpoint based on current page
            const isAutoPage = window.location.pathname.includes('/admin/auto/');
            const endpoint = isAutoPage ? '/admin/auto/tokenize-latin/' : '/admin/semi/tokenize-latin/';
            const response = await this.makeRequest(endpoint, {
                lemma: lemma
            });

            if (response.success) {
                this.disambiguationData = response.disambiguation || {};
                this.analysisData = response.analysis || {};
                
                return {
                    success: true,
                    tokens: response.tokens,
                    count: response.count,
                    disambiguation: response.disambiguation,
                    analysis: response.analysis,
                    source: 'morpheus'
                };
            } else {
                throw new Error(response.error || 'Failed to tokenize Latin lemma');
            }
        } catch (error) {
            console.error('Latin tokenize error:', error);
            throw error;
        }
    }

    /**
     * Make HTTP request with CSRF token
     */
    async makeRequest(url, data) {
        const csrfToken = this.getCSRFToken();
        
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify(data)
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        const contentType = response.headers.get('content-type');
        if (contentType && contentType.includes('application/json')) {
            return await response.json();
        } else {
            throw new Error('Authentication required. Please log in and try again.');
        }
    }

    /**
     * Get CSRF token from various sources
     */
    getCSRFToken() {
        let csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
        if (!csrfToken) {
            csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value;
        }
        if (!csrfToken) {
            csrfToken = document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
        }
        return csrfToken;
    }

    /**
     * Add tokens to snippets textarea with disambiguation information
     * The ambiguity information will be stored in the annotation's ambiguity field
     * rather than shown in the UI, making it suitable for batch operations.
     */
    addTokensToSnippets(tokens, disambiguation = {}, analysis = {}) {
        const snippetsTextarea = document.getElementById('snippets');
        if (!snippetsTextarea) {
            throw new Error('Could not find snippets textarea');
        }

        const currentSnippets = snippetsTextarea.value.trim();
        const existingSnippets = currentSnippets ? 
            currentSnippets.split('\n').map(s => s.trim()).filter(s => s.length > 0) : [];

        // Prepare new tokens with optional morphological analysis
        const newTokens = tokens.map(token => {
            let tokenWithAnalysis = token;
            if (analysis[token] && analysis[token].morphology) {
                tokenWithAnalysis += ` [${analysis[token].morphology}]`;
            }
            return tokenWithAnalysis;
        });

        // Combine existing and new snippets
        const allSnippets = [...existingSnippets, ...newTokens];
        
        // Remove duplicates (case-sensitive)
        const uniqueSnippets = [...new Set(allSnippets)];
        
        // Sort alphabetically
        const sortedSnippets = uniqueSnippets.sort();
        
        // Update textarea
        snippetsTextarea.value = sortedSnippets.join('\n');
    }

    /**
     * Show disambiguation information in a modal
     */
    showDisambiguationModal(disambiguation) {
        if (!disambiguation || Object.keys(disambiguation).length === 0) {
            return;
        }

        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.style.cssText = 'display: block; position: fixed; z-index: 1000; left: 0; top: 0; width: 100%; height: 100%; background-color: rgba(0,0,0,0.5);';
        
        modal.innerHTML = `
            <div class="modal-content" style="background-color: #fefefe; margin: 5% auto; padding: 20px; border: 1px solid #888; width: 80%; max-width: 600px; border-radius: 8px;">
                <div class="modal-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                    <h2>Disambiguation Information</h2>
                    <span class="close" onclick="this.closest('.modal').remove()" style="color: #aaa; font-size: 28px; font-weight: bold; cursor: pointer;">&times;</span>
                </div>
                <div class="modal-body">
                    <p>Some forms correspond to multiple lemmas. Here are the possibilities:</p>
                    <ul>
                        ${Object.entries(disambiguation).map(([form, lemmas]) => 
                            `<li><strong>${form}</strong>: ${lemmas.join(', ')}</li>`
                        ).join('')}
                    </ul>
                </div>
                <div style="display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px;">
                    <button type="button" class="btn btn-primary" onclick="this.closest('.modal').remove()">Close</button>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
    }

    /**
     * Check Morpheus status
     */
    async checkStatus() {
        try {
            const response = await this.makeRequest('/admin/auto/morpheus-status/', {});
            return response;
        } catch (error) {
            console.error('Status check error:', error);
            return { success: false, error: error.message };
        }
    }
}

// Global instance
window.morpheusTokenize = new MorpheusTokenize();

// Enhanced tokenize functions
window.tokenizeGreekLemma = async function() {
    const lemma = document.getElementById('lemma-input').value.trim();
    
    if (!lemma) {
        alert('Please enter a Greek lemma.');
        return;
    }
    
    // Show loading state
    const tokenizeButton = document.querySelector('#tokenize-modal .btn-primary');
    const originalText = tokenizeButton.textContent;
    tokenizeButton.textContent = 'Loading...';
    tokenizeButton.disabled = true;
    
    try {
        const result = await window.morpheusTokenize.tokenizeGreek(lemma);
        
        // Add tokens to snippets
        window.morpheusTokenize.addTokensToSnippets(
            result.tokens, 
            result.disambiguation, 
            result.analysis
        );
        
        // Show success message
        let message = `Successfully tokenized Greek lemma "${lemma}". Added ${result.count} forms to snippets.`;
        
        if (result.disambiguation && Object.keys(result.disambiguation).length > 0) {
            const ambiguousCount = Object.keys(result.disambiguation).length;
            message += `\n\n${ambiguousCount} forms have multiple possible lemmas. These will be stored in the annotation's ambiguity field for later disambiguation.`;
        }
        
        alert(message);
        
        // Close the modal
        closeTokenizeModal();
        
    } catch (error) {
        alert('Error: ' + error.message);
    } finally {
        // Restore button state
        tokenizeButton.textContent = originalText;
        tokenizeButton.disabled = false;
    }
};

window.tokenizeLatinLemma = async function() {
    const lemma = document.getElementById('latin-lemma-input').value.trim();
    
    if (!lemma) {
        alert('Please enter a Latin lemma.');
        return;
    }
    
    // Show loading state
    const tokenizeButton = document.querySelector('#latin-tokenize-modal .btn-primary');
    const originalText = tokenizeButton.textContent;
    tokenizeButton.textContent = 'Loading...';
    tokenizeButton.disabled = true;
    
    try {
        const result = await window.morpheusTokenize.tokenizeLatin(lemma);
        
        // Add tokens to snippets
        window.morpheusTokenize.addTokensToSnippets(
            result.tokens, 
            result.disambiguation, 
            result.analysis
        );
        
        // Show success message
        let message = `Successfully tokenized Latin lemma "${lemma}". Added ${result.count} forms to snippets.`;
        
        if (result.disambiguation && Object.keys(result.disambiguation).length > 0) {
            const ambiguousCount = Object.keys(result.disambiguation).length;
            message += `\n\n${ambiguousCount} forms have multiple possible lemmas. These will be stored in the annotation's ambiguity field for later disambiguation.`;
        }
        
        alert(message);
        
        // Close the modal
        closeLatinTokenizeModal();
        
    } catch (error) {
        alert('Error: ' + error.message);
    } finally {
        // Restore button state
        tokenizeButton.textContent = originalText;
        tokenizeButton.disabled = false;
    }
};
