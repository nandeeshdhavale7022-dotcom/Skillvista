document.addEventListener("DOMContentLoaded", () => {
    // 1. Password visibility toggles
    document.querySelectorAll("[data-toggle-password]").forEach((toggleBtn) => {
        toggleBtn.addEventListener("click", () => {
            const targetId = toggleBtn.getAttribute("data-toggle-password");
            const input = targetId ? document.getElementById(targetId) : null;
            if (!input) {
                return;
            }

            const showing = input.type === "text";
            input.type = showing ? "password" : "text";
            toggleBtn.setAttribute("aria-pressed", String(!showing));
            toggleBtn.setAttribute(
                "aria-label",
                showing ? "Show password" : "Hide password"
            );

            const eyeOpen = toggleBtn.querySelector(".icon-eye-open");
            const eyeClosed = toggleBtn.querySelector(".icon-eye-closed");
            if (eyeOpen && eyeClosed) {
                eyeOpen.hidden = !showing;
                eyeClosed.hidden = showing;
            }
        });
    });

    const showAuthError = (alertEl, message) => {
        if (!alertEl) {
            return;
        }
        alertEl.textContent = message;
        alertEl.hidden = false;
    };

    const clearAuthError = (alertEl) => {
        if (!alertEl) {
            return;
        }
        alertEl.textContent = "";
        alertEl.hidden = true;
    };

    // 2. Registration form live hints & client-side validation
    const registerForm = document.getElementById("registerForm");
    if (registerForm) {
        const regAlert = document.getElementById("registerClientAlert");
        const passwordInput = document.getElementById("password");
        const confirmInput = document.getElementById("confirm_password");
        const strengthHint = document.getElementById("passwordStrengthHint");
        const matchHint = document.getElementById("confirmPasswordHint");

        const updatePasswordHints = () => {
            const pwd = passwordInput?.value || "";
            const confirm = confirmInput?.value || "";

            if (strengthHint) {
                if (!pwd) {
                    strengthHint.textContent = "Min 8 characters with at least 1 letter and 1 number.";
                    strengthHint.className = "field-hint";
                } else if (pwd.length >= 8 && /[A-Za-z]/.test(pwd) && /\d/.test(pwd)) {
                    strengthHint.textContent = "Password strength looks good.";
                    strengthHint.className = "field-hint ok";
                } else {
                    strengthHint.textContent = "Use at least 8 characters, including a letter and a number.";
                    strengthHint.className = "field-hint err";
                }
            }

            if (matchHint) {
                if (!confirm) {
                    matchHint.textContent = "";
                    matchHint.className = "field-hint";
                } else if (pwd === confirm) {
                    matchHint.textContent = "Passwords match.";
                    matchHint.className = "field-hint ok";
                } else {
                    matchHint.textContent = "Passwords do not match.";
                    matchHint.className = "field-hint err";
                }
            }
        };

        passwordInput?.addEventListener("input", updatePasswordHints);
        confirmInput?.addEventListener("input", updatePasswordHints);

        registerForm.addEventListener("submit", (event) => {
            clearAuthError(regAlert);
            registerForm.querySelectorAll("input").forEach((el) => el.classList.remove("is-invalid"));

            const fullName = registerForm.querySelector("#full_name")?.value.trim() || "";
            const email = registerForm.querySelector("#email")?.value.trim() || "";
            const phone = registerForm.querySelector("#phone")?.value.trim() || "";
            const college = registerForm.querySelector("#college_name")?.value.trim() || "";
            const degree = registerForm.querySelector("#degree")?.value.trim() || "";
            const department = registerForm.querySelector("#department")?.value.trim() || "";
            const gradYear = registerForm.querySelector("#graduation_year")?.value.trim() || "";
            const pwd = passwordInput?.value || "";
            const confirm = confirmInput?.value || "";

            const markInvalid = (id, msg) => {
                event.preventDefault();
                const field = document.getElementById(id);
                if (field) {
                    field.classList.add("is-invalid");
                    field.focus();
                }
                showAuthError(regAlert, msg);
            };

            if (fullName.length < 2) {
                markInvalid("full_name", "Full name must be at least 2 characters.");
                return;
            }
            if (!/^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(email)) {
                markInvalid("email", "Please enter a valid email address.");
                return;
            }
            const digitsOnly = phone.replace(/\D/g, "");
            if (digitsOnly.length < 10 || digitsOnly.length > 15) {
                markInvalid("phone", "Please enter a valid phone number (10 to 15 digits).");
                return;
            }
            if (college.length < 2) {
                markInvalid("college_name", "College name is required.");
                return;
            }
            if (degree.length < 2) {
                markInvalid("degree", "Degree is required.");
                return;
            }
            if (department.length < 2) {
                markInvalid("department", "Department / Branch is required.");
                return;
            }
            const yearNum = Number.parseInt(gradYear, 10);
            if (!Number.isInteger(yearNum) || yearNum < 2000 || yearNum > 2035) {
                markInvalid("graduation_year", "Graduation year must be between 2000 and 2035.");
                return;
            }
            if (pwd.length < 8 || !/[A-Za-z]/.test(pwd) || !/\d/.test(pwd)) {
                markInvalid("password", "Password must be at least 8 characters and include a letter and a number.");
                return;
            }
            if (pwd !== confirm) {
                markInvalid("confirm_password", "Passwords do not match.");
            }
        });
    }

    // 3. Login form client-side validation
    const loginForm = document.getElementById("loginForm");
    if (loginForm) {
        const loginAlert = document.getElementById("loginClientAlert");
        loginForm.addEventListener("submit", (event) => {
            clearAuthError(loginAlert);
            loginForm.querySelectorAll("input").forEach((el) => el.classList.remove("is-invalid"));

            const email = loginForm.querySelector("#email")?.value.trim() || "";
            const password = loginForm.querySelector("#password")?.value || "";

            if (!/^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(email)) {
                event.preventDefault();
                document.getElementById("email")?.classList.add("is-invalid");
                showAuthError(loginAlert, "Please enter a valid email address.");
                return;
            }
            if (!password) {
                event.preventDefault();
                document.getElementById("password")?.classList.add("is-invalid");
                showAuthError(loginAlert, "Please enter your password.");
            }
        });
    }
});
