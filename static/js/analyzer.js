document.addEventListener("DOMContentLoaded", () => {
    // 1. Drag-and-drop Resume Upload UI
    const uploadForm = document.getElementById("resumeUploadForm");
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("resume_file");
    const browseBtn = document.getElementById("browseFileBtn");
    const selectedBar = document.getElementById("selectedFileBar");
    const selectedName = document.getElementById("selectedFileName");
    const selectedSize = document.getElementById("selectedFileSize");
    const statusBar = document.getElementById("uploadStatusBar");
    const analyzeBtn = document.getElementById("analyzeSubmitBtn");

    const MAX_BYTES = 5 * 1024 * 1024;
    const ALLOWED_EXTS = new Set(["pdf", "docx"]);

    const showStatus = (message, kind) => {
        if (!statusBar) {
            return;
        }
        statusBar.textContent = message;
        statusBar.className = `upload-status-bar ${kind}`;
        statusBar.hidden = false;
    };

    const clearStatus = () => {
        if (statusBar) {
            statusBar.textContent = "";
            statusBar.hidden = true;
        }
    };

    const validateSelectedFile = (file) => {
        if (!file) {
            return false;
        }
        const ext = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
        if (!ALLOWED_EXTS.has(ext)) {
            showStatus("Unsupported file format. Only PDF and DOCX files are allowed.", "error");
            return false;
        }
        if (file.size <= 0) {
            showStatus("The selected file is empty (0 bytes).", "error");
            return false;
        }
        if (file.size > MAX_BYTES) {
            showStatus("File exceeds the maximum allowed size of 5 MB.", "error");
            return false;
        }
        return true;
    };

    const updateSelectedPreview = (file) => {
        clearStatus();
        if (!file) {
            if (selectedBar) selectedBar.hidden = true;
            return;
        }
        if (selectedName) selectedName.textContent = file.name;
        if (selectedSize) {
            const kb = (file.size / 1024).toFixed(1);
            selectedSize.textContent = `${kb} KB`;
        }
        if (selectedBar) selectedBar.hidden = false;
        validateSelectedFile(file);
    };

    if (browseBtn && fileInput) {
        browseBtn.addEventListener("click", (event) => {
            event.stopPropagation();
            fileInput.click();
        });
    }

    if (dropZone && fileInput) {
        dropZone.addEventListener("click", () => fileInput.click());

        dropZone.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                fileInput.click();
            }
        });

        ["dragenter", "dragover"].forEach((evt) => {
            dropZone.addEventListener(evt, (event) => {
                event.preventDefault();
                dropZone.classList.add("drag-over");
            });
        });

        ["dragleave", "drop"].forEach((evt) => {
            dropZone.addEventListener(evt, (event) => {
                event.preventDefault();
                dropZone.classList.remove("drag-over");
            });
        });

        dropZone.addEventListener("drop", (event) => {
            const files = event.dataTransfer?.files;
            if (files && files.length > 0) {
                const dt = new DataTransfer();
                dt.items.add(files[0]);
                fileInput.files = dt.files;
                updateSelectedPreview(files[0]);
            }
        });

        fileInput.addEventListener("change", () => {
            updateSelectedPreview(fileInput.files?.[0]);
        });
    }

    if (uploadForm && fileInput) {
        uploadForm.addEventListener("submit", (event) => {
            const file = fileInput.files?.[0];
            if (!file) {
                event.preventDefault();
                showStatus("Please select a PDF or DOCX resume file first.", "error");
                return;
            }
            if (!validateSelectedFile(file)) {
                event.preventDefault();
                return;
            }
            showStatus("Uploading and analyzing your resume...", "info");
            if (analyzeBtn) {
                analyzeBtn.disabled = true;
                analyzeBtn.textContent = "Analyzing Resume...";
            }
        });
    }

    // 2. Chart.js Visualizations on Resume Results Page
    if (typeof Chart !== "undefined") {
        const scoreCanvas = document.getElementById("resumeQualityChart");
        if (scoreCanvas) {
            const score = Math.max(0, Math.min(100, Number.parseFloat(scoreCanvas.dataset.score || "0")));
            new Chart(scoreCanvas, {
                type: "doughnut",
                data: {
                    labels: ["Quality Score", "Room to Improve"],
                    datasets: [
                        {
                            data: [score, Math.max(0, 100 - score)],
                            backgroundColor: ["#1d4ed8", "#e7e5e0"],
                            borderWidth: 0,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "74%",
                    plugins: { legend: { display: false } },
                },
            });
        }

        const skillsCanvas = document.getElementById("resumeSkillsChart");
        if (skillsCanvas) {
            const techCount = Number.parseInt(skillsCanvas.dataset.tech || "0", 10);
            const softCount = Number.parseInt(skillsCanvas.dataset.soft || "0", 10);
            if (techCount > 0 || softCount > 0) {
                new Chart(skillsCanvas, {
                    type: "bar",
                    data: {
                        labels: ["Technical Skills", "Soft Skills"],
                        datasets: [
                            {
                                label: "Extracted Skills",
                                data: [techCount, softCount],
                                backgroundColor: ["#1d4ed8", "#78716c"],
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
    }
});
