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

    // 2. Progressive-enhancement AJAX handling for the Contact Form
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
