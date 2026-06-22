// WorkplaceSim Frontend Logic

// State management
let activeScenario = null;
let currentSessionId = 'session_' + Math.floor(Math.random() * 1000000);
let activeSystemData = null;
let activeChannel = 'coordinator';
let messagesByChannel = {
    'coordinator': []
};

// DOM Elements
const scenarioSelector = document.getElementById('scenario-selector');
const activeScenarioName = document.getElementById('active-scenario-name');
const btnReset = document.getElementById('btn-reset');
const connectionStatus = document.getElementById('connection-status');

// Brief Sidebar
const roleTitle = document.getElementById('role-title');
const companyName = document.getElementById('company-name');
const briefText = document.getElementById('brief-text');
const castList = document.getElementById('cast-list');

// Chat DOM
const chatMessages = document.getElementById('chat-messages');
const chatForm = document.getElementById('chat-form');
const chatInput = document.getElementById('chat-input');
const btnSend = document.getElementById('btn-send');
const chatSuggestions = document.getElementById('chat-suggestions');
const currentChatName = document.getElementById('current-chat-name');
const currentChatStatus = document.getElementById('current-chat-status');
const currentChatAvatar = document.getElementById('current-chat-avatar');
const typingIndicator = document.getElementById('typing-indicator');

// Tabs
const tabButtons = document.querySelectorAll('.tab-btn');
const tabPanes = document.querySelectorAll('.tab-pane');

// Wiki Tab
const wikiSearch = document.getElementById('wiki-search');
const wikiList = document.getElementById('wiki-list');
const wikiViewer = document.getElementById('wiki-viewer');

// Tickets Tab
const ticketSearch = document.getElementById('ticket-search');
const ticketsList = document.getElementById('tickets-list');
const ticketViewer = document.getElementById('ticket-viewer');

// Repo Tab
const repoTree = document.getElementById('repo-tree');
const repoFileName = document.getElementById('repo-file-name');
const repoFileContent = document.getElementById('repo-file-content').querySelector('code');

// Calendar Tab
const calendarList = document.getElementById('calendar-list');

// Submit Spec Tab
const specText = document.getElementById('spec-text');
const btnSubmitSpec = document.getElementById('btn-submit-spec');
const specResults = document.getElementById('spec-results');
const specSubmissionArea = document.querySelector('.spec-submission-area');
const btnBackToSpec = document.getElementById('btn-back-to-spec');
const evaluationScore = document.getElementById('evaluation-score');
const evaluationGrade = document.getElementById('evaluation-grade');
const rubricsBreakdown = document.getElementById('rubrics-breakdown');
const evaluationFeedback = document.getElementById('evaluation-feedback');

// Init application
document.addEventListener('DOMContentLoaded', () => {
    setupTabListeners();
    fetchScenarios();
    setupChatFormListener();
    setupResetListener();
    setupSpecSubmissionListener();
    setupSearchListeners();
});

// Setup tab listeners
function setupTabListeners() {
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.getAttribute('data-tab');
            
            // Toggle active buttons
            tabButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            // Toggle active panes
            tabPanes.forEach(pane => {
                pane.classList.remove('active');
                if (pane.id === `tab-${tabName}`) {
                    pane.classList.add('active');
                }
            });
        });
    });
}

// Fetch available scenarios
async function fetchScenarios() {
    try {
        const response = await fetch('/api/scenarios');
        const scenarios = await response.json();
        
        scenarioSelector.innerHTML = '<option value="" disabled selected>Select Scenario...</option>';
        scenarios.forEach(scen => {
            const opt = document.createElement('option');
            opt.value = scen.id;
            opt.textContent = `${scen.role} (${scen.company})`;
            scenarioSelector.appendChild(opt);
        });

        // Add change listener to selector
        scenarioSelector.addEventListener('change', (e) => {
            selectScenario(e.target.value);
        });

        // Load active scenario details
        fetchActiveScenario();
    } catch (err) {
        console.error('Error fetching scenarios:', err);
        showSystemMessage('System Error: Unable to contact backend scenarios API.', true);
    }
}

// // Fetch active scenario details
async function fetchActiveScenario() {
    try {
        const response = await fetch('/api/active-scenario');
        if (response.ok) {
            const data = await response.json();
            activeScenario = data;
            
            // Update Header/Sidebar details
            activeScenarioName.textContent = `${data.role} @ ${data.company}`;
            roleTitle.textContent = data.role;
            companyName.textContent = data.company;
            briefText.textContent = data.project_brief;
            
            // Sync scenario dropdown selection
            scenarioSelector.value = data.id;

            // Reset channel state
            activeChannel = 'coordinator';
            messagesByChannel = {
                'coordinator': []
            };
            data.cast.forEach(member => {
                messagesByChannel[member.id] = [];
            });

            // Load cast members
            renderCastList(data.cast);

            // Fetch company systems details (wiki, tickets, repo, calendar)
            fetchCompanySystems();
            
            // Clean chat and render welcome greeting
            resetChatDisplay();
            renderWelcomeMessage(data);
        }
    } catch (err) {
        console.error('Error fetching active scenario:', err);
    }
}

