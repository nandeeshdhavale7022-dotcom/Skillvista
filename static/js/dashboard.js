document.addEventListener("DOMContentLoaded", () => {
    // 1. Mobile sidebar drawer controls
    const sidebar = document.getElementById("dashSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const toggleBtn = document.getElementById("sidebarToggle");
    const closeBtn = document.getElementById("sidebarCloseBtn");

    const setSidebarOpen = (open) => {
        if (!sidebar) {
            return;
        }
        sidebar.classList.toggle("open", open);
        backdrop?.classList.toggle("open", open);
        toggleBtn?.setAttribute("aria-expanded", String(open));
    };

    toggleBtn?.addEventListener("click", () => {
        const isOpen = sidebar?.classList.contains("open");
        setSidebarOpen(!isOpen);
    });
    closeBtn?.addEventListener("click", () => setSidebarOpen(false));
    backdrop?.addEventListener("click", () => setSidebarOpen(false));

    // 2. Topbar dropdowns (Notifications & Profile)
    const notifBtn = document.getElementById("notificationBtn");
    const notifMenu = document.getElementById("notificationMenu");
    const profileBtn = document.getElementById("profileMenuBtn");
    const profileMenu = document.getElementById("profileMenu");

    const closeAllDropdowns = () => {
        if (notifMenu) {
            notifMenu.hidden = true;
            notifBtn?.setAttribute("aria-expanded", "false");
        }
        if (profileMenu) {
            profileMenu.hidden = true;
            profileBtn?.setAttribute("aria-expanded", "false");
        }
    };

    notifBtn?.addEventListener("click", (event) => {
        event.stopPropagation();
        const willOpen = notifMenu ? notifMenu.hidden : false;
        closeAllDropdowns();
        if (notifMenu && willOpen) {
            notifMenu.hidden = false;
            notifBtn.setAttribute("aria-expanded", "true");
        }
    });

    profileBtn?.addEventListener("click", (event) => {
        event.stopPropagation();
        const willOpen = profileMenu ? profileMenu.hidden : false;
        closeAllDropdowns();
        if (profileMenu && willOpen) {
            profileMenu.hidden = false;
            profileBtn.setAttribute("aria-expanded", "true");
        }
    });

    document.addEventListener("click", (event) => {
        const target = event.target;
        if (
            target instanceof Node &&
            !notifMenu?.contains(target) &&
            !profileMenu?.contains(target)
        ) {
            closeAllDropdowns();
        }
    });

    // 3. Chart.js dynamic loading from Flask JSON API
    const chartsRoot = document.getElementById("dashboardChartsRoot");
    if (!chartsRoot) {
        return;
    }

    const chartsUrl = chartsRoot.dataset.chartsUrl;
    const errorBanner = document.getElementById("chartsErrorBanner");

    const setChartState = (key, state) => {
        const loadingEl = chartsRoot.querySelector(`[data-chart-loading="${key}"]`);
        const wrapEl = chartsRoot.querySelector(`[data-chart-wrap="${key}"]`);
        const emptyEl = chartsRoot.querySelector(`[data-chart-empty="${key}"]`);

        if (loadingEl) loadingEl.hidden = state !== "loading";
        if (wrapEl) wrapEl.hidden = state !== "ready";
        if (emptyEl) emptyEl.hidden = state !== "empty";
    };

    const renderAllCharts = async () => {
        if (!chartsUrl) {
            return;
        }
        try {
            const response = await fetch(chartsUrl, {
                headers: { Accept: "application/json" },
            });
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            const data = await response.json();

            if (typeof Chart === "undefined") {
                ["readiness", "skill_distribution", "matched_vs_missing", "job_role_comparison"].forEach(
                    (key) => setChartState(key, "empty")
                );
                return;
            }

            // Chart 1: Career Readiness Doughnut
            if (data.readiness?.available) {
                setChartState("readiness", "ready");
                const ctx = document.getElementById("readinessGaugeChart");
                if (ctx) {
                    new Chart(ctx, {
                        type: "doughnut",
                        data: {
                            labels: ["Readiness Score", "Remaining Gap"],
                            datasets: [
                                {
                                    data: [data.readiness.score, data.readiness.gap],
                                    backgroundColor: ["#7c3aed", "#e2e8f0"],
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
            } else {
                setChartState("readiness", "empty");
            }

            // Chart 2: Skill Distribution
            if (data.skill_distribution?.available) {
                setChartState("skill_distribution", "ready");
                const ctx = document.getElementById("skillDistributionChart");
                if (ctx) {
                    new Chart(ctx, {
                        type: "pie",
                        data: {
                            labels: data.skill_distribution.labels,
                            datasets: [
                                {
                                    data: data.skill_distribution.counts,
                                    backgroundColor: ["#4f46e5", "#a855f7"],
                                    borderWidth: 0,
                                },
                            ],
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: { legend: { position: "bottom" } },
                        },
                    });
                }
            } else {
                setChartState("skill_distribution", "empty");
            }

            // Chart 3: Matched vs Missing Skills (supports optional Partially Matched bar)
            if (data.matched_vs_missing?.available) {
                setChartState("matched_vs_missing", "ready");
                const ctx = document.getElementById("matchedMissingChart");
                if (ctx) {
                    const barColors =
                        data.matched_vs_missing.counts.length === 3
                            ? ["#22c55e", "#7c3aed", "#f59e0b"]
                            : ["#22c55e", "#f59e0b"];
                    new Chart(ctx, {
                        type: "bar",
                        data: {
                            labels: data.matched_vs_missing.labels,
                            datasets: [
                                {
                                    label: "Skills Count",
                                    data: data.matched_vs_missing.counts,
                                    backgroundColor: barColors,
                                    borderRadius: 8,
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
            } else {
                setChartState("matched_vs_missing", "empty");
            }

            // Chart 4: Job Role Comparison
            if (data.job_role_comparison?.available) {
                setChartState("job_role_comparison", "ready");
                const ctx = document.getElementById("jobRoleComparisonChart");
                if (ctx) {
                    new Chart(ctx, {
                        type: "bar",
                        data: {
                            labels: data.job_role_comparison.labels,
                            datasets: [
                                {
                                    label: "Match / Readiness (%)",
                                    data: data.job_role_comparison.scores,
                                    backgroundColor: "#4f46e5",
                                    borderRadius: 8,
                                },
                            ],
                        },
                        options: {
                            indexAxis: "y",
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: { legend: { display: false } },
                            scales: { x: { beginAtZero: true, max: 100 } },
                        },
                    });
                }
            } else {
                setChartState("job_role_comparison", "empty");
            }
        } catch (err) {
            if (errorBanner) {
                errorBanner.textContent = "Unable to load analytics chart data right now.";
                errorBanner.hidden = false;
            }
            ["readiness", "skill_distribution", "matched_vs_missing", "job_role_comparison"].forEach(
                (key) => setChartState(key, "empty")
            );
        }
    };

    renderAllCharts();
});
