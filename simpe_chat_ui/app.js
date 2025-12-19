// ================================================================
// CONFIG
// ================================================================
const BASE_URL = "http://localhost:8000";

let currentUser = null;
let currentConversationId = null;
let currentArtifact = null;

// DOM elements
const loginScreen = document.getElementById("login-screen");
const chatScreen = document.getElementById("chat-screen");

const loginBtn = document.getElementById("login-btn");
const loginError = document.getElementById("login-error");
const logoutBtn = document.getElementById("logout-btn");
const newChatBtn = document.getElementById("new-chat-btn");

const convList = document.getElementById("conversation-list");
const messagesDiv = document.getElementById("messages");

const sendBtn = document.getElementById("send-btn");
const messageInput = document.getElementById("message-input");

const usernameDisplay = document.getElementById("username-display");
const userAvatar = document.getElementById("user-avatar");

const chatArea = document.getElementById("chat-area");
const artifactPanel = document.getElementById("artifact-panel");
const artifactTitle = document.getElementById("artifact-title");
const artifactContent = document.getElementById("artifact-content");
const copyArtifactBtn = document.getElementById("copy-artifact-btn");
const closeArtifactBtn = document.getElementById("close-artifact-btn");


// ================================================================
// INIT APP
// ================================================================
window.onload = () => {
    console.log("App initialized");
    
    const storedUser = sessionStorage.getItem("user_id");
    console.log("Stored user:", storedUser);

    if (storedUser) {
        currentUser = storedUser;
        updateUserDisplay(currentUser);
        console.log("Auto-logging in with stored user");
        showChatUI();
        loadConversations();
    } else {
        console.log("No stored user, showing login screen");
    }
};