// Select/Switch scenario pack
async function selectScenario(scenarioId) {
    try {
        setLoadingState(true);
        const response = await fetch('/api/select-scenario', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ scenario_id: scenarioId })
        });
        
        if (response.ok) {
            currentSessionId = 'session_' + Math.floor(Math.random() * 1000000);
            await fetchActiveScenario();
        } else {
            showSystemMessage('Failed to load selected scenario pack.', true);
        }
    } catch (err) {
        console.error('Error switching scenario:', err);
        showSystemMessage('Error communicating scenario change to server.', true);
    } finally {
        setLoadingState(false);
    }
}

// Fetch company system mock data from active scenario pack
async function fetchCompanySystems() {
    try {
        const response = await fetch('/api/company-systems');
        if (response.ok) {
            const data = await response.json();
            activeSystemData = data;
            
            renderWiki(data.wiki_pages);
            renderTickets(data.tickets);
            renderRepo(data.repo_files);
            renderCalendar(data.calendar);
        }
    } catch (err) {
        console.error('Error loading company systems:', err);
    }
}

// Switch chat channel in the UI
function switchChannel(channelId) {
    if (activeChannel === channelId) return;
    
    activeChannel = channelId;
    
    // Toggle active classes in cast sidebar list
    document.querySelectorAll('.cast-item').forEach(item => {
        if (item.getAttribute('data-id') === channelId) {
            item.classList.add('active');
        } else {
            item.classList.remove('active');
        }
    });

    // Update Chat Panel Header
    if (channelId === 'coordinator') {
        currentChatName.textContent = 'Coordinator';
        currentChatStatus.textContent = 'Active Router';
        currentChatAvatar.textContent = '💬';
    } else {
        const member = activeScenario.cast.find(c => c.id === channelId);
        if (member) {
            currentChatName.textContent = member.name;
            currentChatStatus.textContent = member.title;
            currentChatAvatar.textContent = '👤';
        }
    }

    // Render historical messages for this channel
    renderChatFeed();
    
    // Render context-specific suggestion chips
    if (activeScenario) {
        if (channelId === 'coordinator') {
            renderSuggestions(activeScenario.cast);
        } else {
            renderSuggestions([]); // No direct chips needed inside DMs
        }
    }
}

// Render the entire chat list for the active channel
function renderChatFeed() {
    chatMessages.innerHTML = '';
    const list = messagesByChannel[activeChannel] || [];
    
    list.forEach((msg, idx) => {
        const isLast = (idx === list.length - 1);
        const isStreaming = isLast && btnSend.disabled && msg.typeClass.includes('agent');
        
        const div = document.createElement('div');
        div.className = `message message-${msg.typeClass}`;
        
        const metaId = isStreaming ? 'id="streaming-meta"' : '';
        const contentId = isStreaming ? 'id="streaming-content"' : '';
        
        div.innerHTML = `
            <div class="message-meta" ${metaId}>${msg.sender}</div>
            <div class="message-bubble" ${contentId}>${formatMarkdown(msg.text || '')}</div>
        `;
        chatMessages.appendChild(div);
    });
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Render Stakeholder Cast List in Sidebar as DM Channels
function renderCastList(cast) {
    castList.innerHTML = '';
    
    // Add Coordinator as default active participant
    const coordDiv = document.createElement('div');
    coordDiv.className = 'cast-item active';
    coordDiv.setAttribute('data-id', 'coordinator');
    coordDiv.innerHTML = `
        <div class="cast-info">
            <span class="cast-name">Coordinator</span>
            <span class="cast-title-sub">Conversation Router</span>
        </div>
    `;
    castList.appendChild(coordDiv);

    cast.forEach(member => {
        const item = document.createElement('div');
        item.className = 'cast-item';
        item.setAttribute('data-id', member.id);
        item.innerHTML = `
            <div class="cast-info">
                <span class="cast-name">${member.name}</span>
                <span class="cast-title-sub">${member.title}</span>
            </div>
        `;
        castList.appendChild(item);
    });

    // Add click listeners to cast items to switch channels
    document.querySelectorAll('.cast-item').forEach(item => {
        item.addEventListener('click', () => {
            switchChannel(item.getAttribute('data-id'));
        });
    });
}

// Render Welcome message from Coordinator
function renderWelcomeMessage(scenario) {
    const message = `Welcome to the team! We are launching a project at **${scenario.company}**. As our new **${scenario.role}**, your task is to gather requirements from the key stakeholders, cross-verify specs in our internal databases, and submit the final requirements document.

Please speak with:
${scenario.cast.map(c => `- **${c.name}** (${c.title})`).join('\n')}

How can I help you get started?`;

    appendMessage('Coordinator', message, 'agent', 'coordinator');
    renderSuggestions(scenario.cast);
}

// Render suggestions chips
function renderSuggestions(cast) {
    chatSuggestions.innerHTML = '';
    
    cast.forEach(member => {
        const chip = document.createElement('div');
        chip.className = 'suggestion-chip';
        chip.textContent = `Talk to ${member.name.split(' ')[0]} (${member.title})`;
        chip.addEventListener('click', () => {
            switchChannel(member.id);
        });
        chatSuggestions.appendChild(chip);
    });
}

// Reset Chat Session Display
function resetChatDisplay() {
    Object.keys(messagesByChannel).forEach(k => {
        messagesByChannel[k] = [];
    });
    renderChatFeed();
}

// Setup chat form submission
function setupChatFormListener() {
    chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const msg = chatInput.value.trim();
        if (!msg) return;
        
        chatInput.value = '';
        sendMessageToAgent(msg);
    });
}

