document.addEventListener("DOMContentLoaded", () => {
    // 1. Close mobile menu when a nav anchor link is clicked
    const navLinks = document.getElementById("navLinks");
    const navToggle = document.getElementById("navToggle");
    if (navLinks && navToggle) {
        navLinks.querySelectorAll("a").forEach((link) => {
            link.addEventListener("click", () => {
                navLinks.classList.remove("open");
                navToggle.setAttribute("aria-expanded", "false");
            });
        });
    }

    // 2. Interactive Hero Role & Skill Matcher (powered by real catalog roles)
    const matcherBox = document.querySelector("#heroRoleMatcher .matcher-box");
    if (matcherBox) {
        const tabs = matcherBox.querySelectorAll(".matcher-tab");
        const skillsWrap = document.getElementById("matcherSkills");
        const scoreEl = document.getElementById("matcherScore");
        const barEl = document.getElementById("matcherBar");
        const summaryEl = document.getElementById("matcherGapSummary");
        const actionLink = document.getElementById("matcherActionLink");
        const baseActionUrl = matcherBox.dataset.skillGapUrl || "/register";
        const isLoggedIn = matcherBox.dataset.loggedIn === "true";

        const updateReadiness = () => {
            if (!skillsWrap) {
                return;
            }
            const buttons = Array.from(skillsWrap.querySelectorAll(".matcher-skill-btn"));
            const total = buttons.length;
            const matched = buttons.filter((btn) => btn.getAttribute("aria-pressed") === "true").length;
            const pct = total > 0 ? Math.round((matched / total) * 100) : 0;

            if (scoreEl) scoreEl.textContent = `${pct}%`;
            if (barEl) barEl.style.width = `${pct}%`;
            if (summaryEl) {
                const missing = Math.max(0, total - matched);
                summaryEl.textContent = `${matched} of ${total} matched · ${missing} gap${missing === 1 ? "" : "s"}`;
            }
        };

        const bindSkillButtons = () => {
            skillsWrap?.querySelectorAll(".matcher-skill-btn").forEach((btn) => {
                btn.addEventListener("click", () => {
                    const pressed = btn.getAttribute("aria-pressed") === "true";
                    btn.setAttribute("aria-pressed", String(!pressed));
                    updateReadiness();
                });
            });
        };

        tabs.forEach((tab) => {
            tab.addEventListener("click", () => {
                tabs.forEach((t) => {
                    t.classList.remove("active");
                    t.setAttribute("aria-selected", "false");
                });
                tab.classList.add("active");
                tab.setAttribute("aria-selected", "true");

                let skills = [];
                try {
                    skills = JSON.parse(tab.dataset.roleSkills || "[]");
                } catch (err) {
                    skills = [];
                }

                if (skillsWrap) {
                    skillsWrap.innerHTML = "";
                    skills.forEach((skillName) => {
                        const btn = document.createElement("button");
                        btn.type = "button";
                        btn.className = "matcher-skill-btn";
                        btn.dataset.skill = skillName;
                        btn.setAttribute("aria-pressed", "false");
                        btn.textContent = skillName;
                        skillsWrap.appendChild(btn);
                    });
                    bindSkillButtons();
                    updateReadiness();
                }

                if (actionLink && isLoggedIn && tab.dataset.roleTitle) {
                    actionLink.href = `${baseActionUrl}?role=${encodeURIComponent(tab.dataset.roleTitle)}`;
                }
            });
        });

        bindSkillButtons();
        updateReadiness();
    }

    // 3. Progressive-enhancement AJAX handling for the Contact Form
    const contactForm = document.getElementById("contactForm");
    const contactAlert = document.getElementById("contactAlert");
    const submitBtn = document.getElementById("contactSubmitBtn");

    const showContactAlert = (message, isSuccess) => {
        if (!contactAlert) {
            return;
        }
        contactAlert.textContent = message;
        contactAlert.className = `contact-alert ${isSuccess ? "success" : "error"}`;
        contactAlert.hidden = false;
    };

    if (contactForm) {
        contactForm.addEventListener("submit", async (event) => {
            event.preventDefault();

            const fullName = contactForm.querySelector("#contact_full_name")?.value.trim() || "";
            const email = contactForm.querySelector("#contact_email")?.value.trim() || "";
            const subject = contactForm.querySelector("#contact_subject")?.value.trim() || "";
            const message = contactForm.querySelector("#contact_message")?.value.trim() || "";

            if (fullName.length < 2) {
                showContactAlert("Please enter your full name (at least 2 characters).", false);
                return;
            }
            if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
                showContactAlert("Please enter a valid email address.", false);
                return;
            }
            if (subject.length < 3) {
                showContactAlert("Please enter a subject (at least 3 characters).", false);
                return;
            }
            if (message.length < 10) {
                showContactAlert("Please enter a message of at least 10 characters.", false);
                return;
            }

            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.textContent = "Sending...";
            }

            try {
                const response = await fetch(contactForm.action, {
                    method: "POST",
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                        Accept: "application/json",
                    },
                    body: new FormData(contactForm),
                });

                const payload = await response.json();
                if (response.ok && payload.success) {
                    showContactAlert(payload.message, true);
                    contactForm.reset();
                } else {
                    showContactAlert(payload.message || "Unable to send your message.", false);
                }
            } catch (err) {
                showContactAlert("Network error while sending your message. Please try again.", false);
            } finally {
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.textContent = "Send message";
                }
            }
        });
    }
});
