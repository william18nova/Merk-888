(() => {
  "use strict";

  const rawData = document.getElementById("retiro-data");
  const DATA = rawData ? JSON.parse(rawData.textContent || "{}") : {};

  const POS_AGENT_URL = (window.POS_AGENT_URL || "http://127.0.0.1:8787").replace(/\/+$/, "");
  const POS_AGENT_TOKEN = (window.POS_AGENT_TOKEN || "").trim();
  const PRINT_WIDTH = DATA.print_width_chars === 32 ? 32 : 48;
  const PRINT_FEED_LINES = PRINT_WIDTH === 32 ? 4 : 13;
  const PRINT_AUTO_CUT = DATA.print_auto_cut !== false;
  const ESCPOS_FULL_CUT_COMMAND = "\x1d\x56\x41\x00";

  const UNIT = 50;
  const DENOMS = [
    { key: "b100000", value: 100000, label: "Billete $100.000", unit: "billete", withdrawCost: 8 },
    { key: "b50000", value: 50000, label: "Billete $50.000", unit: "billete", reserve: 1, withdrawCost: 16 },
    { key: "b20000", value: 20000, label: "Billete $20.000", unit: "billete", reserve: 2, withdrawCost: 24 },
    { key: "b10000", value: 10000, label: "Billete $10.000", unit: "billete", reserve: 5, withdrawCost: 34 },
    { key: "b5000", value: 5000, label: "Billete $5.000", unit: "billete", reserve: 1, withdrawCost: 90 },
    { key: "b2000", value: 2000, label: "Billete $2.000", unit: "billete", reserve: 1, withdrawCost: 130 },
    { key: "m1000", value: 1000, label: "Moneda $1.000", unit: "moneda", reserve: 1, withdrawCost: 160 },
    { key: "m500", value: 500, label: "Moneda $500", unit: "moneda", reserve: 1, withdrawCost: 190 },
    { key: "m200", value: 200, label: "Moneda $200", unit: "moneda", reserve: 1, withdrawCost: 230 },
    { key: "m100", value: 100, label: "Moneda $100", unit: "moneda", reserve: 1, withdrawCost: 260 },
    { key: "m50", value: 50, label: "Moneda $50", unit: "moneda", reserve: 1, withdrawCost: 300 },
    { key: "pack_monedas", value: 10000, label: "Paquete monedas", unit: "paquete", locked: true },
    { key: "pack_m50", value: 2000, label: "Paquete monedas de 50", unit: "paquete", locked: true },
  ];

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const denomInputs = $("#denomInputs");
  const retiroRows = $("#retiroRows");
  const baseInput = $("#base_final");
  const totalContadoEl = $("#totalContado");
  const baseFinalEl = $("#baseFinal");
  const retiroSugeridoEl = $("#retiroSugerido");
  const quedaCajaEl = $("#quedaCaja");
  const planNoteEl = $("#planNote");
  const ticketPreview = $("#ticketPreview");
  const btnPrint = $("#btnPrint");
  const printStatus = $("#printStatus");
  const btnPrintLabel = $("#btnPrintLabel");

  let currentPlan = null;
  let hasDenominationDetail = false;
  let printing = false;

  function money(v) {
    const n = Number.isFinite(Number(v)) ? Number(v) : 0;
    return n.toLocaleString("es-CO", {
      style: "currency",
      currency: "COP",
      maximumFractionDigits: 0,
    });
  }

  function plainMoney(v) {
    const n = Number.isFinite(Number(v)) ? Number(v) : 0;
    return `$${Math.round(n).toLocaleString("es-CO")}`;
  }

  function paymentMoney(value) {
    const n = num(value);
    return `$${n.toLocaleString("es-CO", {
      minimumFractionDigits: Number.isInteger(n) ? 0 : 2,
      maximumFractionDigits: 2,
    })}`;
  }

  function num(v) {
    const n = Number(String(v ?? "").replace(",", ".").trim());
    return Number.isFinite(n) ? n : 0;
  }

  function intVal(v) {
    const n = Math.floor(num(v));
    return n > 0 ? n : 0;
  }

  function denomsKey() {
    return `tc_retiro_denoms_${DATA.turno_id || ""}`;
  }

  function storedDenomPayload() {
    try {
      const raw = sessionStorage.getItem(denomsKey());
      if (!raw) return null;
      const payload = JSON.parse(raw);
      if (!payload || typeof payload !== "object") return null;
      if ((payload.attempt || "") !== (DATA.cierre_intento || "")) return null;
      if (Date.now() - (payload.ts || 0) > 24 * 3600 * 1000) return null;
      return payload;
    } catch {
      return null;
    }
  }

  function applyStoredCounts() {
    const payload = storedDenomPayload();
    const counts = payload?.counts;
    if (!counts || typeof counts !== "object") return;
    if (DENOMS.some(d => !Number.isSafeInteger(Number(counts[d.key] || 0)) || Number(counts[d.key] || 0) < 0)) return;
    if (Math.abs(totalFromCounts(counts) - num(DATA.efectivo_real)) > 0.01) return;
    hasDenominationDetail = true;
    DENOMS.forEach((d) => {
      const input = $(`[data-denom='${d.key}']`);
      if (input) input.value = String(intVal(counts[d.key] || 0));
    });
  }

  function printableText(text) {
    // Los conceptos se imprimen en modo RAW: solo el código de impresión agrega comandos.
    return String(text ?? "").replace(/[\p{Cc}\p{Cf}]/gu, " ");
  }

  function wrapLines(text) {
    let remaining = Array.from(printableText(text).trimEnd());
    const lines = [];
    while (remaining.length > PRINT_WIDTH) {
      const space = remaining.lastIndexOf(" ", PRINT_WIDTH);
      const end = space > 0 ? space : PRINT_WIDTH;
      lines.push(remaining.slice(0, end).join(""));
      remaining = remaining.slice(end);
      while (remaining[0] === " ") remaining.shift();
    }
    lines.push(remaining.join(""));
    return lines;
  }

  function line(text) {
    return wrapLines(text).join("\n");
  }

  function lr(left, right) {
    const lines = wrapLines(left);
    const last = lines.pop();
    right = printableText(right);
    const spaces = PRINT_WIDTH - Array.from(last).length - Array.from(right).length;
    if (spaces > 0) lines.push(last + " ".repeat(spaces) + right);
    else lines.push(last, right.padStart(PRINT_WIDTH));
    return lines.join("\n");
  }

  function plural(unit, count) {
    return count === 1 ? unit : `${unit}s`;
  }

  function readCounts() {
    const counts = {};
    DENOMS.forEach((d) => {
      counts[d.key] = intVal($(`[data-denom='${d.key}']`)?.value || 0);
    });
    return counts;
  }

  function totalFromCounts(counts) {
    return DENOMS.reduce((acc, d) => acc + (counts[d.key] || 0) * d.value, 0);
  }

  function reserveCounts(counts) {
    const reserved = {};
    DENOMS.forEach((d) => {
      if (d.locked) {
        reserved[d.key] = counts[d.key] || 0;
      } else {
        reserved[d.key] = Math.min(counts[d.key] || 0, d.reserve || 0);
      }
    });
    return reserved;
  }

  function withdrawableCounts(counts) {
    const out = {};
    DENOMS.forEach((d) => {
      out[d.key] = d.locked ? 0 : (counts[d.key] || 0);
    });
    return out;
  }

  function subtractCounts(a, b) {
    const out = {};
    DENOMS.forEach((d) => {
      out[d.key] = Math.max(0, (a[d.key] || 0) - (b[d.key] || 0));
    });
    return out;
  }

  function emptyCounts() {
    const out = {};
    DENOMS.forEach((d) => { out[d.key] = 0; });
    return out;
  }

  function solveWithdrawal(availableCounts, targetAmount) {
    const targetUnits = Math.max(0, Math.floor(targetAmount / UNIT));
    const out = emptyCounts();
    if (targetUnits <= 0) {
      return { amount: 0, pieces: 0, counts: out, exact: true };
    }

    const maxStates = 300000;
    if (targetUnits > maxStates) {
      let remaining = targetAmount;
      let amount = 0;
      let pieces = 0;
      DENOMS.forEach((d) => {
        const take = Math.min(availableCounts[d.key] || 0, Math.floor(remaining / d.value));
        out[d.key] = take;
        amount += take * d.value;
        pieces += take;
        remaining -= take * d.value;
      });
      return { amount, pieces, counts: out, exact: amount === Math.floor(targetAmount / UNIT) * UNIT };
    }

    const INF = 1_000_000_000;
    const dp = new Int32Array(targetUnits + 1);
    const pieceDp = new Int32Array(targetUnits + 1);
    const prevAmount = new Int32Array(targetUnits + 1);
    const prevDenom = new Int16Array(targetUnits + 1);
    const prevCount = new Int32Array(targetUnits + 1);
    dp.fill(INF);
    pieceDp.fill(INF);
    prevAmount.fill(-1);
    prevDenom.fill(-1);
    dp[0] = 0;
    pieceDp[0] = 0;

    DENOMS.forEach((d, denomIndex) => {
      let count = availableCounts[d.key] || 0;
      let batch = 1;
      while (count > 0) {
        const use = Math.min(batch, count);
        const amountUnits = (d.value / UNIT) * use;
        const cost = (d.withdrawCost || 100) * use;
        for (let a = targetUnits; a >= amountUnits; a -= 1) {
          const candidate = dp[a - amountUnits] + cost;
          const candidatePieces = pieceDp[a - amountUnits] + use;
          if (candidate < dp[a] || (candidate === dp[a] && candidatePieces < pieceDp[a])) {
            dp[a] = candidate;
            pieceDp[a] = candidatePieces;
            prevAmount[a] = a - amountUnits;
            prevDenom[a] = denomIndex;
            prevCount[a] = use;
          }
        }
        count -= use;
        batch *= 2;
      }
    });

    let best = targetUnits;
    while (best > 0 && dp[best] >= INF) best -= 1;
    const bestUnits = best;
    while (best > 0) {
      const idx = prevDenom[best];
      const used = prevCount[best];
      if (idx < 0 || used <= 0) break;
      out[DENOMS[idx].key] += used;
      best = prevAmount[best];
    }

    return {
      amount: bestUnits * UNIT,
      pieces: pieceDp[bestUnits] >= INF ? 0 : pieceDp[bestUnits],
      counts: out,
      exact: bestUnits === targetUnits,
    };
  }

  function choosePlan(counts, target) {
    const reserved = reserveCounts(counts);
    const availableWithReserve = withdrawableCounts(subtractCounts(counts, reserved));
    const protectedPlan = solveWithdrawal(availableWithReserve, target);
    return { ...protectedPlan, relaxedReserve: false, reserved };
  }

  function buildInputs() {
    if (!denomInputs) return;
    denomInputs.innerHTML = DENOMS.map((d) => `
      <div class="cr-denom">
        <label for="${d.key}">
          <span>${d.label}</span>
          <strong>${plainMoney(d.value)}</strong>
        </label>
        <input id="${d.key}" data-denom="${d.key}" type="number" min="0" step="1" inputmode="numeric" value="0" readonly>
      </div>
    `).join("");
  }

  function renderPlan(plan, counts, total, base) {
    const rows = DENOMS.map((d) => {
      const available = counts[d.key] || 0;
      const take = plan.counts[d.key] || 0;
      const left = Math.max(0, available - take);
      return `
        <tr>
          <td>${d.label}</td>
          <td class="num">${available}</td>
          <td class="num"><b>${take}</b></td>
          <td class="num">${left}</td>
          <td class="num">${money(take * d.value)}</td>
        </tr>
      `;
    }).join("");
    if (retiroRows) retiroRows.innerHTML = rows;

    const remaining = total - plan.amount;
    if (totalContadoEl) totalContadoEl.textContent = money(total);
    if (baseFinalEl) baseFinalEl.textContent = money(base);
    if (retiroSugeridoEl) retiroSugeridoEl.textContent = money(plan.amount);
    if (quedaCajaEl) quedaCajaEl.textContent = money(remaining);

    let note = "";
    if (total < base) {
      note = "El efectivo contado es menor que la base indicada.";
    } else if (remaining > base) {
      note = `Quedan ${money(remaining - base)} por encima de la base porque no hay una combinacion exacta con las denominaciones disponibles.`;
    }
    if (planNoteEl) planNoteEl.textContent = note;

    currentPlan = { ...plan, removeCounts: plan.counts, availableCounts: counts, total, base, remaining };
    if (ticketPreview) ticketPreview.textContent = buildTicket(currentPlan);
  }

  function recalc() {
    if (!hasDenominationDetail) {
      currentPlan = null;
      if (denomInputs) denomInputs.hidden = true;
      if (baseInput) baseInput.readOnly = true;
      const label = document.querySelector("label[for='base_final']");
      if (label) label.textContent = "Base de apertura";
      if (baseFinalEl?.previousElementSibling) baseFinalEl.previousElementSibling.textContent = "Base de apertura";
      if (totalContadoEl) totalContadoEl.textContent = money(DATA.efectivo_real);
      if (baseFinalEl) baseFinalEl.textContent = money(DATA.base_apertura);
      if (retiroSugeridoEl) retiroSugeridoEl.textContent = "—";
      if (quedaCajaEl) quedaCajaEl.textContent = "—";
      if (planNoteEl) planNoteEl.textContent = "Este navegador no tiene el detalle de billetes del cierre. Se imprimirá el resumen guardado, sin inventar un retiro por denominaciones.";
      if (retiroRows) retiroRows.innerHTML = '<tr><td colspan="5">Detalle de denominaciones no disponible en este navegador.</td></tr>';
      if (ticketPreview) ticketPreview.textContent = buildTicket(null);
      return;
    }
    const counts = readCounts();
    const total = totalFromCounts(counts);
    const base = Math.max(0, num(baseInput?.value || 0));
    const target = Math.max(0, total - base);
    const plan = choosePlan(counts, target);
    renderPlan(plan, counts, total, base);
  }

  function medioLines() {
    const medios = Array.isArray(DATA.medios) ? DATA.medios : [];
    return medios
      .map((m) => lr(`  ${m.label}:`, plainMoney(m.vendido || 0)));
  }

  function declaredPaymentLines() {
    const total = num(DATA.facturas_pagadas);
    const details = DATA.pagos_cierre;
    const payments = details?.disponible && Array.isArray(details.pagos) ? details.pagos : [];
    const lines = [lr("Facturas pagadas:", paymentMoney(total))];
    if (payments.length) {
      lines.push(line("Pagos declarados por el cajero:"));
      payments.forEach(({ nombre, monto }, index) => {
        lines.push(lr(`${index + 1}. ${nombre}:`, paymentMoney(monto)));
      });
    } else if (total > 0) {
      lines.push(line("Detalle de pagos no disponible."));
    } else {
      lines.push(line("No se declararon pagos."));
    }
    return lines;
  }

  function retiroLines(plan) {
    const lines = [];
    const removeCounts = plan.removeCounts || plan.counts || {};
    const availableCounts = plan.availableCounts || {};
    DENOMS.forEach((d) => {
      const take = removeCounts[d.key] || 0;
      if (!take) return;
      const all = take === (availableCounts[d.key] || 0);
      const action = all ? "Saca todos" : "Saca";
      lines.push(lr(`${action} ${take} x ${plainMoney(d.value)}`, plainMoney(take * d.value)));
    });
    return lines.length ? lines : [line("No se recomienda retirar efectivo.")];
  }

  function lockedLines(plan) {
    const lines = [];
    const availableCounts = plan?.availableCounts || {};
    DENOMS.forEach((d) => {
      if (!d.locked) return;
      const count = availableCounts[d.key] || 0;
      if (!count) return;
      lines.push(lr(`  ${d.label}: ${count} x ${plainMoney(d.value)}`, plainMoney(count * d.value)));
    });
    return lines;
  }

  function buildTicket(plan) {
    plan = plan || currentPlan;
    const out = [];
    const divider = "-".repeat(PRINT_WIDTH);
    out.push(line("MERK888"));
    out.push(line("CIERRE DE TURNO"));
    out.push(divider);
    out.push(lr("Turno:", `#${DATA.turno_id || ""}`));
    out.push(line(`Punto: ${DATA.puntopago || ""}`));
    out.push(line(`Cajero: ${DATA.cajero || ""}`));
    out.push(line(`Inicio: ${DATA.inicio || ""}`));
    out.push(line(`Fin: ${DATA.fin || ""}`));
    out.push(divider);
    out.push(lr(Number(DATA.ptm?.neto_caja) ? "Neto reconocido (con PTM):" : "Ventas totales:", plainMoney(DATA.ventas_total_vendido || DATA.ventas_total || 0)));
    out.push(line(Number(DATA.ptm?.neto_caja) ? "Reconocido por medio:" : "Vendido por medio:"));
    out.push(...medioLines());
    out.push(...declaredPaymentLines());
    if (DATA.ptm?.cantidad) {
      out.push(lr("PTM transacciones:", String(DATA.ptm.cantidad)));
      out.push(lr("PTM declaradas:", String(DATA.ptm.declarado ?? "-")));
      out.push(lr("PTM entradas:", plainMoney(DATA.ptm.recargas)));
      out.push(lr("PTM retiros:", plainMoney(DATA.ptm.retiros)));
      out.push(lr("PTM aplicado a esta caja:", plainMoney(DATA.ptm.neto_caja ?? DATA.ptm.neto)));
    }
    if (DATA.bolsa_ptm?.activa) {
      out.push(line("BOLSA PTM SEPARADA DE CAJA"));
      for (const item of DATA.bolsa_ptm.incidencias || []) {
        out.push(lr(`Faltante PTM #${item.id}:`, plainMoney(item.faltante)));
        out.push(line(`Estado: ${item.estado}`));
        for (const p of item.participantes || []) out.push(line(`Turno #${p.turno}: ${p.nombre}`));
      }
      out.push(line("Incidencia compartida, no duplicada."));
      out.push(line("No incluida en deuda normal de caja."));
    }
    out.push(lr("Efectivo fisico:", plainMoney(DATA.efectivo_real || 0)));
    out.push(divider);
    if (!hasDenominationDetail || !plan) {
      out.push(lr("Base de apertura:", plainMoney(DATA.base_apertura || 0)));
      out.push(line("Detalle de denominaciones no disponible."));
      out.push(line("No se calcula un retiro sin ese detalle."));
      out.push("", "");
      return out.join("\n");
    }
    out.push(lr("Base a dejar:", plainMoney(plan.base || 0)));
    out.push(lr("Total contado:", plainMoney(plan.total || 0)));
    out.push(lr("Retiro:", plainMoney(plan.amount || 0)));
    out.push(lr("Queda caja:", plainMoney(plan.remaining || 0)));
    out.push(divider);
    out.push(line("Denominaciones a sacar:"));
    out.push(...retiroLines(plan));
    const paquetes = lockedLines(plan);
    if (paquetes.length) {
      out.push(divider);
      out.push(line("Paquetes que quedan en caja:"));
      out.push(...paquetes);
    }
    out.push("");
    out.push("");
    return out.join("\n");
  }

  function showPrintStatus(state, message, buttonText) {
    if (printStatus) { printStatus.dataset.state = state; printStatus.textContent = message; }
    if (btnPrintLabel && buttonText) btnPrintLabel.textContent = buttonText;
  }

  const printKey = () => `tc_retiro_print_${DATA.turno_id}${DATA.cierre_intento ? `_${DATA.cierre_intento}` : ""}`;
  function storedPrintState() {
    try { return JSON.parse(localStorage.getItem(printKey()) || "null"); } catch { return null; }
  }
  function savePrintState(state) {
    try {
      if (window.NovaStorage) window.NovaStorage.safeSet(printKey(), JSON.stringify({state, ts: Date.now()}));
      else localStorage.setItem(printKey(), JSON.stringify({state, ts: Date.now()}));
      return true;
    } catch { return false; }
  }

  async function sendTicket(text) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 8000);
    try {
      const feed = "\n".repeat(PRINT_FEED_LINES);
      // Mismo contrato RAW de Generar venta; el agente no debe agregar otro corte.
      const body = JSON.stringify({
        text: text.trimEnd() + feed + (PRINT_AUTO_CUT ? ESCPOS_FULL_CUT_COMMAND : ""),
        cut: PRINT_AUTO_CUT,
        cut_command_embedded: PRINT_AUTO_CUT,
      });
      const response = await fetch(`${POS_AGENT_URL}/print`, {
        method: "POST",
        keepalive: new TextEncoder().encode(body).length <= 64 * 1024,
        headers: {
          "Content-Type": "application/json",
          "X-Pos-Agent-Token": POS_AGENT_TOKEN,
        },
        body,
        signal: ctrl.signal,
      });
      const result = await response.json().catch(() => null);
      if (!response.ok || result?.success === false || result?.ok === false) {
        const error = new Error("El servicio de impresión rechazó la solicitud. Revisa el agente y la impresora antes de reintentar.");
        error.rejected = true;
        throw error;
      }
    } finally {
      clearTimeout(timer);
    }
  }

  async function printCurrent({ automatic = false } = {}) {
    if (printing || !DATA.turno_id) return;
    printing = true;
    if (btnPrint) btnPrint.disabled = true;
    if (baseInput) baseInput.disabled = true;
    try {
      const run = async () => {
        const previous = storedPrintState();
        if (automatic && previous?.state === "sent") {
          showPrintStatus("success", "La tirilla de este turno ya se envió desde este navegador. Puedes reimprimirla si necesitas otra copia.", "Reimprimir tirilla");
          return;
        }
        if (automatic && ["pending", "uncertain"].includes(previous?.state)) {
          showPrintStatus("uncertain", "Hay un envío anterior sin confirmar. Revisa si la tirilla salió antes de reintentar, para no imprimirla dos veces.", "Reintentar impresión");
          return;
        }
        if (!POS_AGENT_TOKEN) {
          showPrintStatus("error", "No se pudo imprimir automáticamente: falta configurar el agente de impresión de este equipo. La tirilla sigue disponible abajo.", "Reintentar impresión");
          return;
        }
        if (!savePrintState("pending") && automatic) {
          showPrintStatus("error", "El navegador no permite guardar el control de impresión. Puedes enviar la tirilla con el botón Imprimir.", "Imprimir tirilla");
          return;
        }
        recalc();
        const text = buildTicket(currentPlan);
        showPrintStatus("pending", "Enviando la tirilla a la impresora…", "Enviando…");
        try {
          await sendTicket(text);
          savePrintState("sent");
          showPrintStatus("success", "Tirilla enviada a la impresora. Puedes consultar el retiro o finalizar cuando termines.", "Reimprimir tirilla");
        } catch (error) {
          savePrintState(error.rejected ? "failed" : "uncertain");
          showPrintStatus(error.rejected ? "error" : "uncertain", error.rejected ? error.message : "No se pudo confirmar la impresión. Revisa si la tirilla salió y que el agente esté abierto antes de reintentar. El detalle del cierre se conservó.", "Reintentar impresión");
        }
      };
      if (navigator.locks?.request) {
        await navigator.locks.request(`nova:retiro-print:${DATA.turno_id}`, {ifAvailable: true}, async lock => {
          if (lock) await run();
          else showPrintStatus("pending", "Otra pestaña está enviando la tirilla de este turno. No se enviará una copia adicional automáticamente.", "Reimprimir tirilla");
        });
      } else await run();
    } finally {
      printing = false;
      if (btnPrint) btnPrint.disabled = false;
      if (baseInput) baseInput.disabled = false;
    }
  }

  buildInputs();
  applyStoredCounts();
  if (baseInput && !baseInput.value) {
    baseInput.value = String(Math.max(0, Math.round(num(DATA.base_apertura || 0))));
  }
  recalc();

  baseInput?.addEventListener("input", () => {
    recalc();
    if (storedPrintState()?.state === "sent") showPrintStatus("pending", "Cambiaste la base después de imprimir. Imprime otra tirilla si deseas incluir este cambio.", "Imprimir cambios");
  });
  denomInputs?.addEventListener("input", (event) => {
    const target = event.target;
    if (target && target.matches("input[data-denom]")) {
      if (num(target.value) < 0) target.value = "0";
      recalc();
    }
  });
  btnPrint?.addEventListener("click", () => { void printCurrent(); });
  // Al llegar desde el cierre, el conteo y la vista previa ya están preparados.
  requestAnimationFrame(() => { void printCurrent({automatic: true}); });
})();