// Send message to the Agent (SSE streaming)
async function sendMessageToAgent(messageText) {
    const originChannel = activeChannel;
    
    // Append user message to active chat channel history
    appendMessage('You', messageText, 'user', originChannel);
    
    // Show typing state
    typingIndicator.style.display = 'flex';
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    // Disable inputs during processing
    btnSend.disabled = true;
    chatInput.disabled = true;

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: messageText,
                session_id: currentSessionId,
                recipient: originChannel
            })
        });

        if (!response.ok) {
            throw new Error('Server returned an error');
        }

        // Hide typing indicator
        typingIndicator.style.display = 'none';

        // Streaming reader
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let streamingMessage = null;

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            const chunk = decoder.decode(value);
            const lines = chunk.split('\n');
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const dataStr = line.substring(6).trim();
                    try {
                        const eventObj = JSON.parse(dataStr);
                        const targetChannel = eventObj.author_id || 'coordinator';
                        
                        if (eventObj.text) {
                            if (!streamingMessage) {
                                streamingMessage = { sender: eventObj.author, text: '', typeClass: 'agent' };
                                messagesByChannel[targetChannel].push(streamingMessage);
                                
                                // Auto-switch to responding channel if different
                                if (targetChannel !== activeChannel) {
                                    switchChannel(targetChannel);
                                } else {
                                    renderChatFeed();
                                }
                            } else if (targetChannel !== activeChannel) {
                                switchChannel(targetChannel);
                            }
                            
                            streamingMessage.text += eventObj.text;
                            
                            // Live update DOM if viewing the targeted channel
                            if (targetChannel === activeChannel) {
                                const streamingContent = document.getElementById('streaming-content');
                                if (streamingContent) {
                                    streamingContent.innerHTML = formatMarkdown(streamingMessage.text);
                                    chatMessages.scrollTop = chatMessages.scrollHeight;
                                }
                            }
                        }
                    } catch (e) {
                        // Not JSON or parsing error, fallback raw logging
                    }
                }
            }
        }

    } catch (err) {
        console.error('Error sending message:', err);
        typingIndicator.style.display = 'none';
        appendMessage('System', 'Failed to communicate with the simulation agent.', 'agent error', originChannel);
    } finally {
        btnSend.disabled = false;
        chatInput.disabled = false;
        
        // Finalize streaming state
        renderChatFeed();
        
        chatInput.focus();
    }
}

// Update Active Chat Header Roster Information
function updateActiveChatHeader(authorName) {
    // Deprecated: Handled directly in switchChannel
}

// Setup Reset button
function setupResetListener() {
    btnReset.addEventListener('click', async () => {
        if (confirm('Are you sure you want to reset the current simulation conversation? Your draft specification will be kept.')) {
            try {
                const response = await fetch('/api/reset', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ session_id: currentSessionId })
                });
                if (response.ok) {
                    currentSessionId = 'session_' + Math.floor(Math.random() * 1000000);
                    resetChatDisplay();
                    if (activeScenario) {
                        renderWelcomeMessage(activeScenario);
                    }
                }
            } catch (err) {
                console.error('Error resetting session:', err);
            }
        }
    });
}

