document.addEventListener("DOMContentLoaded", () => {
    const maxEntries = 8;

    document.querySelectorAll("[data-entry-list]").forEach((list) => {
        const section = list.dataset.entryList;
        const addButton = document.querySelector(`[data-add-entry="${section}"]`);

        const updateControls = () => {
            const rows = list.querySelectorAll("[data-entry]");
            const removeButtons = list.querySelectorAll("[data-remove-entry]");
            removeButtons.forEach((button) => {
                button.disabled = rows.length <= 1;
            });
            addButton.disabled = rows.length >= maxEntries;
        };

        addButton.addEventListener("click", () => {
            const rows = list.querySelectorAll("[data-entry]");
            if (rows.length >= maxEntries) {
                return;
            }

            const newEntry = rows[0].cloneNode(true);
            newEntry.querySelectorAll("input, textarea").forEach((field) => {
                field.value = "";
            });
            const legend = newEntry.querySelector("legend");
            if (legend) {
                legend.textContent = `${legend.textContent.replace(/\s+\d+$/, "")} ${rows.length + 1}`;
            }
            list.appendChild(newEntry);
            updateControls();
        });

        list.addEventListener("click", (event) => {
            const removeButton = event.target.closest("[data-remove-entry]");
            if (!removeButton || list.querySelectorAll("[data-entry]").length <= 1) {
                return;
            }

            removeButton.closest("[data-entry]").remove();
            list.querySelectorAll("[data-entry] legend").forEach((legend, index) => {
                legend.textContent = `${legend.textContent.replace(/\s+\d+$/, "")} ${index + 1}`;
            });
            updateControls();
        });

        updateControls();
    });
});
