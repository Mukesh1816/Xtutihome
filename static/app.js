const state = {
  products: [],
  categories: [],
  settings: {
    upi_id: "9810069119@upi",
    upi_payee_name: "Xtuti by Poonam Barman",
  },
  category: "All",
  search: "",
  sort: "featured",
  cart: JSON.parse(localStorage.getItem("xtuti_cart") || "[]"),
};

const els = {
  productGrid: document.getElementById("productGrid"),
  categoryTabs: document.getElementById("categoryTabs"),
  searchInput: document.getElementById("searchInput"),
  sortSelect: document.getElementById("sortSelect"),
  resultCount: document.getElementById("resultCount"),
  emptyState: document.getElementById("emptyState"),
  resetFiltersBtn: document.getElementById("resetFiltersBtn"),
  heroFeaturedBtn: document.getElementById("heroFeaturedBtn"),
  cartCount: document.getElementById("cartCount"),
  cartHeaderTotal: document.getElementById("cartHeaderTotal"),
  openCartBtn: document.getElementById("openCartBtn"),
  closeCartBtn: document.getElementById("closeCartBtn"),
  closeCartBackdrop: document.getElementById("closeCartBackdrop"),
  cartDrawer: document.getElementById("cartDrawer"),
  cartItems: document.getElementById("cartItems"),
  cartFooter: document.getElementById("cartFooter"),
  cartSubtotal: document.getElementById("cartSubtotal"),
  checkoutForm: document.getElementById("checkoutForm"),
  placeOrderBtn: document.getElementById("placeOrderBtn"),
  whatsappOrderBtn: document.getElementById("whatsappOrderBtn"),
  orderSuccess: document.getElementById("orderSuccess"),
  confirmedOrderId: document.getElementById("confirmedOrderId"),
  confirmedOrderTotal: document.getElementById("confirmedOrderTotal"),
  confirmedShipping: document.getElementById("confirmedShipping"),
  upiPayBox: document.getElementById("upiPayBox"),
  upiQrImg: document.getElementById("upiQrImg"),
  upiIdText: document.getElementById("upiIdText"),
  copyUpiBtn: document.getElementById("copyUpiBtn"),
  upiDeepLink: document.getElementById("upiDeepLink"),
  upiWaProofBtn: document.getElementById("upiWaProofBtn"),
  custWaReceiptBtn: document.getElementById("custWaReceiptBtn"),
  custEmailBtn: document.getElementById("custEmailBtn"),
  continueShoppingBtn: document.getElementById("continueShoppingBtn"),
  productModal: document.getElementById("productModal"),
  modalImg: document.getElementById("modalImg"),
  modalCategory: document.getElementById("modalCategory"),
  modalSku: document.getElementById("modalSku"),
  modalTitle: document.getElementById("modalTitle"),
  modalPrice: document.getElementById("modalPrice"),
  modalShort: document.getElementById("modalShort"),
  modalDesc: document.getElementById("modalDesc"),
  modalStock: document.getElementById("modalStock"),
  modalAddBtn: document.getElementById("modalAddBtn"),
};

const formatINR = (amount) => `\u20B9${Number(amount).toLocaleString("en-IN")}`;

function saveCart() {
  localStorage.setItem("xtuti_cart", JSON.stringify(state.cart));
}

function getFilteredProducts() {
  const q = state.search.trim().toLowerCase();
  let list = state.products.filter((p) => {
    if (state.category === "Featured" && !p.featured) return false;
    if (state.category !== "All" && state.category !== "Featured" && p.category !== state.category) {
      return false;
    }
    if (!q) return true;
    return (
      p.name.toLowerCase().includes(q) ||
      p.sku.toLowerCase().includes(q) ||
      p.category.toLowerCase().includes(q) ||
      p.short_description.toLowerCase().includes(q)
    );
  });

  if (state.sort === "featured") {
    list = [...list].sort((a, b) => Number(b.featured) - Number(a.featured));
  } else if (state.sort === "price-asc") {
    list = [...list].sort((a, b) => a.price - b.price);
  } else if (state.sort === "price-desc") {
    list = [...list].sort((a, b) => b.price - a.price);
  } else if (state.sort === "name-asc") {
    list = [...list].sort((a, b) => a.name.localeCompare(b.name));
  }

  return list;
}

