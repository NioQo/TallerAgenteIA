const vehicleEdit = document.querySelector("[data-vehicle-edit]");

vehicleEdit.querySelectorAll("[data-original]").forEach((input) => {
  const note = document.getElementById(`${input.id}-note`);
  input.addEventListener("input", () => {
    const before = input.dataset.original;
    const after = input.name === "plate" ? input.value.trim().toUpperCase() : input.value.trim();
    const label = input.tagName === "SELECT"
      ? [...input.options].find((option) => option.value === before)?.text || before
      : before;
    note.textContent = before === after ? "" : before
      ? `⚠ Cambiaste un dato registrado (antes: ${label})`
      : "Se agregará al vehículo";
  });
});