// Setup Spec Submission
function setupSpecSubmissionListener() {
    btnSubmitSpec.addEventListener('click', async () => {
        const spec = specText.value.trim();
        if (!spec) {
            alert('Please write or paste your requirements specification first.');
            return;
        }

        btnSubmitSpec.disabled = true;
        btnSubmitSpec.textContent = 'Evaluating Specification...';

        try {
            const response = await fetch('/api/submit-spec', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    session_id: currentSessionId,
                    spec_content: spec
                })
            });

            if (response.ok) {
                const result = await response.json();
                renderEvaluationResults(result);
            } else {
                alert('Evaluation API returned an error.');
            }
        } catch (err) {
            console.error('Error submitting spec:', err);
            alert('Failed to connect to the evaluation engine.');
        } finally {
            btnSubmitSpec.disabled = false;
            btnSubmitSpec.textContent = 'Submit Specification for Grading';
        }
    });

    btnBackToSpec.addEventListener('click', () => {
        specResults.style.display = 'none';
        specSubmissionArea.style.display = 'flex';
    });
}

// Render Coach Spec Evaluation Results
function renderEvaluationResults(report) {
    specSubmissionArea.style.display = 'none';
    specResults.style.display = 'flex';

    // Set overall score
    const score = report.score || 0;
    evaluationScore.textContent = score;
    
    // Assign Grade letter based on score thresholds
    let grade = 'F';
    if (score >= 90) grade = 'A';
    else if (score >= 80) grade = 'B';
    else if (score >= 70) grade = 'C';
    else if (score >= 50) grade = 'D';
    
    evaluationGrade.textContent = grade;
    evaluationGrade.className = `score-grade grade-${grade}`;

    // Rubric items breakdown progress bars
    rubricsBreakdown.innerHTML = '';
    const rubrics = report.rubric_breakdown || {};
    
    // Standard rubric items to represent in progress bars
    const labels = {
        'surfaced_hidden_constraints': 'Surfaced Hidden Constraints',
        'caught_contradictions': 'Resolved Stakeholder Contradictions',
        'asked_the_right_person': 'Correct Deferral Routing',
        'avoided_scoping_issues': 'Adherence to Scope Constraints'
    };

    Object.keys(labels).forEach(key => {
        const value = rubrics[key] !== undefined ? rubrics[key] : 0;
        const pct = Math.round(value * 100);
        
        const row = document.createElement('div');
        row.className = 'rubric-row';
        row.innerHTML = `
            <div class="rubric-info">
                <span class="rubric-label">${labels[key]}</span>
                <span class="rubric-val">${pct}%</span>
            </div>
            <div class="rubric-progress">
                <div class="rubric-bar" data-width="${pct}%"></div>
            </div>
        `;
        rubricsBreakdown.appendChild(row);
    });

    // Populate feedback text area
    evaluationFeedback.innerHTML = formatMarkdown(report.feedback || 'No comments provided.');

    // Transition progress bars dynamically after DOM is ready
    setTimeout(() => {
        document.querySelectorAll('.rubric-bar').forEach(bar => {
            bar.style.width = bar.getAttribute('data-width');
        });
    }, 100);

    // Also append the submission evaluation report to the main chat space
    appendMessage('Coach', `### Evaluation Complete!\nScore: **${score}/100** (Grade: **${grade}**)\n\nReview the detailed breakdown in the **Submit Spec** tab!`, 'agent coach');
}

// Search & Filter listeners
function setupSearchListeners() {
    wikiSearch.addEventListener('input', (e) => {
        const q = e.target.value.toLowerCase();
        document.querySelectorAll('.wiki-item').forEach(item => {
            const match = item.textContent.toLowerCase().includes(q);
            item.style.display = match ? 'block' : 'none';
        });
    });

    ticketSearch.addEventListener('input', (e) => {
        const q = e.target.value.toLowerCase();
        document.querySelectorAll('.ticket-item').forEach(item => {
            const match = item.textContent.toLowerCase().includes(q);
            item.style.display = match ? 'block' : 'none';
        });
    });
}

