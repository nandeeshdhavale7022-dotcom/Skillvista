document.addEventListener("DOMContentLoaded", () => {
    // 1. Job Role Card radio selection highlighting
    const roleOptions = document.querySelectorAll(".sg-role-option");
    roleOptions.forEach((card) => {
        const radio = card.querySelector('input[type="radio"]');
        card.addEventListener("click", () => {
            roleOptions.forEach((other) => other.classList.remove("selected"));
            card.classList.add("selected");
            if (radio) {
                radio.checked = true;
            }
        });
    });

    // 2. Analyze Skills submission progress feedback
    const analyzeForm = document.getElementById("skillGapForm");
    const analyzeBtn = document.getElementById("analyzeSkillsBtn");
    const progressNote = document.getElementById("sgProgressNote");

    if (analyzeForm) {
        analyzeForm.addEventListener("submit", (event) => {
            const selectedRadio = analyzeForm.querySelector('input[name="job_role_id"]:checked');
            const resumeSelect = document.getElementById("resume_id");

            if (!selectedRadio) {
                event.preventDefault();
                if (progressNote) {
                    progressNote.textContent = "Please select a target job role card first.";
                    progressNote.hidden = false;
                }
                return;
            }
            if (!resumeSelect || !resumeSelect.value) {
                event.preventDefault();
                if (progressNote) {
                    progressNote.textContent = "Please upload and select a readable resume first.";
                    progressNote.hidden = false;
                }
                return;
            }

            if (progressNote) {
                progressNote.textContent = "Running skill normalization and Scikit-learn gap analysis...";
                progressNote.hidden = false;
            }
            if (analyzeBtn) {
                analyzeBtn.disabled = true;
                analyzeBtn.textContent = "Analyzing Skills...";
            }
        });
    }

    // 3. Chart.js visualizations on Skill Gap Results page
    if (typeof Chart !== "undefined") {
        const readinessCanvas = document.getElementById("sgReadinessChart");
        if (readinessCanvas) {
            const readiness = Math.max(
                0,
                Math.min(100, Number.parseFloat(readinessCanvas.dataset.readiness || "0"))
            );
            new Chart(readinessCanvas, {
                type: "doughnut",
                data: {
                    labels: ["Indicative Readiness", "Remaining Gap"],
                    datasets: [
                        {
                            data: [readiness, Math.max(0, 100 - readiness)],
                            backgroundColor: ["#1d4ed8", "#e7e5e0"],
                            borderWidth: 0,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "70%",
                    plugins: { legend: { position: "bottom" } },
                },
            });
        }

        const gapCanvas = document.getElementById("sgBreakdownChart");
        if (gapCanvas) {
            const matched = Number.parseInt(gapCanvas.dataset.matched || "0", 10);
            const partial = Number.parseInt(gapCanvas.dataset.partial || "0", 10);
            const missing = Number.parseInt(gapCanvas.dataset.missing || "0", 10);
            new Chart(gapCanvas, {
                type: "bar",
                data: {
                    labels: ["Matched", "Partially Matched", "Missing"],
                    datasets: [
                        {
                            label: "Required Skills",
                            data: [matched, partial, missing],
                            backgroundColor: ["#16a34a", "#1d4ed8", "#d97706"],
                            borderRadius: 6,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
                },
            });
        }
    }
});
