frappe.ui.form.on("Bridge Order", {
  refresh(frm) {
    if (frm.doc.state === "Review" && !frm.doc.reviewed) {
      frm.add_custom_button(__("Resolve review"), () =>
        frappe.confirm(__("Have you reconciled the order, stock and any credit note? This releases the stock hold on the next sync."), () =>
          frappe.call({method: "commerce_bridge.sync.resolve", args: {reference: frm.doc.name},
            callback: () => frm.reload_doc()})));
    }
  }
});