function renderCategories() {
  const fromProducts = state.products.map((p) => p.category);
  const merged = [...new Set([...state.categories, ...fromProducts])];
  const categories = ["All", "Featured", ...merged];
  els.categoryTabs.innerHTML = "";
  categories.forEach((cat) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `cat-tab${state.category === cat ? " active" : ""}`;
    btn.textContent = cat;
    btn.addEventListener("click", () => {
      state.category = cat;
      renderCategories();
      renderProducts();
    });
    els.categoryTabs.appendChild(btn);
  });
}

function renderProducts() {
  const list = getFilteredProducts();
  els.resultCount.textContent = `Showing ${list.length} product${list.length === 1 ? "" : "s"}`;

  if (list.length === 0) {
    els.productGrid.innerHTML = "";
    els.emptyState.classList.remove("hidden");
    return;
  }

  els.emptyState.classList.add("hidden");
  if (!state.selectedVariants) state.selectedVariants = {};
  els.productGrid.innerHTML = list
    .map((p) => {
      const variants = getActiveVariants(p);
      const selLabel = variants ? (state.selectedVariants[p.sku] || variants[0].label) : "";
      const activeVar = variants ? (variants.find((v) => v.label === selLabel) || variants[0]) : null;
      const displayPrice = activeVar ? activeVar.price : p.price;
      const varHtml = variants
        ? `<div class="variant-pills">${variants
            .map(
              (v) =>
                `<button type="button" class="variant-pill ${v.label === activeVar.label ? "active" : ""}" data-var-sku="${p.sku}" data-var-label="${escapeHtml(v.label)}">${escapeHtml(v.label)}</button>`
            )
            .join("")}</div>`
        : `<div class="variant-pills"><button type="button" class="variant-pill active" style="cursor: default;">${escapeHtml(getDefaultVariantLabel(p))}</button></div>`;
      return `
      <article class="product-card">
        <div class="card-media" data-sku="${p.sku}">
          <img src="${p.image}" alt="${escapeHtml(p.name)}" loading="lazy" />
          ${p.featured ? '<span class="badge-featured">Featured</span>' : ""}
          <span class="badge-sku">${p.sku}</span>
        </div>
        <div class="card-body">
          <div class="card-category">${escapeHtml(p.category)}</div>
          <h3 class="card-title" data-sku="${p.sku}">${escapeHtml(p.name)}</h3>
          <p class="card-short">${escapeHtml(p.short_description)}</p>
          ${varHtml}
          <div class="card-footer">
            <span class="card-price">${formatINR(displayPrice)}</span>
            <button type="button" class="btn btn-primary btn-add" data-add-sku="${p.sku}">
              Add to Cart
            </button>
          </div>
        </div>
      </article>
    `;
    })
    .join("");
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getDefaultVariantLabel(p) {
  const txt = `${p.name || ""} ${p.short_description || ""}`;
  const setMatch = /\(Set of\s+(\d+)\)/i.exec(txt);
  if (setMatch) return `Set of ${setMatch[1]}`;
  const inchMatch = /\((\d+(?:\.\d+)?)\s*Inch\)|(\d+(?:\.\d+)?)\s*"/i.exec(txt);
  if (inchMatch) return `${inchMatch[1] || inchMatch[2]} Inch`;
  return "Standard";
}

function getActiveVariants(p) {
  if (!p || p.show_variants === false) return null;
  return Array.isArray(p.variants) && p.variants.length ? p.variants : null;
}

function addToCart(sku, explicitVariantLabel = "") {
  const product = state.products.find((p) => p.sku === sku);
  if (!product) return;
  const variants = getActiveVariants(product);
  let variantLabel = "";
  let unitPrice = product.price;
  let displayName = product.name;
  if (variants) {
    const chosen = explicitVariantLabel || (state.selectedVariants && state.selectedVariants[sku]) || variants[0].label;
    const vObj = variants.find((v) => v.label === chosen) || variants[0];
    variantLabel = vObj.label;
    unitPrice = vObj.price;
    displayName = `${product.name} (${variantLabel})`;
  }
  const existing = state.cart.find((item) => item.sku === sku && (item.variant || "") === variantLabel);
  if (existing) {
    existing.qty += 1;
  } else {
    state.cart.push({
      sku: product.sku,
      variant: variantLabel,
      name: displayName,
      price: unitPrice,
      image: product.image,
      qty: 1,
    });
  }
  saveCart();
  renderCart();
  openCart();
}

function updateCartQty(sku, delta, variant = "") {
  const item = state.cart.find((i) => i.sku === sku && (i.variant || "") === variant);
  if (!item) return;
  item.qty += delta;
  if (item.qty <= 0) {
    state.cart = state.cart.filter((i) => !(i.sku === sku && (i.variant || "") === variant));
  }
  saveCart();
  renderCart();
}

function removeFromCart(sku, variant = "") {
  state.cart = state.cart.filter((i) => !(i.sku === sku && (i.variant || "") === variant));
  saveCart();
  renderCart();
}

function renderCart() {
  const totalItems = state.cart.reduce((sum, i) => sum + i.qty, 0);
  const subtotal = state.cart.reduce((sum, i) => sum + i.price * i.qty, 0);

  let discount = 0;
  if (state.appliedCoupon && subtotal > 0) {
    const c = state.appliedCoupon;
    if (subtotal >= (c.min_order || 0)) {
      discount = c.type === "flat"
        ? Math.min(subtotal, Number(c.value || 0))
        : Math.min(subtotal, Math.round((subtotal * Number(c.value || 0)) / 100));
    } else {
      state.appliedCoupon = null;
    }
  }
  const payableTotal = Math.max(0, subtotal - discount);

  els.cartCount.textContent = totalItems;
  els.cartHeaderTotal.textContent = formatINR(payableTotal);
  els.cartSubtotal.textContent = formatINR(subtotal);

  const discRow = document.getElementById("cartDiscountRow");
  const payRow = document.getElementById("cartPayableRow");
  const discAmtEl = document.getElementById("cartDiscountAmount");
  const payAmtEl = document.getElementById("cartPayableTotal");
  const discLabelEl = document.getElementById("appliedCouponLabel");
  if (discRow && payRow) {
    if (discount > 0 && state.appliedCoupon) {
      discLabelEl.textContent = state.appliedCoupon.code;
      discAmtEl.textContent = `-${formatINR(discount)}`;
      payAmtEl.textContent = formatINR(payableTotal);
      discRow.classList.remove("hidden");
      payRow.classList.remove("hidden");
    } else {
      discRow.classList.add("hidden");
      payRow.classList.add("hidden");
    }
  }

  if (state.cart.length === 0) {
    els.cartItems.innerHTML = '<p class="cart-empty">Your cart is empty. Add products to get started.</p>';
    els.cartFooter.classList.add("hidden");
    return;
  }

  els.cartFooter.classList.remove("hidden");
  els.cartItems.innerHTML = state.cart
    .map(
      (item) => `
      <div class="cart-item">
        <img src="${item.image}" alt="${escapeHtml(item.name)}" />
        <div>
          <p class="cart-item-title">${escapeHtml(item.name)}</p>
          <div class="cart-item-price">${formatINR(item.price)} &times; ${item.qty} = ${formatINR(item.price * item.qty)}</div>
          <div class="cart-item-controls">
            <div class="qty-box">
              <button type="button" data-qty-sku="${item.sku}" data-qty-var="${escapeHtml(item.variant || "")}" data-delta="-1" aria-label="Decrease quantity">-</button>
              <span>${item.qty}</span>
              <button type="button" data-qty-sku="${item.sku}" data-qty-var="${escapeHtml(item.variant || "")}" data-delta="1" aria-label="Increase quantity">+</button>
            </div>
            <button type="button" class="remove-btn" data-remove-sku="${item.sku}" data-remove-var="${escapeHtml(item.variant || "")}">Remove</button>
          </div>
        </div>
      </div>
    `
    )
    .join("");

  const lines = state.cart.map((i) => `• ${i.name} (${i.sku}) x${i.qty} = ${formatINR(i.price * i.qty)}`);
  const discountNote = discount > 0 && state.appliedCoupon ? `\nCoupon (${state.appliedCoupon.code}): -${formatINR(discount)}` : "";
  const waText = encodeURIComponent(
    `Hello Xtuti, I would like to order:\n${lines.join("\n")}${discountNote}\nTotal: ${formatINR(payableTotal)}`
  );
  els.whatsappOrderBtn.href = `https://wa.me/919810069119?text=${waText}`;
}

function openCart() {
  els.orderSuccess.classList.add("hidden");
  els.cartDrawer.classList.remove("hidden");
}

function closeCart() {
  els.cartDrawer.classList.add("hidden");
}

function openProductModal(sku) {
  const p = state.products.find((item) => item.sku === sku);
  if (!p) return;
  if (!state.selectedVariants) state.selectedVariants = {};
  const variants = getActiveVariants(p);
  const selLabel = variants ? (state.selectedVariants[p.sku] || variants[0].label) : "";
  const activeVar = variants ? (variants.find((v) => v.label === selLabel) || variants[0]) : null;

  els.modalImg.src = p.image;
  els.modalImg.alt = p.name;
  els.modalCategory.textContent = p.category;
  els.modalSku.textContent = p.sku;
  els.modalTitle.textContent = p.name;
  els.modalPrice.textContent = formatINR(activeVar ? activeVar.price : p.price);
  const modalVarsEl = document.getElementById("modalVariants");
  if (modalVarsEl) {
    if (variants) {
      modalVarsEl.innerHTML = variants
        .map(
          (v) =>
            `<button type="button" class="variant-pill ${v.label === activeVar.label ? "active" : ""}" data-modal-var="${escapeHtml(v.label)}">${escapeHtml(v.label)} &mdash; ${formatINR(v.price)}</button>`
        )
        .join("");
      modalVarsEl.classList.remove("hidden");
      modalVarsEl.onclick = (ev) => {
        const btn = ev.target.closest("[data-modal-var]");
        if (!btn) return;
        const lbl = btn.dataset.modalVar;
        const vObj = variants.find((v) => v.label === lbl);
        if (!vObj) return;
        state.selectedVariants[p.sku] = vObj.label;
        els.modalPrice.textContent = formatINR(vObj.price);
        modalVarsEl.querySelectorAll(".variant-pill").forEach((b) => b.classList.toggle("active", b.dataset.modalVar === vObj.label));
        renderProducts();
      };
    } else {
      modalVarsEl.innerHTML = "";
      modalVarsEl.classList.add("hidden");
    }
  }
  els.modalShort.textContent = p.short_description;
  els.modalDesc.textContent = p.description;
  els.modalStock.textContent = p.in_stock ? `In Stock (${p.stock} available)` : "Out of Stock";
  els.modalAddBtn.dataset.sku = p.sku;
  els.productModal.classList.remove("hidden");
}

function closeProductModal() {
  els.productModal.classList.add("hidden");
}

// Event listeners
els.searchInput.addEventListener("input", (e) => {
  state.search = e.target.value;
  renderProducts();
});

els.sortSelect.addEventListener("change", (e) => {
  state.sort = e.target.value;
  renderProducts();
});

els.resetFiltersBtn.addEventListener("click", () => {
  state.category = "All";
  state.search = "";
  els.searchInput.value = "";
  renderCategories();
  renderProducts();
});

els.heroFeaturedBtn.addEventListener("click", () => {
  state.category = "Featured";
  renderCategories();
  renderProducts();
  document.getElementById("catalog").scrollIntoView({ behavior: "smooth" });
});

els.productGrid.addEventListener("click", (e) => {
  const varBtn = e.target.closest("[data-var-sku]");
  if (varBtn) {
    if (!state.selectedVariants) state.selectedVariants = {};
    state.selectedVariants[varBtn.dataset.varSku] = varBtn.dataset.varLabel;
    renderProducts();
    return;
  }
  const addBtn = e.target.closest("[data-add-sku]");
  if (addBtn) {
    addToCart(addBtn.dataset.addSku);
    return;
  }
  const trigger = e.target.closest("[data-sku]");
  if (trigger) {
    openProductModal(trigger.dataset.sku);
  }
});

els.modalAddBtn.addEventListener("click", () => {
  const sku = els.modalAddBtn.dataset.sku;
  closeProductModal();
  addToCart(sku);
});

els.productModal.addEventListener("click", (e) => {
  if (e.target.hasAttribute("data-close-modal")) {
    closeProductModal();
  }
});

els.openCartBtn.addEventListener("click", openCart);
els.closeCartBtn.addEventListener("click", closeCart);
els.closeCartBackdrop.addEventListener("click", closeCart);

els.cartItems.addEventListener("click", (e) => {
  const qtyBtn = e.target.closest("[data-qty-sku]");
  if (qtyBtn) {
    updateCartQty(qtyBtn.dataset.qtySku, Number(qtyBtn.dataset.delta), qtyBtn.dataset.qtyVar || "");
    return;
  }
  const remBtn = e.target.closest("[data-remove-sku]");
  if (remBtn) {
    removeFromCart(remBtn.dataset.removeSku, remBtn.dataset.removeVar || "");
  }
});

  const custPincodeEl = document.getElementById("custPincode");
  const custAddressEl = document.getElementById("custAddress");
  const custEmailEl = document.getElementById("custEmail");
  const deliveryAddressFields = document.getElementById("deliveryAddressFields");
  const pickupStoreNote = document.getElementById("pickupStoreNote");
  const pincodeHintEl = document.getElementById("pincodeHint");
  const shipSel = document.getElementById("shippingSelect");
  const customShipInput = document.getElementById("customShippingInput");

  const isDelhiNcrPincode = (pin) =>
    /^(110\d{3}|121\d{3}|122\d{3}|2010\d{2}|2012\d{2}|2013\d{2}|2032\d{2}|1310\d{2}|1245\d{2})$/.test(pin);

  shipSel.addEventListener("change", () => {
    const isPickup = shipSel.value.toLowerCase().includes("pickup from store");
    if (isPickup) {
      deliveryAddressFields.classList.add("hidden");
      custEmailEl.classList.add("hidden");
      custPincodeEl.required = false;
      custAddressEl.required = false;
      pincodeHintEl.style.display = "none";
      pickupStoreNote.classList.remove("hidden");
    } else {
      deliveryAddressFields.classList.remove("hidden");
      custEmailEl.classList.remove("hidden");
      custPincodeEl.required = true;
      custAddressEl.required = true;
      pickupStoreNote.classList.add("hidden");
    }

    if (shipSel.value === "CUSTOM") {
      customShipInput.classList.remove("hidden");
      customShipInput.required = true;
      customShipInput.focus();
    } else {
      customShipInput.classList.add("hidden");
      customShipInput.required = false;
    }
  });

  custPincodeEl.addEventListener("input", () => {
    const pin = custPincodeEl.value.replace(/\D/g, "").slice(0, 6);
    custPincodeEl.value = pin;
    if (pin.length < 6) {
      pincodeHintEl.style.display = "none";
      return;
    }
    if (shipSel.value !== "CUSTOM" && !shipSel.value.toLowerCase().includes("pickup from store")) {
      if (isDelhiNcrPincode(pin)) {
        shipSel.value = "Delhi-NCR (Porter Delivery: charges by customer)";
        pincodeHintEl.textContent = "Delhi-NCR Pincode detected — Porter Delivery selected (you can change above).";
        pincodeHintEl.style.color = "#1f7a4c";
      } else {
        shipSel.value = "Outside Delhi-NCR (Courier: 7-10 days, charges by customer)";
        pincodeHintEl.textContent = "Outside Delhi-NCR Pincode detected — Courier (7–10 days) selected (you can change above).";
        pincodeHintEl.style.color = "#7c2424";
      }
      pincodeHintEl.style.display = "block";
    }
  });

  els.checkoutForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.cart.length === 0) return;

  els.placeOrderBtn.disabled = true;
  els.placeOrderBtn.textContent = "Placing Order...";

  const selectedPayment =
    (document.querySelector('input[name="paymentMethod"]:checked') || {}).value || "UPI";
  const selectedShipping =
    shipSel.value === "CUSTOM" ? customShipInput.value.trim() : shipSel.value;
  if (!selectedShipping) {
    alert("Please select or enter a Shipping Method.");
    return;
  }

  const isPickupOrder = selectedShipping.toLowerCase().includes("pickup from store");
  const finalAddress = isPickupOrder
    ? `Store Pickup - ${state.settings.store_address || "Kailash Hills, New Delhi 110065"}`
    : `${custAddressEl.value.trim()} - ${custPincodeEl.value.trim()}`;

  try {
    const res = await fetch("/api/order", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        payment_method: selectedPayment,
        shipping_method: selectedShipping,
        coupon_code: state.appliedCoupon ? state.appliedCoupon.code : "",
        customer: {
          name: document.getElementById("custName").value,
          phone: document.getElementById("custPhone").value,
          email: isPickupOrder ? "" : custEmailEl.value,
          pincode: isPickupOrder ? "" : custPincodeEl.value,
          address: finalAddress,
        },
        items: state.cart.map((i) => ({ sku: i.sku, qty: i.qty, variant: i.variant || "" })),
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.error || "Could not place order. Please try again.");
      return;
    }

    const orderedItemsSnapshot = [...state.cart];
    const custPhoneDigits = document.getElementById("custPhone").value.replace(/\D/g, "").slice(-10);
    const custNameVal = document.getElementById("custName").value.trim();
    const custAddrVal = finalAddress;

    state.cart = [];
    state.appliedCoupon = null;
    const couponInputEl = document.getElementById("couponInput");
    const couponMsgEl = document.getElementById("couponMsg");
    const applyCouponBtnEl = document.getElementById("applyCouponBtn");
    const removeCouponBtnEl = document.getElementById("removeCouponBtn");
    if (couponInputEl) couponInputEl.value = "";
    if (couponMsgEl) couponMsgEl.style.display = "none";
    if (applyCouponBtnEl) applyCouponBtnEl.classList.remove("hidden");
    if (removeCouponBtnEl) removeCouponBtnEl.classList.add("hidden");
    saveCart();
    renderCart();
    els.confirmedOrderId.textContent = data.order_id;
    els.confirmedOrderTotal.textContent = formatINR(data.total);
    els.confirmedShipping.textContent = data.shipping_method || selectedShipping;

    const receiptLines = orderedItemsSnapshot.map(
      (i) => `• ${i.name} (${i.sku}) x${i.qty} = ${formatINR(i.price * i.qty)}`
    );
    const receiptText = encodeURIComponent(
      `Xtuti Order Confirmation\nOrder ID: ${data.order_id}\nName: ${custNameVal}\nItems:\n${receiptLines.join("\n")}\nTotal: ${formatINR(data.total)}\nPayment: ${selectedPayment}\nShipping: ${data.shipping_method || selectedShipping}\nAddress: ${custAddrVal}\nStore Contact: 9810069119`
    );
    if (custPhoneDigits.length === 10) {
      els.custWaReceiptBtn.href = `https://wa.me/91${custPhoneDigits}?text=${receiptText}`;
      els.custWaReceiptBtn.classList.remove("hidden");
    } else {
      els.custWaReceiptBtn.classList.add("hidden");
    }
    const notifyEmail = (state.settings.notify_email || "").trim();
    if (els.custEmailBtn) {
      if (notifyEmail) {
        els.custEmailBtn.href = `mailto:${encodeURIComponent(notifyEmail)}?subject=${encodeURIComponent(
          `Xtuti Order ${data.order_id}`
        )}&body=${receiptText}`;
        els.custEmailBtn.classList.remove("hidden");
      } else {
        els.custEmailBtn.classList.add("hidden");
      }
    }

    if (selectedPayment === "UPI") {
      const upiId = state.settings.upi_id || "9810069119@upi";
      const payeeName = state.settings.upi_payee_name || "Xtuti by Poonam Barman";
      const editableCb = document.getElementById("upiEditableInApp");
      const customAmtEl = document.getElementById("upiCustomAmount");
      const applyAmtBtn = document.getElementById("upiApplyAmountBtn");
      if (customAmtEl) customAmtEl.value = data.total;
      if (editableCb) editableCb.checked = false;

      const refreshUpiPayment = () => {
        const allowEdit = editableCb ? editableCb.checked : false;
        const customVal = customAmtEl ? Number(customAmtEl.value || data.total) : data.total;
        const payAmt = customVal > 0 ? customVal : data.total;
        const amtParam = allowEdit ? "" : `&am=${encodeURIComponent(payAmt)}`;
        const upiUrl =
          `upi://pay?pa=${encodeURIComponent(upiId)}` +
          `&pn=${encodeURIComponent(payeeName)}` +
          amtParam +
          `&cu=INR` +
          `&tn=${encodeURIComponent("Order " + data.order_id)}`;
        els.upiIdText.textContent = upiId;
        els.upiDeepLink.href = upiUrl;
        els.upiQrImg.src = `https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=${encodeURIComponent(upiUrl)}`;
        els.upiWaProofBtn.href = `https://wa.me/919810069119?text=${encodeURIComponent(
          `Hi Xtuti, I have paid ${formatINR(payAmt)} via UPI for Order ${data.order_id}. Sharing payment screenshot:`
        )}`;
      };

      if (editableCb) editableCb.onchange = refreshUpiPayment;
      if (applyAmtBtn) {
        applyAmtBtn.onclick = () => {
          if (editableCb) editableCb.checked = false;
          refreshUpiPayment();
        };
      }
      refreshUpiPayment();
      els.upiPayBox.classList.remove("hidden");
    } else {
      els.upiPayBox.classList.add("hidden");
    }

    els.cartFooter.classList.add("hidden");
    els.orderSuccess.classList.remove("hidden");
    els.checkoutForm.reset();
    pincodeHintEl.style.display = "none";
    customShipInput.classList.add("hidden");
    customShipInput.required = false;
    deliveryAddressFields.classList.remove("hidden");
    custEmailEl.classList.remove("hidden");
    custPincodeEl.required = true;
    custAddressEl.required = true;
    pickupStoreNote.classList.add("hidden");
  } catch (err) {
    alert("Network error while placing order. You can also order via WhatsApp.");
  } finally {
    els.placeOrderBtn.disabled = false;
    els.placeOrderBtn.textContent = "Place Order";
  }
});