// ================================================================
// LOGIN
// ================================================================
loginBtn.onclick = async () => {
    const username = document.getElementById("login-username").value.trim();
    const password = document.getElementById("login-password").value.trim();

    loginError.innerText = "";

    if (!username || !password) {
        loginError.innerText = "Please enter username and password.";
        return;
    }

    loginBtn.disabled = true;
    loginBtn.innerText = "Logging in...";

    try {
        console.log("Attempting login to:", `${BASE_URL}/login`);
        
        const res = await fetch(`${BASE_URL}/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });

        console.log("Response status:", res.status);
        const data = await res.json();
        console.log("Response data:", data);

        if (!res.ok) {
            loginError.innerText = data.detail || "Invalid login details.";
            return;
        }

        currentUser = data.user_id;
        sessionStorage.setItem("user_id", currentUser);

        updateUserDisplay(currentUser);

        console.log("Login successful, user:", currentUser);
        showChatUI();
        loadConversations();

    } catch (err) {
        console.error("Login error:", err);
        loginError.innerText = "Cannot connect to server. Is it running on port 8000?";
    } finally {
        loginBtn.disabled = false;
        loginBtn.innerText = "Login";
    }
};

document.getElementById("login-username").addEventListener("keydown", e => {
    if (e.key === "Enter") {
        e.preventDefault();
        loginBtn.click();
    }
});

document.getElementById("login-password").addEventListener("keydown", e => {
    if (e.key === "Enter") {
        e.preventDefault();
        loginBtn.click();
    }
});


// ================================================================
// UI HELPERS
// ================================================================
function updateUserDisplay(username) {
    usernameDisplay.innerText = username.charAt(0).toUpperCase() + username.slice(1);
    userAvatar.innerText = username.charAt(0).toUpperCase();
}

function showChatUI() {
    console.log("Switching to chat UI...");
    loginScreen.style.display = "none";
    chatScreen.style.display = "flex";
    chatScreen.classList.remove("hidden");
    console.log("Chat UI displayed");
}

function clearChatWindow() {
    messagesDiv.innerHTML = '<div class="empty-state"><h3>👋 Welcome!</h3><p>Start a conversation by typing a message below</p></div>';
}

// ================================================================
// LOGOUT
// ================================================================
logoutBtn.onclick = () => {
    if (confirm("Are you sure you want to logout?")) {
        sessionStorage.removeItem("user_id");
        currentUser = null;
        currentConversationId = null;
        
        chatScreen.style.display = "none";
        chatScreen.classList.add("hidden");
        loginScreen.style.display = "flex";
        
        document.getElementById("login-username").value = "";
        document.getElementById("login-password").value = "";
        loginError.innerText = "";
        
        console.log("Logged out successfully");
    }
};


// ================================================================
// LOAD CONVERSATIONS
// ================================================================
async function loadConversations() {
    console.log("Loading conversations for user:", currentUser);
    convList.innerHTML = "<li class='loading'>Loading...</li>";

    try {
        const url = `${BASE_URL}/conversations/${currentUser}`;
        console.log("Fetching from:", url);
        
        const res = await fetch(url);
        console.log("Conversations response status:", res.status);
        
        const data = await res.json();
        console.log("Conversations data:", data);

        convList.innerHTML = "";

        if (!data.conversations || data.conversations.length === 0) {
            convList.innerHTML = "<li class='empty'>No conversations yet</li>";
            return;
        }

        data.conversations.forEach(conv => {
            const li = document.createElement("li");
            li.className = (conv.conversation_id === currentConversationId)
                ? "active"
                : "";

            const span = document.createElement("span");
            span.innerText = conv.title || "New Conversation";
            span.onclick = () => openConversation(conv.conversation_id);

            const deleteBtn = document.createElement("button");
            deleteBtn.className = "delete-btn";
            deleteBtn.innerText = "✕";
            deleteBtn.onclick = (e) => deleteConversation(conv.conversation_id, e);

            li.appendChild(span);
            li.appendChild(deleteBtn);
            convList.appendChild(li);
        });

        console.log(`Loaded ${data.conversations.length} conversations`);

    } catch (err) {
        console.error("Failed to load conversations:", err);
        convList.innerHTML = "<li class='error'>Failed to load</li>";
    }
}


// ================================================================
// OPEN A CONVERSATION (show history)
// ================================================================
async function openConversation(conversationId) {
    currentConversationId = conversationId;
    messagesDiv.innerHTML = "";

    loadConversations();

    try {
        const res = await fetch(`${BASE_URL}/history/${conversationId}?limit=100`);
        const data = await res.json();

        messagesDiv.innerHTML = "";

        if (data.messages && data.messages.length > 0) {
            data.messages.forEach(msg => {
                addMessageToUI(msg.role, msg.content);
            });
        }

        messagesDiv.scrollTop = messagesDiv.scrollHeight;
        messageInput.focus();

    } catch (err) {
        console.error("Failed to load history:", err);
    }
}


// ================================================================
// NEW CHAT BUTTON
// ================================================================
newChatBtn.onclick = () => {
    console.log("Starting new chat...");
    currentConversationId = null;
    clearChatWindow();
    closeArtifact();
    loadConversations();
    messageInput.focus();
    console.log("Ready for new chat. Conversation will be created on first message.");
};


// ================================================================
// SEND MESSAGE
// ================================================================
sendBtn.onclick = sendMessage;
messageInput.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

async function sendMessage() {
    const text = messageInput.value.trim();
    if (!text) return;

    messageInput.value = "";
    sendBtn.disabled = true;

    const emptyState = messagesDiv.querySelector('.empty-state');
    if (emptyState) emptyState.remove();

    // Create conversation if needed
    if (!currentConversationId) {
        console.log("No active conversation, creating new one...");
        
        try {
            const res = await fetch(`${BASE_URL}/conversations`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    user_id: currentUser,
                    title: text.substring(0, 50) + (text.length > 50 ? "..." : "")
                })
            });

            const data = await res.json();
            currentConversationId = data.conversation_id;
            console.log("Created conversation:", currentConversationId);

        } catch (err) {
            console.error("Failed to create conversation:", err);
            alert("Failed to create conversation. Please try again.");
            sendBtn.disabled = false;
            messageInput.value = text;
            return;
        }
    }

    addMessageToUI("user", text);

    try {
        console.log("Sending message to:", `${BASE_URL}/message`);
        
        const res = await fetch(`${BASE_URL}/message`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                conversation_id: currentConversationId,
                message: text
            })
        });

        const data = await res.json();
        console.log("Message response:", data);

        if (!res.ok) {
            throw new Error(data.detail || "Failed to send message");
        }

        let assistantText = data.assistant_message || "No response";
        
        // Check if response contains artifact markers
        const artifact = parseArtifact(assistantText);
        
        if (artifact) {
            // Show artifact in panel
            openArtifact(artifact);
            // Remove artifact code from message
            assistantText = assistantText.replace(artifact.fullMatch, '').trim();
        }
        
        addMessageToUI("assistant", assistantText, artifact);
        loadConversations();

    } catch (err) {
        console.error("Message send error:", err);
        addMessageToUI("error", "Failed to send message. Check console for details.");
    } finally {
        sendBtn.disabled = false;
        messageInput.focus();
    }
}

function addMessageToUI(role, content, artifact = null) {
    const div = document.createElement("div");
    
    if (role === "error") {
        div.className = "msg error-msg";
        div.innerText = content;
    } else if (role === "user") {
        div.className = "msg user-msg";
        div.innerText = content;
    } else {
        div.className = "msg bot-msg";
        
        // Format message with basic markdown
        let formatted = content
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/`(.*?)`/g, '<code>$1</code>')
            .replace(/\n\n/g, '</p><p>')
            .replace(/\n/g, '<br>');
        
        div.innerHTML = '<p>' + formatted + '</p>';
        
        // Add artifact button if present
        if (artifact) {
            const artifactBtn = document.createElement("button");
            artifactBtn.className = "artifact-trigger";
            artifactBtn.innerHTML = `📄 View ${artifact.type}`;
            artifactBtn.onclick = () => openArtifact(artifact);
            div.appendChild(artifactBtn);
        }
    }
    
    messagesDiv.appendChild(div);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}


// ================================================================
// ARTIFACT PARSING & DISPLAY
// ================================================================
function parseArtifact(text) {
    // Look for artifact markers like:
    // ```html, ```javascript, ```python, etc.
    const codeBlockRegex = /```(\w+)\n([\s\S]*?)```/;
    const match = text.match(codeBlockRegex);
    
    if (match) {
        return {
            type: match[1],
            code: match[2].trim(),
            fullMatch: match[0]
        };
    }
    
    return null;
}

function openArtifact(artifact) {
    currentArtifact = artifact;
    
    chatArea.classList.add('split-view');
    artifactPanel.classList.add('open');
    
    artifactTitle.innerText = `${artifact.type.toUpperCase()} Artifact`;
    
    // Clear previous content
    artifactContent.innerHTML = '';
    
    if (artifact.type === 'html') {
        // Render HTML in iframe
        const iframe = document.createElement('iframe');
        iframe.className = 'artifact-preview';
        iframe.srcdoc = artifact.code;
        artifactContent.appendChild(iframe);
    } else {
        // Show code
        const pre = document.createElement('pre');
        pre.className = 'artifact-code';
        pre.textContent = artifact.code;
        artifactContent.appendChild(pre);
    }
}

function closeArtifact() {
    chatArea.classList.remove('split-view');
    artifactPanel.classList.remove('open');
    currentArtifact = null;
}

closeArtifactBtn.onclick = closeArtifact;

copyArtifactBtn.onclick = () => {
    if (currentArtifact) {
        navigator.clipboard.writeText(currentArtifact.code).then(() => {
            copyArtifactBtn.innerText = '✓ Copied!';
            setTimeout(() => {
                copyArtifactBtn.innerText = 'Copy';
            }, 2000);
        });
    }
};


// ================================================================
// DELETE CONVERSATION
// ================================================================
async function deleteConversation(conversationId, event) {
    event.stopPropagation();

    if (!confirm("Delete this conversation?")) return;

    try {
        const res = await fetch(`${BASE_URL}/conversations/${conversationId}`, {
            method: "DELETE",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                user_id: currentUser
            })
        });

        if (!res.ok) {
            throw new Error("Delete failed");
        }

        if (conversationId === currentConversationId) {
            currentConversationId = null;
            clearChatWindow();
            closeArtifact();
        }

        loadConversations();

    } catch (err) {
        console.error("Failed to delete conversation:", err);
        alert("Failed to delete conversation.");
    }
}