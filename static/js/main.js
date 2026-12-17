document.addEventListener("DOMContentLoaded", () => {
    const navToggle = document.getElementById("navToggle");
    const navLinks = document.getElementById("navLinks");

    if (navToggle && navLinks) {
        navToggle.addEventListener("click", () => {
            const isOpen = navLinks.classList.toggle("open");
            navToggle.setAttribute("aria-expanded", String(isOpen));
        });
    }

    document.querySelectorAll(".alert-close").forEach((button) => {
        button.addEventListener("click", () => {
            const alertBox = button.closest(".alert");
            if (alertBox) {
                alertBox.remove();
            }
        });
    });
});
