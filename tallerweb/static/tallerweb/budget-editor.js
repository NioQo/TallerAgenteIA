// Comfort for the budget form: plate and part autocomplete, warnings,
// internal margin per part and the live total. The server recalculates and
// validates everything on «Revisar» and «Emitir»; nothing here decides.
(function () {
  const review = document.querySelector("[data-budget-review]");
  if (review) {
    // A double click sends a single request; the server is idempotent anyway.
    review.addEventListener("submit", (event) => {
      if (event.submitter && event.submitter.matches("[data-issue]")) {
        if (review.dataset.sent) event.preventDefault();
        review.dataset.sent = "1";
      }
    });
    window.addEventListener("pageshow", () => { delete review.dataset.sent; });
    document.getElementById("budget-document-heading").focus();
  }

  const form = document.querySelector("[data-budget-editor]");
  if (!form) return;
  let dirty = false;  // nothing is saved until the budget is issued
  const readJSON = (id) => JSON.parse(document.getElementById(id).textContent);
  const vehicles = readJSON("editor-vehicles");
  const previousPlates = readJSON("editor-previous-plates");
  const catalog = new Map(readJSON("editor-catalog").map((part) => [part.key, part]));
  const money = (value) => "ARS " + value.toLocaleString("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const normalizePlate = (value) => value.toUpperCase().replace(/[^A-Z0-9]/g, "");
  const normalizeName = (value) => value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().trim().replace(/\s+/g, " ");
  // Calculate in cents so the live sum and margin do not accumulate rounding error.
  const parsePrice = (value) => {
    const text = value.trim().replace(",", ".");
    const amount = Number(text);
    return /^\+?(?:\d+(?:\.\d{0,2})?|\.\d{1,2})$/.test(text) && amount <= 9999999999.99
      ? Math.round(amount * 100) : null;
  };
  const parseQuantity = (value) => /^\+?\d+$/.test(value.trim()) && Number(value) > 0 && Number(value) <= 2147483647
    ? Number(value) : null;

  // --- vehicle ------------------------------------------------------------------------------------------
  const plate = form.querySelector("[data-plate]");
  const status = form.querySelector("[data-vehicle-status]");
  const registeredOnly = form.querySelector("[data-registered-only]");
  const banner = form.querySelector("[data-vehicle-banner]");
  const fields = [...form.querySelectorAll("[data-vehicle-field]")];
  const changeVehicle = form.querySelector("[data-change-vehicle]");
  const plateLocked = plate.readOnly;
  const duplicating = form.dataset.mode === "duplicate";
  const labelOf = (field) => form.querySelector(`label[for="${field.id}"]`).firstChild.textContent.trim();
  const shown = (field, value) => (field.tagName === "SELECT"
    ? ([...field.options].find((option) => option.value === value) || { text: value }).text
    : value);
  let registered = vehicles[normalizePlate(plate.value)] || null;
  const plateLoad = form.querySelector("[data-plate-load]");
  const previousPrompt = form.querySelector("[data-previous-plate]");
  const releasedPreviousPlateId = form.elements.released_previous_plate_id;
  const seenPreviousPlateId = form.elements.seen_previous_plate_id;
  if (plateLoad) plateLoad.hidden = true;

  function refreshVehicle() {
    const changed = [];
    fields.forEach((field) => {
      const note = form.querySelector(`[data-vehicle-note="${field.dataset.vehicleField}"]`);
      const before = registered ? registered[field.dataset.vehicleField] || "" : "";
      const after = field.value.trim();
      note.textContent = "";
      if (!registered || before === after) return;
      if (before) {
        changed.push(labelOf(field).toLowerCase());
        const warning = document.createElement("span");
        warning.className = "editor-warning";
        warning.textContent = `⚠ Cambiaste un dato registrado (antes: ${shown(field, before)})`;
        note.append(warning);
      } else {
        note.textContent = "Se agregará al vehículo";
      }
    });
    if (changed.length) {
      const text = `⚠ Cambiaste ${changed.length === 1 ? "un dato registrado" : `${changed.length} datos registrados`} `
        + `del vehículo ${registered.plate} (${changed.join(", ")}). Al emitir, la ficha del vehículo queda con los datos nuevos; los PDF ya emitidos no cambian.`;
      if (banner.firstElementChild?.textContent !== text) {
        const message = document.createElement("p");
        message.className = "editor-banner";
        message.textContent = text;
        banner.replaceChildren(message);
      }
    } else if (banner.firstElementChild) {
      banner.replaceChildren();
    }
  }

  function choosePlate() {
    const normalized = normalizePlate(plate.value);
    const found = vehicles[normalized] || null;
    const previous = previousPlates[normalized];
    if (releasedPreviousPlateId.value !== String(previous?.id)) releasedPreviousPlateId.value = "";
    const pending = previous && !releasedPreviousPlateId.value;
    seenPreviousPlateId.value = pending ? previous.id : "";
    previousPrompt.hidden = !pending;
    previousPrompt.querySelector("[data-previous-question]").textContent = pending ? previous.question : "";
    if (found !== registered) {
      registered = found;
      if (found || duplicating || pending) {
        fields.forEach((field) => { field.value = found?.[field.dataset.vehicleField] || ""; });
      }
    }
    plate.readOnly = !duplicating && Boolean(registered);
    if (registered) plate.value = registered.plate;
    changeVehicle.hidden = !registered;
    registeredOnly.hidden = !registered;
    if (registered) registeredOnly.querySelector("a").href = registered.edit_url;
    status.innerHTML = registered
      ? "<strong>Vehículo registrado.</strong> Puedes actualizar sus datos; se avisa si cambias uno."
      : pending ? "La búsqueda encontró una patente anterior."
      : plate.value.trim()
        ? "<strong>Vehículo nuevo:</strong> se registra al emitir el presupuesto."
        : "Escribe la patente: si ya está registrada se completan sus datos.";
    refreshVehicle();
  }

  if (!plateLocked) plate.addEventListener("change", choosePlate);
  changeVehicle?.addEventListener("click", () => {
    plate.value = "";
    fields.forEach((field) => { field.value = ""; });
    choosePlate();
    plate.focus();
    dirty = true;
  });
  fields.forEach((field) => field.addEventListener(field.tagName === "SELECT" ? "change" : "input", refreshVehicle));

  // --- parts and total ----------------------------------------------------------------------------------
  const rows = form.querySelector("[data-rows]");
  const template = form.querySelector("[data-row-template]");
  const labor = form.querySelector("[data-labor]");
  const valueOf = (row, name) => row.querySelector(`[data-row-field="${name}"]`).value;

  // Only fixed text and formatted numbers go into the HTML, never what the operator typed.
  function rowInfo(row, price) {
    const name = valueOf(row, "description");
    if (!name.trim()) return "";
    const part = catalog.get(normalizeName(name));
    if (!part) return '<span class="editor-new">No está en el catálogo: se agregará al emitir</span>';
    const sale = parsePrice(part.sale);
    const purchase = parsePrice(part.purchase || "");
    const bits = [];
    if (!purchase) {
      bits.push("<span>Sin precio de compra</span>");
    } else if (price === null) {
      bits.push(`<span>Precio de compra ${money(purchase / 100)}</span>`);
    } else {
      const amount = price - purchase;
      const loss = amount < 0;
      const percent = Math.sign(amount) * Math.round(Math.abs(amount * 100) / purchase);
      bits.push(`<span${loss ? ' class="editor-loss"' : ""}>${loss ? "Pérdida" : "Margen"} ${money(amount / 100)} `
        + `(${percent} %) · compra ${money(purchase / 100)}</span>`);
    }
    bits.push(price !== null && price !== sale
      ? `<span class="editor-warning">Catálogo ${money(sale / 100)} → se actualizará a ${money(price / 100)}</span>`
      : `<span>Precio de catálogo ${money(sale / 100)}</span>`);
    return bits.join(" · ");
  }

  function refreshTotals() {
    let parts = 0;
    rows.querySelectorAll("[data-row]").forEach((row, index) => {
      row.querySelectorAll("[data-row-number]").forEach((number) => { number.textContent = index + 1; });
      const quantity = parseQuantity(valueOf(row, "quantity"));
      const price = parsePrice(valueOf(row, "unit_price"));
      const subtotal = quantity !== null && price !== null ? quantity * price : null;
      if (subtotal !== null) parts += subtotal;
      row.querySelector("[data-row-subtotal]").textContent = subtotal === null ? "—" : money(subtotal / 100);
      row.querySelector("[data-row-info]").innerHTML = rowInfo(row, price);
      const original = row.querySelector("[data-original-part]");
      if (original) original.hidden = normalizeName(valueOf(row, "description")) !== original.dataset.originalPart;
    });
    const laborAmount = parsePrice(labor.value) || 0;
    form.querySelector('[data-total="parts"]').textContent = money(parts / 100);
    form.querySelector('[data-total="labor"]').textContent = money(laborAmount / 100);
    form.querySelector('[data-total="total"]').textContent = money((parts + laborAmount) / 100);
  }

  // Picking a catalog part fills its sale price; the operator can still change it.
  function choosePart(input) {
    const row = input.closest("[data-row]");
    const part = catalog.get(normalizeName(input.value));
    const previous = catalog.get(input.dataset.catalogKey);
    const price = row.querySelector('[data-row-field="unit_price"]');
    if (part && part !== previous) price.value = part.sale;
    if (!part && previous && parsePrice(price.value) === parsePrice(previous.sale)) price.value = "";
    input.dataset.catalogKey = part?.key || "";
    refreshTotals();
  }
  const partSelector = '[data-row-field="description"]';
  rows.querySelectorAll(partSelector).forEach((input) => {
    input.dataset.catalogKey = catalog.get(normalizeName(input.value))?.key || "";
  });
  rows.addEventListener("change", (event) => {
    if (event.target.matches(partSelector)) choosePart(event.target);
  });
  rows.addEventListener("input", refreshTotals);
  labor.addEventListener("input", refreshTotals);

  form.querySelector("[data-add-row]").addEventListener("click", () => {
    rows.append(template.content.cloneNode(true));
    refreshTotals();
    rows.lastElementChild.querySelector('[data-row-field="description"]').focus();
  });
  rows.addEventListener("click", (event) => {
    const remove = event.target.closest("[data-remove-row]");
    if (!remove) return;
    const row = remove.closest("[data-row]");
    const next = row.nextElementSibling || row.previousElementSibling;
    row.remove();
    refreshTotals();
    (next ? next.querySelector("[data-remove-row]") : form.querySelector("[data-add-row]")).focus();
    dirty = true;
  });

  // --- leaving without issuing ----------------------------------------------------------------------------
  form.addEventListener("input", () => { dirty = true; });
  form.addEventListener("submit", () => {
    if (!plateLocked && document.activeElement === plate) choosePlate();
    if (document.activeElement.matches(partSelector)) choosePart(document.activeElement);
    dirty = false;
  });
  window.addEventListener("beforeunload", (event) => {
    if (dirty) event.preventDefault();
  });

  const errors = document.getElementById("editor-errors");
  if (errors) errors.focus();
  if (plateLocked) refreshVehicle();
  else choosePlate();
  refreshTotals();
})();
