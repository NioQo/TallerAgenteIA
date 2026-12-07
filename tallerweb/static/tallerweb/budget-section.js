// Comfort for the budgets section. Without JavaScript everything still works:
// «Aplicar filtros» submits the form and the list simply starts at the top.
document.addEventListener("DOMContentLoaded", () => {
  // Choosing a status applies it right away.
  document.querySelectorAll("[data-autosubmit]").forEach((select) => {
    select.addEventListener("change", () => select.form.requestSubmit());
  });

  // Keep the selected budget visible inside the scrollable "Presupuestos encontrados"
  // list after the page reloads, without scrolling the page itself.
  const list = document.querySelector(".budget-index ul");
  const current = list && list.querySelector('a[aria-current="true"]');
  if (!current || list.scrollHeight <= list.clientHeight) return;
  const item = current.closest("li");
  // The list is position: relative (budgets.css), so offsetTop is measured from it,
  // in the same units as scrollTop even with the page's CSS zoom.
  list.scrollTop = Math.max(0, item.offsetTop - (list.clientHeight - item.offsetHeight) / 2);
});
