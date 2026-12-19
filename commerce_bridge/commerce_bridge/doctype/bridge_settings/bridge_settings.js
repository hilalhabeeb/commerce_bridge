frappe.ui.form.on("Bridge Settings", {
  refresh(frm) {
    const panel = frm.fields_dict.dashboard.$wrapper;
    function render(data) {
      panel.empty();
      const header = $('<div class="row mb-3">').appendTo(panel);
      for (const [label, value] of [
        ["Orders scanned", data.orders], ["Linked & unlinked SKUs", data.products],
        ["Stock holds", data.holds.length], ["Report entries", data.rows.length]
      ]) {
        const tile = $('<div class="col-sm-3">').appendTo(header);
        $('<div class="text-muted small">').text(__(label)).appendTo(tile);
        $('<h3>').text(value).appendTo(tile);
      }
      $('<strong>').text(data.mode === "preview" ? __("Preview only") :
        __("Last sync") + " · " + (frm.doc.last_run || "")).appendTo(panel);
      if (data.holds.length) $('<p>').text(__("Stock on hold") + " · " + data.holds.join(", ")).appendTo(panel);
      const filter = $('<input type="search" class="form-control my-2">')
        .attr("placeholder", __("Filter by SKU, order or issue")).appendTo(panel);
      const table = $('<table class="table table-sm">').appendTo(
        $('<div style="max-height:360px;overflow:auto">').appendTo(panel));
      function draw() {
        const term = filter.val().toLowerCase();
        table.empty();
        const matches = data.rows.filter(row => row.join(" ").toLowerCase().includes(term));
        for (const row of matches.slice(0, 250)) {
          const tr = $("<tr>").appendTo(table);
          row.forEach(cell => $("<td>").text(cell).appendTo(tr));
        }
        if (matches.length > 250) $("<caption>").text(__("Showing 250 matches. Filter to narrow the list.")).appendTo(table);
      }
      filter.on("input", draw);
      draw();
    }
    panel.empty();
    if (frm.doc.last_result) render(JSON.parse(frm.doc.last_result));
    else panel.text(__("Save the connection and preview a sync to see order and stock differences."));
    function call(method, args, done) {
      if (frm.is_dirty()) return frappe.msgprint(__("Save your settings first."));
      frappe.call({method: "commerce_bridge.sync." + method, args, freeze: true,
        callback: r => done(r.message)});
    }
    frm.add_custom_button(__("Test connection"), () => call("connect", {}, msg => frappe.msgprint(msg)));
    frm.add_custom_button(__("Preview"), () => call("run", {mode:"preview"}, render));
    frm.add_custom_button(__("Order reviews"), () => frappe.set_route("List","Bridge Order"));
    if (frm.doc.manual_sync) frm.add_custom_button(__("Sync / retry"), () =>
      frappe.confirm(__("Run a fresh scan and apply all enabled changes?"), () =>
        call("run", {mode:"apply"}, () => frm.reload_doc())));
  }
});
