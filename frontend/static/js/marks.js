// Lets a student add or remove unit rows on the "Add a semester's results" form.
(function () {
  const rows = document.getElementById("unitRows");
  const addBtn = document.getElementById("addRow");
  if (!rows || !addBtn) return;

  function makeRow() {
    const row = document.createElement("div");
    row.className = "unit-row";
    row.innerHTML =
      '<input type="text" name="unit_name[]" placeholder="Unit name, e.g. Data Structures" required>' +
      '<input type="number" name="score[]" placeholder="Score %" min="0" max="100" step="0.1" required>' +
      '<button type="button" class="row-remove" aria-label="Remove row">&times;</button>';
    return row;
  }

  addBtn.addEventListener("click", () => rows.appendChild(makeRow()));

  rows.addEventListener("click", (e) => {
    if (e.target.classList.contains("row-remove")) {
      if (rows.children.length > 1) {
        e.target.closest(".unit-row").remove();
      } else {
        // Keep at least one row; just clear it instead of removing it.
        e.target.closest(".unit-row").querySelectorAll("input").forEach((i) => (i.value = ""));
      }
    }
  });
})();