els.copyUpiBtn.addEventListener("click", async () => {
  const upiId = state.settings.upi_id || "9810069119@upi";
  try {
    await navigator.clipboard.writeText(upiId);
    els.copyUpiBtn.textContent = "Copied!";
    setTimeout(() => (els.copyUpiBtn.textContent = "Copy"), 1500);
  } catch {
    alert("UPI ID: " + upiId);
  }
});

els.continueShoppingBtn.addEventListener("click", closeCart);

const applyCouponBtn = document.getElementById("applyCouponBtn");
const removeCouponBtn = document.getElementById("removeCouponBtn");
const couponInput = document.getElementById("couponInput");
const couponMsg = document.getElementById("couponMsg");

if (applyCouponBtn && couponInput) {
  applyCouponBtn.addEventListener("click", async () => {
    const code = couponInput.value.trim().toUpperCase();
    const subtotal = state.cart.reduce((sum, i) => sum + i.price * i.qty, 0);
    if (!code) {
      couponMsg.textContent = "Please enter a coupon code.";
      couponMsg.style.color = "#8b2626";
      couponMsg.style.display = "block";
      return;
    }
    try {
      const res = await fetch("/api/coupons/validate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code, subtotal }),
      });
      const data = await res.json();
      if (!res.ok) {
        state.appliedCoupon = null;
        couponMsg.textContent = data.error || "Invalid coupon code.";
        couponMsg.style.color = "#8b2626";
        couponMsg.style.display = "block";
        renderCart();
        return;
      }
      state.appliedCoupon = data;
      couponMsg.textContent = `Coupon ${data.code} applied! You saved ${formatINR(data.discount)}.`;
      couponMsg.style.color = "#1f7a4c";
      couponMsg.style.display = "block";
      applyCouponBtn.classList.add("hidden");
      if (removeCouponBtn) removeCouponBtn.classList.remove("hidden");
      renderCart();
    } catch {
      couponMsg.textContent = "Could not verify coupon right now.";
      couponMsg.style.color = "#8b2626";
      couponMsg.style.display = "block";
    }
  });
}

