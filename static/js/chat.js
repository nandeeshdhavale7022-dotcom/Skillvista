document.addEventListener("DOMContentLoaded", () => {
    const root = document.getElementById("svChatRoot");
    if (!root) {
        return;
    }

    const trigger = document.getElementById("svChatTrigger");
    const panel = document.getElementById("svChatPanel");
    const closeBtn = document.getElementById("svChatClose");
    const clearBtn = document.getElementById("svChatClear");
    const messagesEl = document.getElementById("svChatMessages");
    const suggestionsEl = document.getElementById("svChatSuggestions");
    const modeEl = document.getElementById("svChatMode");
    const form = document.getElementById("svChatForm");
    const input = document.getElementById("svChatInput");
    const sendBtn = document.getElementById("svChatSend");
    const csrfInput = document.getElementById("svChatCsrf");

    const chatUrl = root.dataset.chatUrl;
    const isAuthenticated = root.dataset.authenticated === "true";
    const userKey = root.dataset.userKey || "guest";
    const storageKey = `sv_chat_history_${userKey}`;

    const initialSuggestions = isAuthenticated
        ? [
              "What skills am I missing?",
              "Review my resume quality",
              "What should I study next?",
              "Which roles fit me best?",
          ]
        : [
              "How does readiness scoring work?",
              "What job roles are supported?",
              "What resume formats work best?",
          ];

    const initialMessage = isAuthenticated
        ? "Ask about your uploaded resume, missing skills for a target role, career recommendations, or learning milestones."
        : "Ask how SkillVista scores resumes against job roles, which formats work best, or explore any role in the catalog.";

    let conversation = [];

    const saveHistory = () => {
        try {
            window.sessionStorage.setItem(storageKey, JSON.stringify(conversation.slice(-16)));
        } catch (err) {
            // Ignore storage quota errors
        }
    };

    const loadHistory = () => {
        try {
            const raw = window.sessionStorage.getItem(storageKey);
            if (!raw) {
                return [];
            }
            const parsed = JSON.parse(raw);
            return Array.isArray(parsed) ? parsed : [];
        } catch (err) {
            return [];
        }
    };

    const buildFormattedContent = (text) => {
        const container = document.createElement("div");
        container.className = "sv-msg-lines";
        const lines = String(text || "").split(/\r?\n/);
        let listEl = null;

        lines.forEach((line) => {
            const trimmed = line.trim();
            if (!trimmed) {
                listEl = null;
                return;
            }
            if (trimmed.startsWith("- ")) {
                if (!listEl) {
                    listEl = document.createElement("ul");
                    listEl.className = "sv-msg-list";
                    container.appendChild(listEl);
                }
                const li = document.createElement("li");
                li.textContent = trimmed.slice(2);
                listEl.appendChild(li);
            } else {
                listEl = null;
                const p = document.createElement("p");
                p.textContent = trimmed;
                container.appendChild(p);
            }
        });

        return container;
    };

    const appendMessageNode = (role, content, links = []) => {
        if (!messagesEl) {
            return null;
        }
        const bubble = document.createElement("article");
        if (role === "user") {
            bubble.className = "sv-msg sv-msg-user";
            bubble.textContent = content;
        } else if (role === "error") {
            bubble.className = "sv-msg sv-msg-error";
            bubble.textContent = content;
        } else {
            bubble.className = "sv-msg sv-msg-assistant";
            bubble.appendChild(buildFormattedContent(content));
            if (Array.isArray(links) && links.length > 0) {
                const linksRow = document.createElement("div");
                linksRow.className = "sv-msg-links";
                links.forEach((item) => {
                    if (!item?.href || !item?.label) {
                        return;
                    }
                    const a = document.createElement("a");
                    a.className = "sv-msg-link";
                    a.href = item.href;
                    a.textContent = item.label;
                    linksRow.appendChild(a);
                });
                if (linksRow.childElementCount > 0) {
                    bubble.appendChild(linksRow);
                }
            }
        }
        messagesEl.appendChild(bubble);
        messagesEl.scrollTop = messagesEl.scrollHeight;
        return bubble;
    };

    const renderSuggestions = (items) => {
        if (!suggestionsEl) {
            return;
        }
        suggestionsEl.innerHTML = "";
        (items || []).slice(0, 4).forEach((promptText) => {
            const chip = document.createElement("button");
            chip.type = "button";
            chip.className = "sv-chat-chip";
            chip.textContent = promptText;
            chip.addEventListener("click", () => {
                submitMessage(promptText);
            });
            suggestionsEl.appendChild(chip);
        });
    };

    const renderConversation = () => {
        if (!messagesEl) {
            return;
        }
        messagesEl.innerHTML = "";
        appendMessageNode("assistant", initialMessage);
        conversation.forEach((entry) => {
            appendMessageNode(entry.role, entry.content, entry.links || []);
        });
        renderSuggestions(initialSuggestions);
    };

    const setOpen = (open) => {
        if (!panel || !trigger) {
            return;
        }
        panel.hidden = !open;
        trigger.setAttribute("aria-expanded", String(open));
        if (open) {
            input?.focus();
            if (messagesEl) {
                messagesEl.scrollTop = messagesEl.scrollHeight;
            }
        } else {
            trigger.focus();
        }
    };

    const submitMessage = async (rawText) => {
        const text = String(rawText || "").trim();
        if (!text || !chatUrl) {
            return;
        }

        appendMessageNode("user", text);
        conversation.push({ role: "user", content: text });
        saveHistory();

        if (input) {
            input.value = "";
            input.disabled = true;
        }
        if (sendBtn) {
            sendBtn.disabled = true;
            sendBtn.textContent = "Sending";
        }

        const pendingNode = appendMessageNode("assistant", "Checking your SkillVista workspace...");

        try {
            const headers = {
                "Content-Type": "application/json",
                Accept: "application/json",
                "X-Requested-With": "XMLHttpRequest",
            };
            if (csrfInput?.value) {
                headers["X-CSRFToken"] = csrfInput.value;
            }

            const response = await fetch(chatUrl, {
                method: "POST",
                headers,
                body: JSON.stringify({
                    message: text,
                    history: conversation.slice(-8).map((item) => ({
                        role: item.role,
                        content: item.content,
                    })),
                }),
            });

            const payload = await response.json();
            pendingNode?.remove();

            if (!response.ok || !payload.success) {
                appendMessageNode("error", payload.message || "Unable to respond right now.");
                return;
            }

            if (modeEl && payload.engine_label) {
                modeEl.textContent = payload.engine_label;
            }

            appendMessageNode("assistant", payload.reply, payload.links || []);
            conversation.push({
                role: "assistant",
                content: payload.reply,
                links: payload.links || [],
            });
            saveHistory();

            if (Array.isArray(payload.suggestions) && payload.suggestions.length > 0) {
                renderSuggestions(payload.suggestions);
            }
        } catch (err) {
            pendingNode?.remove();
            appendMessageNode("error", "Network error while contacting SkillVista Assistant.");
        } finally {
            if (input) {
                input.disabled = false;
                input.focus();
            }
            if (sendBtn) {
                sendBtn.disabled = false;
                sendBtn.textContent = "Send";
            }
        }
    };

    conversation = loadHistory();
    renderConversation();

    trigger?.addEventListener("click", () => setOpen(true));
    closeBtn?.addEventListener("click", () => setOpen(false));
    clearBtn?.addEventListener("click", () => {
        conversation = [];
        saveHistory();
        renderConversation();
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && panel && !panel.hidden) {
            setOpen(false);
        }
    });

    form?.addEventListener("submit", (event) => {
        event.preventDefault();
        submitMessage(input?.value || "");
    });
});
