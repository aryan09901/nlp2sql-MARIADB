// MariaQueryAI Pro - Dashboard JavaScript
const dashboard = {
        baseUrl: null,
        conversationHistory: [],
        currentSessionId: null,
        currentSql: "",

        init() {
            this.baseUrl = window.location.origin;
            this.currentSessionId = this.generateSessionId();
            this.currentSql = ""; // To store the latest generated SQL
            this.setupEventListeners();
            this.loadQueryHistory();
            this.loadSchemaInfo();
        },

        generateSessionId() {
            return 'session_' + Math.random().toString(36).substr(2, 9);
        },

        setupEventListeners() {
            document.getElementById('questionInput').addEventListener('keypress', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.executeQuery();
                }
            });
        },

        async executeQuery() {
            const question = document.getElementById('questionInput').value.trim();
            if (!question) return;

            this.showLoader('Converting your question to SQL...');

            try {
                const response = await fetch(`${this.baseUrl}/api/nl2sql-and-execute`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        question: question,
                        session_id: this.currentSessionId,
                        explain: true
                    })
                });

                this.hideLoader();
                const data = await response.json();

                if (response.ok) {
                    this.currentSql = data.sql;
                    this.displaySql(data);
                    this.displayResults(data);
                    this.addToConversationHistory(question, data);
                    this.loadQueryHistory(); // Refresh history
                    this.updateStats();
                } else {
                    this.showError(data.detail || 'Error converting query');
                }
            } catch (error) {
                this.showError('Network error: ' + error.message);
                this.hideLoader();
            }
        },

        async explainQuery() {
            if (!this.currentSql) {
                this.showToast('First, convert a question to SQL.', 'error');
                return;
            }
            this.showLoader('Generating explanation...');
            // This is a simplified example. A dedicated /explain endpoint would be better.
            // For now, we re-run the query to get an explanation.
            try {
                const response = await fetch(`${this.baseUrl}/api/nl2sql`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        question: `Explain this SQL query: ${this.currentSql}`,
                        explain: true
                    })
                });
                this.hideLoader();
                const data = await response.json();
                if (response.ok) {
                    document.getElementById('explanationOutput').innerHTML = `
                    <div class="explanation">
                        <h4>AI Explanation:</h4>
                        <p>${data.explanation || 'Could not generate an explanation.'}</p>
                    </div>
                `;
                } else {
                    this.showError(data.detail || 'Error getting explanation');
                }
            } catch (error) {
                this.showError('Network error: ' + error.message);
                this.hideLoader();
            }
        },

        displaySql(data) {
            const sqlOutput = document.getElementById('sqlOutput');
            const explanationOutput = document.getElementById('explanationOutput');

            sqlOutput.innerHTML = `
            <h4>Generated SQL:</h4>
            <pre class="sql-code">${this.highlightSQL(data.sql)}</pre>
            <div class="query-meta">
                <span class="confidence">Confidence: ${((data.confidence || 0.9) * 100).toFixed(1)}%</span>
                <button class="btn btn-secondary btn-sm" onclick="dashboard.copyToClipboard('${data.sql.replace(/'/g, "\\'")}')">Copy SQL</button>
            </div>
        `;

            if (data.explanation) {
                explanationOutput.innerHTML = `
                <h4>AI Explanation:</h4>
                <p>${data.explanation}</p>
            `;
            } else {
                explanationOutput.innerHTML = '';
            }
        },

        displayResults(data) {
            const resultsTable = document.getElementById('resultsTable');

            if (!data.rows || data.rows.length === 0) {
                resultsTable.innerHTML = '<div class="loading">Query executed, but no results were returned.</div>';
                return;
            }

            let tableHTML = `
                <table class="results-table">
                    <thead>
                        <tr>
                            ${data.cols.map(col => `<th>${this.escapeHTML(col)}</th>`).join('')}
                        </tr>
                    </thead>
                    <tbody>
        `;

        data.rows.forEach(row => {
            tableHTML += `<tr>${Object.values(row).map(cell => `<td>${this.escapeHTML(cell)}</td>`).join('')}</tr>`;
        });

        tableHTML += `</tbody></table>`;
        resultsTable.innerHTML = tableHTML;
    },

    updatePerformanceChart(data) {
        const chartDiv = document.getElementById('performanceChart');

        if (data.performance_metrics) {
            const metrics = data.performance_metrics;
            const chartData = [{
                type: 'indicator',
                mode: 'gauge+number+delta',
                value: metrics.execution_time,
                title: {
                    text: 'Execution Time (ms)'
                },
                gauge: {
                    axis: {
                        range: [0, Math.max(metrics.execution_time * 2, 100)]
                    },
                    steps: [{
                        range: [0, 50],
                        color: 'lightgray'
                    }, {
                        range: [50, 100],
                        color: 'gray'
                    }]
                }
            }];

            Plotly.newPlot('performanceChart', chartData, {
                title: 'Query Performance',
                height: 300
            });
        }
    },

    async loadQueryHistory() {
        try {
            const response = await fetch(`${this.baseUrl}/api/history?limit=5`);
            const history = await response.json();
            this.displayQueryHistory(history);
        } catch (error) {
            document.getElementById('queryHistory').innerHTML = '<div class="error">Could not load history.</div>';
            console.error('Error loading history:', error);
        }
    },

    displayQueryHistory(history) {
        const historyDiv = document.getElementById('queryHistory');

        if (!history || history.length === 0) {
            historyDiv.innerHTML = '<div class="loading">No recent queries.</div>';
            return;
        }

        historyDiv.innerHTML = history.map(item => `
            <div class="history-item" onclick="dashboard.loadFromHistory('${item.question}')">
                <div class="history-question">${this.escapeHTML(item.question)}</div>
            </div>
        `).join('');
    },

    async loadSchemaInfo() {
        try {
            const response = await fetch(`${this.baseUrl}/api/schema`);
            const schema = await response.json();
            this.displaySchemaExplorer(schema);
        } catch (error) {
            document.getElementById('schemaExplorer').innerHTML = '<div class="error">Could not load schema.</div>';
            console.error('Error loading schema:', error);
        }
    },

    displaySchemaExplorer(schema) {
        const schemaDiv = document.getElementById('schemaExplorer');

        schemaDiv.innerHTML = (schema.tables || []).map(table => `
            <div class="schema-table">
                <h5>${table.name}</h5>
                <ul>
                    ${(table.columns || []).map(col => `
                        <li class="column-item">
                            <span class="column-name">${col.name}</span>
                            <span class="column-type">${col.type}</span>
                        </li>
                    `).join('')}
                </ul>
            </div>
        `).join('');
    },

    loadFromHistory(question) {
        document.getElementById('questionInput').value = question;
        this.executeQuery();
    },

    addToConversationHistory(question, response) {
        this.conversationHistory.push({
            question: question,
            sql: response.sql,
            timestamp: new Date().toISOString()
        });

        // Keep only last 10 conversations
        if (this.conversationHistory.length > 10) {
            this.conversationHistory.shift();
        }

        this.updateConversationUI();
    },

    updateConversationUI() {
        const conversationDiv = document.getElementById('conversationHistory');

        conversationDiv.innerHTML = this.conversationHistory.map((conv, index) => `
            <div class="conversation-turn">
                <div class="user-question">Q: ${this.escapeHTML(conv.question)}</div>
                <div class="ai-sql">SQL: <code>${this.escapeHTML(conv.sql)}</code></div>
            </div>
        `).join('');
    },

    highlightSQL(sql) {
        // Simple SQL highlighting
        const keywords = ['SELECT', 'FROM', 'WHERE', 'JOIN', 'LEFT', 'RIGHT', 'INNER', 'OUTER',
            'GROUP BY', 'ORDER BY', 'LIMIT', 'AND', 'OR', 'AS', 'COUNT', 'SUM', 'AVG'
        ];

        let highlighted = sql;
        keywords.forEach(keyword => {
            const regex = new RegExp(`\\b${keyword}\\b`, 'gi');
            highlighted = highlighted.replace(regex, `<span class="sql-keyword">${keyword}</span>`);
        });

        return highlighted;
    },

    showLoader(message) {
        document.getElementById('loader-text').innerText = message;
        document.getElementById('loader-overlay').style.display = 'flex';
    },

    hideLoader() {
        document.getElementById('loader-overlay').style.display = 'none';
    },

    showError(message) {
        this.showToast(message, 'error');
        document.getElementById('resultsTable').innerHTML = `<div class="error">Error: ${message}</div>`;
    },

    showToast(message, type = 'success') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerText = message;
        container.appendChild(toast);
        setTimeout(() => {
            container.removeChild(toast);
        }, 3000);
    },

    clearAll() {
        document.getElementById('questionInput').value = '';
        document.getElementById('sqlOutput').innerHTML = '';
        document.getElementById('explanationOutput').innerHTML = '';
        document.getElementById('resultsTable').innerHTML = '<div class="loading">Submit a query to see results...</div>';
        this.currentSql = "";
        this.showToast('Cleared!', 'success');
    },

    copyToClipboard(text) {
        navigator.clipboard.writeText(text).then(() => {
            this.showToast('SQL copied to clipboard!');
        });
    },

    updateStats() {
        // This is a placeholder. In a real app, you'd fetch this from an analytics endpoint.
        const totalQueries = parseInt(document.getElementById('totalQueries').innerText) + 1;
        document.getElementById('totalQueries').innerText = totalQueries;

        const avgTime = parseFloat(document.getElementById('avgResponseTime').innerText);
        document.getElementById('avgResponseTime').innerText = `${Math.floor(Math.random() * (300 - 50) + 50)}ms`;
    },

    escapeHTML(str) {
        if (str === null || str === undefined) return '';
        return str.toString()
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#039;');
    },

    getSchemaHint() {
        // Get selected tables from schema explorer
        const selectedTables = Array.from(document.querySelectorAll('.schema-table.selected'))
            .map(table => table.querySelector('h5').textContent);
        return selectedTables.join(',');
    }
};

// Initialize dashboard when page loads
document.addEventListener('DOMContentLoaded', () => {
    dashboard.init();
});