if (removeCouponBtn) {
  removeCouponBtn.addEventListener("click", () => {
    state.appliedCoupon = null;
    if (couponInput) couponInput.value = "";
    if (couponMsg) couponMsg.style.display = "none";
    if (applyCouponBtn) applyCouponBtn.classList.remove("hidden");
    removeCouponBtn.classList.add("hidden");
    renderCart();
  });
}

async function init() {
  const [prodRes, setRes, catRes, igRes] = await Promise.all([
    fetch("/api/products"),
    fetch("/api/settings").catch(() => null),
    fetch("/api/categories").catch(() => null),
    fetch("/api/instagram-videos").catch(() => null),
  ]);
  state.products = await prodRes.json();
  if (setRes && setRes.ok) {
    state.settings = await setRes.json();
    if (state.settings.facebook_url) {
      document.querySelectorAll('[data-social="facebook"]').forEach((el) => {
        el.href = state.settings.facebook_url;
      });
    }
    if (state.settings.instagram_url) {
      document.querySelectorAll('[data-social="instagram"]').forEach((el) => {
        el.href = state.settings.instagram_url;
      });
    }
    if (state.settings.store_address) {
      const footerAddr = document.getElementById("footerAddress");
      if (footerAddr) footerAddr.textContent = `Address: ${state.settings.store_address}`;
      if (pickupStoreNote) pickupStoreNote.textContent = `Store Pickup Address: ${state.settings.store_address}`;
    }
    if (state.settings.store_email) {
      document.querySelectorAll("[data-store-email]").forEach((el) => {
        el.href = `mailto:${state.settings.store_email}`;
      });
      document.querySelectorAll("[data-store-email-text]").forEach((el) => {
        el.textContent = state.settings.store_email;
      });
    }
    if (state.settings.about_p1) {
      const p1 = document.getElementById("aboutP1");
      if (p1) p1.textContent = state.settings.about_p1;
    }
    if (state.settings.about_p2) {
      const p2 = document.getElementById("aboutP2");
      if (p2) p2.textContent = state.settings.about_p2;
    }
    const codLabel = document.getElementById("codOptionLabel");
    if (codLabel) {
      if (state.settings.cod_enabled) {
        codLabel.classList.remove("hidden");
      } else {
        codLabel.classList.add("hidden");
        const upiRadio = document.querySelector('input[name="paymentMethod"][value="UPI"]');
        if (upiRadio) upiRadio.checked = true;
      }
    }
  }
  if (catRes && catRes.ok) {
    state.categories = await catRes.json();
  }
  renderCategories();
  renderProducts();
  renderCart();
  initHeroSlider();
  if (igRes && igRes.ok) {
    renderIgVideos(await igRes.json());
  }
}

