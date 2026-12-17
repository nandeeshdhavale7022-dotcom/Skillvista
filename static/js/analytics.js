document.addEventListener("DOMContentLoaded", () => {
    const chartsRoot = document.getElementById("iaChartsRoot");
    if (!chartsRoot) {
        return;
    }

    const chartInstances = {};

    const fetchJson = async (url) => {
        const res = await fetch(url, {
            headers: { Accept: "application/json" },
        });
        if (!res.ok) {
            throw new Error(`HTTP ${res.status}`);
        }
        return res.json();
    };

    const setPanelState = (key, hasData) => {
        const wrap = document.querySelector(`[data-ia-wrap="${key}"]`);
        const empty = document.querySelector(`[data-ia-empty="${key}"]`);
        if (wrap) wrap.hidden = !hasData;
        if (empty) empty.hidden = hasData;
    };

    const renderBarChart = (canvasId, labels, values, labelText, colorHex, horizontal = false) => {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") {
            return;
        }
        if (chartInstances[canvasId]) {
            chartInstances[canvasId].destroy();
        }
        chartInstances[canvasId] = new Chart(canvas, {
            type: "bar",
            data: {
                labels,
                datasets: [
                    {
                        label: labelText,
                        data: values,
                        backgroundColor: colorHex,
                        borderRadius: 7,
                    },
                ],
            },
            options: {
                indexAxis: horizontal ? "y" : "x",
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: horizontal
                    ? { x: { beginAtZero: true, ticks: { precision: 0 } } }
                    : { y: { beginAtZero: true, ticks: { precision: 0 } } },
            },
        });
    };

    const renderDoughnutChart = (canvasId, labels, values, colors) => {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") {
            return;
        }
        if (chartInstances[canvasId]) {
            chartInstances[canvasId].destroy();
        }
        chartInstances[canvasId] = new Chart(canvas, {
            type: "doughnut",
            data: {
                labels,
                datasets: [
                    {
                        data: values,
                        backgroundColor: colors,
                        borderWidth: 0,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "64%",
                plugins: { legend: { position: "bottom" } },
            },
        });
    };

    const loadDatasetCharts = async () => {
        const skillUrl = chartsRoot.dataset.skillUrl;
        const roleUrl = chartsRoot.dataset.roleUrl;
        const qualityUrl = chartsRoot.dataset.qualityUrl;
        const studentUrl = chartsRoot.dataset.studentUrl;

        // 1 & 2: Top Technical & Soft Skills
        if (skillUrl && !chartsRoot.hidden) {
            try {
                const data = await fetchJson(skillUrl);

                const tech = data.top_technical_skills || [];
                setPanelState("top_tech", tech.length > 0);
                if (tech.length > 0) {
                    renderBarChart(
                        "chartTopTechSkills",
                        tech.map((i) => i.name),
                        tech.map((i) => i.count),
                        "Occurrences",
                        "#1d4ed8",
                        true
                    );
                }

                const soft = data.top_soft_skills || [];
                setPanelState("top_soft", soft.length > 0);
                if (soft.length > 0) {
                    renderBarChart(
                        "chartTopSoftSkills",
                        soft.map((i) => i.name),
                        soft.map((i) => i.count),
                        "Occurrences",
                        "#57534e",
                        true
                    );
                }
            } catch (err) {
                setPanelState("top_tech", false);
                setPanelState("top_soft", false);
            }
        }

        // 3 & 4: Job Role Distribution & Selected Role Skills
        const loadRoleChart = async (roleName = "") => {
            if (!roleUrl || chartsRoot.hidden) {
                return;
            }
            try {
                const url = roleName
                    ? `${roleUrl}?role=${encodeURIComponent(roleName)}`
                    : roleUrl;
                const data = await fetchJson(url);

                const dist = data.role_counts || [];
                setPanelState("role_dist", dist.length > 0);
                if (dist.length > 0 && !chartInstances.chartJobRoleDist) {
                    const rolePalette = [
                        "#1d4ed8",
                        "#27272a",
                        "#52525b",
                        "#78716c",
                        "#a8a29e",
                        "#3b82f6",
                        "#16a34a",
                        "#d97706",
                        "#0f766e",
                        "#44403c",
                        "#93c5fd",
                        "#d6d3d1",
                    ];
                    renderDoughnutChart(
                        "chartJobRoleDist",
                        dist.map((r) => r.role),
                        dist.map((r) => r.count),
                        dist.map((_, idx) => rolePalette[idx % rolePalette.length])
                    );
                }

                const roleSkills = data.selected_role_skills || [];
                setPanelState("role_skills", roleSkills.length > 0);
                if (roleSkills.length > 0) {
                    renderBarChart(
                        "chartRoleSkills",
                        roleSkills.map((s) => s.name),
                        roleSkills.map((s) => s.count),
                        `Required in ${data.selected_role}`,
                        "#1d4ed8",
                        true
                    );
                }
            } catch (err) {
                setPanelState("role_dist", false);
                setPanelState("role_skills", false);
            }
        };

        const roleSelect = document.getElementById("roleFilterSelect");
        if (roleSelect) {
            roleSelect.addEventListener("change", () => loadRoleChart(roleSelect.value));
            loadRoleChart(roleSelect.value);
        } else {
            loadRoleChart("");
        }

        // 7: Missing values by dataset column
        if (qualityUrl && !chartsRoot.hidden) {
            try {
                const data = await fetchJson(qualityUrl);
                const cols = data.columns_with_missing || [];
                setPanelState("missing_cols", cols.length > 0);
                if (cols.length > 0) {
                    renderBarChart(
                        "chartMissingValues",
                        cols.map((c) => c.column),
                        cols.map((c) => c.missing_count),
                        "Missing Cells",
                        "#d97706",
                        false
                    );
                }
            } catch (err) {
                setPanelState("missing_cols", false);
            }
        }

        // 5 & 6: Student Skill Gap Analytics (Aggregate)
        if (studentUrl) {
            try {
                const data = await fetchJson(studentUrl);
                if (!data.has_data) {
                    setPanelState("student_missing", false);
                    setPanelState("student_breakdown", false);
                    return;
                }

                const missing = data.top_missing_skills || [];
                setPanelState("student_missing", missing.length > 0);
                if (missing.length > 0) {
                    renderBarChart(
                        "chartStudentMissing",
                        missing.map((m) => m.name),
                        missing.map((m) => m.count),
                        "Missing Count",
                        "#d97706",
                        true
                    );
                }

                const bd = data.overall_breakdown || {};
                const totalBd = (bd.matched || 0) + (bd.partially_matched || 0) + (bd.missing || 0);
                setPanelState("student_breakdown", totalBd > 0);
                if (totalBd > 0) {
                    renderDoughnutChart(
                        "chartStudentBreakdown",
                        ["Matched", "Partially Matched", "Missing"],
                        [bd.matched || 0, bd.partially_matched || 0, bd.missing || 0],
                        ["#16a34a", "#1d4ed8", "#d97706"]
                    );
                }
            } catch (err) {
                setPanelState("student_missing", false);
                setPanelState("student_breakdown", false);
            }
        }
    };

    loadDatasetCharts();

    // Dataset Preview Pagination
    const previewSection = document.getElementById("datasetPreviewSection");
    const previewTable = document.getElementById("datasetPreviewTable");
    const prevBtn = document.getElementById("prevPreviewBtn");
    const nextBtn = document.getElementById("nextPreviewBtn");
    const pageLabel = document.getElementById("previewPageLabel");
    let currentPage = 1;

    const loadPreviewPage = async (targetPage) => {
        const previewUrl = previewSection?.dataset.previewUrl;
        if (!previewUrl || !previewTable) {
            return;
        }
        try {
            const data = await fetchJson(`${previewUrl}?page=${targetPage}&per_page=10`);
            if (!data.available) {
                return;
            }
            currentPage = data.page;
            const tbody = previewTable.querySelector("tbody");
            if (tbody) {
                tbody.innerHTML = "";
                data.rows.forEach((row) => {
                    const tr = document.createElement("tr");
                    data.columns.forEach((col) => {
                        const td = document.createElement("td");
                        td.textContent = row[col] ?? "";
                        tr.appendChild(td);
                    });
                    tbody.appendChild(tr);
                });
            }
            if (pageLabel) {
                pageLabel.textContent = `Page ${data.page} of ${data.total_pages}`;
            }
            if (prevBtn) prevBtn.disabled = data.page <= 1;
            if (nextBtn) nextBtn.disabled = data.page >= data.total_pages;
        } catch (err) {
            // Keep existing preview table intact
        }
    };

    prevBtn?.addEventListener("click", () => {
        if (currentPage > 1) {
            loadPreviewPage(currentPage - 1);
        }
    });
    nextBtn?.addEventListener("click", () => {
        loadPreviewPage(currentPage + 1);
    });
});
