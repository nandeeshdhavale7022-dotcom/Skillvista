document.documentElement.classList.add("js-enabled");

document.addEventListener("DOMContentLoaded", () => {
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    // 1. Scroll progress bar & navbar glass scroll state
    const scrollProgress = document.getElementById("scrollProgress");
    const navbar = document.querySelector(".navbar-landing");

    const updateScrollUI = () => {
        const scrollTop = window.scrollY || document.documentElement.scrollTop;
        const docHeight = document.documentElement.scrollHeight - window.innerHeight;
        if (scrollProgress && docHeight > 0) {
            const pct = Math.min(100, Math.max(0, (scrollTop / docHeight) * 100));
            scrollProgress.style.width = `${pct}%`;
        }
        if (navbar) {
            navbar.classList.toggle("navbar-scrolled", scrollTop > 24);
        }
    };

    window.addEventListener("scroll", updateScrollUI, { passive: true });
    updateScrollUI();

    // 2. Scroll-reveal animation via IntersectionObserver + scroll/hash fallback
    const revealElements = document.querySelectorAll(".reveal");
    const revealVisibleElements = () => {
        const triggerBottom = window.innerHeight * 0.96;
        revealElements.forEach((el) => {
            if (!el.classList.contains("in-view") && el.getBoundingClientRect().top <= triggerBottom) {
                el.classList.add("in-view");
            }
        });
    };

    if ("IntersectionObserver" in window && revealElements.length > 0 && !prefersReducedMotion) {
        const observer = new IntersectionObserver(
            (entries, obs) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add("in-view");
                        obs.unobserve(entry.target);
                    }
                });
            },
            { threshold: 0.05, rootMargin: "0px 0px -20px 0px" }
        );
        revealElements.forEach((el) => observer.observe(el));
        window.addEventListener("scroll", revealVisibleElements, { passive: true });
        window.addEventListener("hashchange", revealVisibleElements);
        revealVisibleElements();
    } else {
        revealElements.forEach((el) => el.classList.add("in-view"));
    }

    // 3. Cursor spotlight effect on feature, workflow, and role cards
    document.querySelectorAll(".spotlight-card").forEach((card) => {
        card.addEventListener("mousemove", (event) => {
            const rect = card.getBoundingClientRect();
            const x = event.clientX - rect.left;
            const y = event.clientY - rect.top;
            card.style.setProperty("--mouse-x", `${x}px`);
            card.style.setProperty("--mouse-y", `${y}px`);
        });
    });

    // 4. Subtle 3D perspective tilt on hero showcase
    const tiltStage = document.getElementById("heroTiltStage");
    const tiltFrame = tiltStage?.querySelector(".illustration-frame");
    if (tiltStage && tiltFrame && !prefersReducedMotion) {
        tiltStage.addEventListener("mousemove", (event) => {
            const rect = tiltStage.getBoundingClientRect();
            const relX = (event.clientX - rect.left) / rect.width - 0.5;
            const relY = (event.clientY - rect.top) / rect.height - 0.5;
            const rotateY = (relX * 10).toFixed(2);
            const rotateX = (-relY * 8).toFixed(2);
            tiltFrame.style.transform = `rotateX(${rotateX}deg) rotateY(${rotateY}deg)`;
        });
        tiltStage.addEventListener("mouseleave", () => {
            tiltFrame.style.transform = "";
        });
    }

    // 5. Lightweight cinematic starlight particle field in Hero
    const canvas = document.getElementById("heroParticles");
    if (canvas && !prefersReducedMotion) {
        const ctx = canvas.getContext("2d");
        if (ctx) {
            let width = 0;
            let height = 0;
            const particles = [];
            const particleCount = 42;

            const resizeCanvas = () => {
                const parent = canvas.parentElement;
                width = canvas.width = parent ? parent.clientWidth : window.innerWidth;
                height = canvas.height = parent ? parent.clientHeight : 640;
            };

            const initParticles = () => {
                particles.length = 0;
                for (let i = 0; i < particleCount; i += 1) {
                    particles.push({
                        x: Math.random() * width,
                        y: Math.random() * height,
                        r: Math.random() * 1.8 + 0.6,
                        vx: (Math.random() - 0.5) * 0.28,
                        vy: (Math.random() - 0.5) * 0.28,
                        alpha: Math.random() * 0.5 + 0.2,
                    });
                }
            };

            const drawParticles = () => {
                ctx.clearRect(0, 0, width, height);
                for (let i = 0; i < particles.length; i += 1) {
                    const p = particles[i];
                    p.x += p.vx;
                    p.y += p.vy;

                    if (p.x < 0) p.x = width;
                    if (p.x > width) p.x = 0;
                    if (p.y < 0) p.y = height;
                    if (p.y > height) p.y = 0;

                    ctx.beginPath();
                    ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
                    ctx.fillStyle = `rgba(196, 181, 253, ${p.alpha})`;
                    ctx.fill();
                }
                window.requestAnimationFrame(drawParticles);
            };

            resizeCanvas();
            initParticles();
            drawParticles();
            window.addEventListener("resize", () => {
                resizeCanvas();
                initParticles();
            });
        }
    }

    // 6. Close mobile menu when a nav anchor link is clicked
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

    // 7. Progressive-enhancement AJAX handling for the Contact Form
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
                    submitBtn.textContent = "Submit Message";
                }
            }
        });
    }
});