function renderIgVideos(videos) {
  const wrap = document.getElementById("igReelsWrap");
  const grid = document.getElementById("igReelsGrid");
  if (!wrap || !grid || !Array.isArray(videos) || !videos.length) return;
  wrap.classList.remove("hidden");
  grid.innerHTML = videos.slice(0, 10).map((v) => {
    const cleanUrl = String(v.permalink || "").split("?")[0].replace(/\/+$/, "");
    const mediaHtml = v.media_url
      ? `<video src="${escapeHtml(v.media_url)}" poster="${escapeHtml(v.thumbnail_url || "")}" controls playsinline preload="metadata"></video>`
      : `<iframe src="${escapeHtml(cleanUrl)}/embed/" loading="lazy" allowtransparency="true"></iframe>`;
    return `
      <article class="ig-reel-card">
        <div class="ig-reel-media">${mediaHtml}</div>
        <div class="ig-reel-body">
          <p class="ig-reel-cap">${escapeHtml(v.caption || "Xtuti Home Reel")}</p>
          <a href="${escapeHtml(v.permalink || "https://www.instagram.com/xtutihome")}" target="_blank" rel="noopener" class="ig-reel-link">Watch on Instagram &rarr;</a>
        </div>
      </article>
    `;
  }).join("");
}

function initHeroSlider() {
  const slidesWrap = document.getElementById("heroSlides");
  const dotsWrap = document.getElementById("heroDots");
  const sliderBox = document.getElementById("heroSlider");
  const prevBtn = document.getElementById("heroPrevBtn");
  const nextBtn = document.getElementById("heroNextBtn");
  if (!slidesWrap || !dotsWrap || !sliderBox) return;

  const featured = state.products.filter((p) => p.featured && p.image && !p.image.includes("xtuti-logo"));
  const items = (featured.length ? featured : state.products).slice(0, 8);
  if (!items.length) return;

  let idx = 0;
  let timer = null;

  slidesWrap.innerHTML = items
    .map(
      (p, i) => `
      <div class="hero-slide ${i === 0 ? "active" : ""}" data-hero-sku="${p.sku}">
        <img src="${p.image}" alt="${escapeHtml(p.name)}" />
        <div class="hero-slide-caption">
          <div>
            <div class="hero-slide-cat">${escapeHtml(p.category)}</div>
            <div class="hero-slide-name">${escapeHtml(p.name)}</div>
          </div>
          <span class="hero-slide-price">${formatINR(p.price)}</span>
        </div>
      </div>
    `
    )
    .join("");

  dotsWrap.innerHTML = items
    .map((_, i) => `<button type="button" class="hero-dot ${i === 0 ? "active" : ""}" data-dot="${i}" aria-label="Slide ${i + 1}"></button>`)
    .join("");

  const showSlide = (next) => {
    const slides = slidesWrap.querySelectorAll(".hero-slide");
    const dots = dotsWrap.querySelectorAll(".hero-dot");
    idx = (next + items.length) % items.length;
    slides.forEach((s, i) => s.classList.toggle("active", i === idx));
    dots.forEach((d, i) => d.classList.toggle("active", i === idx));
  };

  const startAuto = () => {
    if (timer) clearInterval(timer);
    timer = setInterval(() => showSlide(idx + 1), 4000);
  };

  if (prevBtn) prevBtn.onclick = () => { showSlide(idx - 1); startAuto(); };
  if (nextBtn) nextBtn.onclick = () => { showSlide(idx + 1); startAuto(); };
  dotsWrap.onclick = (e) => {
    const dot = e.target.closest("[data-dot]");
    if (dot) { showSlide(Number(dot.dataset.dot)); startAuto(); }
  };
  slidesWrap.onclick = (e) => {
    const slide = e.target.closest("[data-hero-sku]");
    if (slide) openProductModal(slide.dataset.heroSku);
  };
  sliderBox.onmouseenter = () => { if (timer) clearInterval(timer); };
  sliderBox.onmouseleave = startAuto;

  startAuto();
}

init();