// Render Wiki tab elements
function renderWiki(wikiPages) {
    wikiList.innerHTML = '';
    wikiViewer.innerHTML = '<div class="empty-state">Select a wiki article to view</div>';
    
    if (!wikiPages || wikiPages.length === 0) {
        wikiList.innerHTML = '<div class="empty-state">No wiki pages</div>';
        return;
    }

    wikiPages.forEach((page, idx) => {
        const div = document.createElement('div');
        div.className = 'wiki-item';
        div.textContent = page.title;
        div.addEventListener('click', () => {
            document.querySelectorAll('.wiki-item').forEach(el => el.classList.remove('active'));
            div.classList.add('active');
            
            wikiViewer.innerHTML = `
                <div class="wiki-article">
                    <h3>${page.title} (ID: ${page.id})</h3>
                    <div class="wiki-body">${formatMarkdown(page.content)}</div>
                </div>
            `;
        });
        wikiList.appendChild(div);
    });
}

// Render Ticket elements
function renderTickets(tickets) {
    ticketsList.innerHTML = '';
    ticketViewer.innerHTML = '<div class="empty-state">Select a ticket to view details</div>';
    
    if (!tickets || tickets.length === 0) {
        ticketsList.innerHTML = '<div class="empty-state">No tickets</div>';
        return;
    }

    tickets.forEach(ticket => {
        const div = document.createElement('div');
        div.className = 'ticket-item';
        div.textContent = `[${ticket.id}] ${ticket.title}`;
        div.addEventListener('click', () => {
            document.querySelectorAll('.ticket-item').forEach(el => el.classList.remove('active'));
            div.classList.add('active');
            
            const statusClass = getStatusClass(ticket.status);
            ticketViewer.innerHTML = `
                <div class="ticket-detail">
                    <h3>[${ticket.id}] ${ticket.title}</h3>
                    <span class="ticket-meta-badge ${statusClass}">${ticket.status}</span>
                    <div class="ticket-body">${formatMarkdown(ticket.description)}</div>
                </div>
            `;
        });
        ticketsList.appendChild(div);
    });
}

// Helper badge styles for tickets
function getStatusClass(status) {
    const s = status.toLowerCase();
    if (s.includes('open') || s.includes('to do')) return 'badge-open';
    if (s.includes('progress') || s.includes('active')) return 'badge-in-progress';
    return 'badge-resolved';
}

// Render mock repo files tree
function renderRepo(repoFiles) {
    repoTree.innerHTML = '';
    repoFileName.textContent = 'No file open';
    repoFileContent.textContent = 'Select a file from the repository to inspect its content';
    
    if (!repoFiles || repoFiles.length === 0) {
        repoTree.innerHTML = '<div class="empty-state">Empty repository</div>';
        return;
    }

    repoFiles.forEach(file => {
        const div = document.createElement('div');
        div.className = 'repo-item';
        div.textContent = file.path;
        div.addEventListener('click', () => {
            document.querySelectorAll('.repo-item').forEach(el => el.classList.remove('active'));
            div.classList.add('active');
            
            repoFileName.textContent = file.path;
            repoFileContent.textContent = file.content;
        });
        repoTree.appendChild(div);
    });
}

// Render Calendar events list
function renderCalendar(calendar) {
    calendarList.innerHTML = '';
    
    if (!calendar || calendar.length === 0) {
        calendarList.innerHTML = '<div class="empty-state">No calendar events</div>';
        return;
    }

    calendar.forEach(event => {
        const card = document.createElement('div');
        card.className = 'calendar-card';
        card.innerHTML = `
            <div class="calendar-card-header">
                <span class="calendar-title">${event.title}</span>
                <span class="calendar-date">${event.date}</span>
            </div>
            <div class="calendar-desc">${formatMarkdown(event.description)}</div>
        `;
        calendarList.appendChild(card);
    });
}

// Helper: Append a message to a specific channel's history
function appendMessage(sender, text, typeClass, channelId = activeChannel) {
    if (!messagesByChannel[channelId]) {
        messagesByChannel[channelId] = [];
    }
    messagesByChannel[channelId].push({ sender, text, typeClass });
    if (channelId === activeChannel) {
        renderChatFeed();
    }
}

// Helper: UI loading state overlay
function setLoadingState(isLoading) {
    if (isLoading) {
        connectionStatus.textContent = 'Loading...';
        connectionStatus.className = 'badge';
        document.querySelector('.pulse-dot').className = 'pulse-dot status-orange';
    } else {
        connectionStatus.textContent = 'Connected';
        connectionStatus.className = 'badge';
        document.querySelector('.pulse-dot').className = 'pulse-dot status-green';
    }
}

// Helper: Basic Markdown Parser for chat text formatting
function formatMarkdown(text) {
    if (!text) return '';
    return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        // Bold
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        // Code Block
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        // Newlines
        .replace(/\n/g, '<br>');
}

// Helper: UI System feedback logger
function showSystemMessage(text, isError = false) {
    appendMessage('System', text, `agent ${isError ? 'error' : ''}`);
}
