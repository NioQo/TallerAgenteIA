document.querySelectorAll(".completion-form").forEach((form) => {
  const rows = form.querySelector("[data-work-items]");
  const add = form.querySelector("[data-add-work-item]");
  const template = form.querySelector("[data-work-item-template]");

  add.addEventListener("click", () => {
    const row = template.content.cloneNode(true);
    const input = row.querySelector("input");
    rows.append(row);
    input.focus();
  });

  rows.addEventListener("click", (event) => {
    const remove = event.target.closest("[data-remove-work-item]");
    if (remove) {
      const row = remove.closest(".work-item-row");
      const next = row.nextElementSibling || row.previousElementSibling;
      row.remove();
      (next ? next.querySelector("[data-remove-work-item]") : add).focus();
    }
  });
});
