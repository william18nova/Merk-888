// Impresora interceptada: nunca contacta el POS real, ni abre el cajón.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
let chromium;
try { ({chromium} = require("playwright")); } catch (_) {}

test("tirilla automática, reimpresión explícita y errores visibles sin perder el cierre", {skip: !chromium}, async () => {
  const data = {
    turno_id: 1576, cajero: "CAJERO DE PRUEBA", puntopago: "CAJA DE PRUEBA",
    inicio: "2026-09-10 07:00", fin: "2026-09-10 14:00",
    efectivo_real: 300000, base_apertura: 50000, facturas_pagadas: "20000.50",
    print_width_chars: 48, print_auto_cut: true,
    pagos_cierre: {disponible: true, pagos: [
      {nombre: "PROVEEDOR", monto: "17500.25"},
      {nombre: "COMPRA DE INSUMOS PARA LA SUCURSAL CON DESCRIPCIÓN LARGA Y ORDEN DE COMPRA <b>123</b>\x1d", monto: "2500.25"},
    ]},
    ventas_total: 270000, medios: [{label: "Efectivo", vendido: 270000}],
  };
  const cut = "\x1d\x56\x41\x00";
  const counts = {b100000: 2, b50000: 2};
  const source = fs.readFileSync(path.join(__dirname, "templates/turno_caja_retiro.html"), "utf8");
  const block = name => source.match(new RegExp(`{% block ${name} %}([\\s\\S]*?){% endblock %}`))[1];
  const render = (text, retiro = data) => text
    .replace('{{ retiro_data|json_script:"retiro-data" }}', `<script id="retiro-data" type="application/json">${JSON.stringify(retiro)}</script>`)
    .replace(/{% static '([^']+)' %}/g, "/static/$1")
    .replace(/{% url 'turno_caja' %}/g, "/turno_caja/")
    .replace(/{{[\s\S]*?}}/g, "PRUEBA")
    .replace(/{%[\s\S]*?%}/g, "");
  const appOrigin = "http://localhost";
  async function serveFixture(route) {
    const url = new URL(route.request().url());
    const assets = {
      "/static/javascript/turno_caja_retiro.js": "application/javascript",
      "/static/css/turno_caja_retiro.css": "text/css",
    };
    if (assets[url.pathname]) {
      return route.fulfill({
        contentType: assets[url.pathname],
        path: path.join(__dirname, url.pathname.slice(1)),
      });
    }
    const retiro = {...data};
    if (url.searchParams.has("legacy")) retiro.pagos_cierre = {disponible: false, pagos: []};
    if (url.searchParams.has("no-payments")) {
      retiro.facturas_pagadas = "0.00";
      retiro.pagos_cierre = {disponible: true, pagos: []};
    }
    if (url.searchParams.has("no-cut")) {
      retiro.print_width_chars = 32;
      retiro.print_auto_cut = false;
    }
    return route.fulfill({
      contentType: "text/html; charset=utf-8",
      body: `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">${render(block("extra_head"))}</head><body>${render(block("content"), retiro)}<script>window.POS_AGENT_URL='http://printer.test';window.POS_AGENT_TOKEN=${url.searchParams.has("no-token") ? "''" : "'test-token'"};</script><script src="/static/javascript/turno_caja_retiro.js"></script></body></html>`,
    });
  }
  let browser;
  try {
    browser = await chromium.launch({headless: true, ...(process.env.SALE_DRAFT_BROWSER_CHANNEL ? {channel: process.env.SALE_DRAFT_BROWSER_CHANNEL} : {})});
    const url = `${appOrigin}/turno_caja/retiro/1576/`;
    async function setup({detail = true, mode = "success"} = {}) {
      const context = await browser.newContext();
      const state = {mode, requests: [], errors: []};
      await context.route("https://**/*", route => route.abort());
      await context.route(`${appOrigin}/**`, serveFixture);
      await context.route("http://printer.test/**", async route => {
        state.requests.push({path: new URL(route.request().url()).pathname, body: route.request().postDataJSON()});
        if (state.mode === "network") return route.abort();
        await route.fulfill({status: state.mode === "rejected" ? 503 : 200, contentType: "application/json", body: JSON.stringify({success: state.mode !== "rejected"})});
      });
      if (detail) await context.addInitScript(({counts}) => {
        if (!sessionStorage.getItem("tc_retiro_denoms_1576")) sessionStorage.setItem("tc_retiro_denoms_1576", JSON.stringify({counts, ts: Date.now()}));
      }, {counts});
      const page = await context.newPage();
      page.on("pageerror", error => state.errors.push(error.message));
      return {context, page, state};
    }
    const first = await setup();
    await first.page.goto(url);
    await first.page.locator('#printStatus[data-state="success"]').waitFor();
    assert.equal(first.state.requests.length, 1);
    assert.equal(first.state.requests[0].path, "/print");
    const receipt = first.state.requests[0].body.text;
    assert.match(receipt, /Turno:\s+#1576/);
    assert.match(receipt, /Efectivo fisico:\s+\$300\.000/);
    assert.match(receipt, /Base a dejar:\s+\$50\.000/);
    assert.match(receipt, /Retiro:\s+\$250\.000/);
    assert.match(receipt, /Facturas pagadas:\s+\$20\.000,50/);
    assert.match(receipt, /1\. PROVEEDOR:\s+\$17\.500,25/);
    assert.match(receipt, /2\. COMPRA DE INSUMOS.*\n.*ORDEN DE COMPRA <b>123<\/b>\s*:\s+\$2\.500,25/);
    assert.equal(first.state.requests[0].body.cut, true);
    assert.equal(first.state.requests[0].body.cut_command_embedded, true);
    assert.ok(receipt.endsWith("\n".repeat(13) + cut));
    assert.equal(receipt.indexOf("\x1d"), receipt.length - cut.length, "Solo el comando final puede enviar controles RAW");
    const preview = await first.page.locator("#ticketPreview").textContent();
    assert.ok(preview.includes("<b>123</b>"), "El concepto se muestra como texto literal");
    assert.ok(!preview.includes(cut));
    assert.equal(await first.page.locator("#ticketPreview b").count(), 0);
    assert.equal(first.page.url(), url);
    assert.ok(await first.page.evaluate(() => sessionStorage.getItem("tc_retiro_denoms_1576")));
    await first.page.reload();
    await first.page.locator('#printStatus[data-state="success"]').waitFor();
    assert.equal(first.state.requests.length, 1, "F5 no debe imprimir otra copia");
    const another = await first.context.newPage();
    await another.goto(url);
    await another.locator('#printStatus[data-state="success"]').waitFor();
    assert.equal(first.state.requests.length, 1, "Otra pestaña no debe duplicar automáticamente");
    await another.close();
    await first.page.locator("#base_final").fill("100000");
    assert.equal(first.state.requests.length, 1, "Editar la base no imprime hasta pedirlo");
    assert.equal(await first.page.locator("#btnPrintLabel").innerText(), "Imprimir cambios");
    await first.page.locator("#btnPrint").click();
    await first.page.locator('#printStatus[data-state="success"]').waitFor();
    assert.equal(first.state.requests.length, 2);
    assert.match(first.state.requests[1].body.text, /Base a dejar:\s+\$100\.000/);
    assert.ok(first.state.requests[1].body.text.endsWith(cut));
    assert.match(first.state.requests[1].body.text, /1\. PROVEEDOR:\s+\$17\.500,25/);
    assert.deepEqual(first.state.errors, []);

    const failed = await setup({mode: "rejected"});
    await failed.page.goto(url);
    await failed.page.locator('#printStatus[data-state="error"]').waitFor();
    assert.equal(failed.page.url(), url);
    assert.equal(await failed.page.locator("#btnPrint").isEnabled(), true);
    assert.ok(await failed.page.evaluate(() => sessionStorage.getItem("tc_retiro_denoms_1576")));
    failed.state.mode = "success";
    await failed.page.locator("#btnPrint").click();
    await failed.page.locator('#printStatus[data-state="success"]').waitFor();
    assert.equal(failed.state.requests.length, 2);

    const uncertain = await setup({mode: "network"});
    await uncertain.page.goto(url);
    await uncertain.page.locator('#printStatus[data-state="uncertain"]').waitFor();
    await uncertain.page.reload();
    await uncertain.page.locator('#printStatus[data-state="uncertain"]').waitFor();
    assert.equal(uncertain.state.requests.length, 1, "No repetir un envío de resultado incierto");
    uncertain.state.mode = "success";
    await uncertain.page.locator("#btnPrint").click();
    await uncertain.page.locator('#printStatus[data-state="success"]').waitFor();
    assert.equal(uncertain.state.requests.length, 2);

    const missingToken = await setup();
    await missingToken.page.goto(`${url}?no-token=1`);
    await missingToken.page.locator('#printStatus[data-state="error"]').waitFor();
    assert.equal(missingToken.state.requests.length, 0);

    const oldTurn = await setup({detail: false});
    await oldTurn.page.goto(`${url}?legacy=1`);
    await oldTurn.page.locator('#printStatus[data-state="success"]').waitFor();
    const summary = oldTurn.state.requests[0].body.text;
    assert.match(summary, /Efectivo fisico:\s+\$300\.000/);
    assert.match(summary, /Detalle de denominaciones no disponible/);
    assert.match(summary, /Facturas pagadas:\s+\$20\.000,50\nDetalle de pagos no disponible\./);
    assert.doesNotMatch(summary, /Retiro:\s+\$0/);
    assert.equal(await oldTurn.page.locator("#totalContado").innerText(), "$ 300.000");
    assert.equal(await oldTurn.page.locator("#denomInputs").isVisible(), false);
    const noCut = await setup();
    await noCut.page.goto(`${url}?no-cut=1`);
    await noCut.page.locator('#printStatus[data-state="success"]').waitFor();
    const noCutBody = noCut.state.requests[0].body;
    assert.equal(noCutBody.cut, false);
    assert.equal(noCutBody.cut_command_embedded, false);
    assert.ok(!noCutBody.text.includes("\x1d"));
    assert.ok(noCutBody.text.split("\n").every(line => line.length <= 32));
    assert.match(noCutBody.text, /\$2\.500,25/);

    const noPayments = await setup();
    await noPayments.page.goto(`${url}?no-payments=1`);
    await noPayments.page.locator('#printStatus[data-state="success"]').waitFor();
    assert.match(noPayments.state.requests[0].body.text, /Facturas pagadas:\s+\$0\nNo se declararon pagos\./);

    for (const fixture of [first, failed, uncertain, missingToken, oldTurn, noCut, noPayments]) {
      assert.deepEqual(fixture.state.errors, []);
      assert.ok(fixture.state.requests.every(request => request.path === "/print"), "No abrir el cajón automáticamente");
      await fixture.context.close();
    }
  } finally {
    if (browser) await browser.close();
  }
});
