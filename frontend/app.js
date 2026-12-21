(() => {
  const config = window.APP_CONFIG || {
    API_BASE_URL: "",
    USE_MOCK: true,
    POLL_INTERVAL_MS: 2000,
  };
  const mockPalette = [
    ["#c8d8cd", "#7c9b85", "#e6c9a3"],
    ["#d9d1c5", "#9c8172", "#e9e2d8"],
    ["#c8d9df", "#648c9a", "#e7d0b6"],
    ["#ded4c4", "#807867", "#c59b72"],
    ["#d1d8ca", "#71866e", "#e8c5a1"],
    ["#ded3dc", "#8e7088", "#dbc7ad"],
  ];
  const svgArt = (i) => {
    const [sky, hill, sun] = mockPalette[i % mockPalette.length];
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 480"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="${sky}"/><stop offset="1" stop-color="#f1ece3"/></linearGradient></defs><rect width="800" height="480" fill="url(#g)"/><circle cx="580" cy="130" r="64" fill="${sun}"/><path d="M0 355 165 205l140 155 133-180 180 199 92-93 90 92v102H0Z" fill="${hill}"/><path d="M0 405q180-83 340 4t460-24v95H0Z" fill="#536e5f" opacity=".65"/><path d="M105 370h104v-115l-52-40-52 40z" fill="#f5f0e8" opacity=".85"/><path d="M91 258l66-53 66 53" fill="none" stroke="#6e796d" stroke-width="14"/><text x="38" y="445" font-family="sans-serif" font-size="13" letter-spacing="3" fill="#ffffffbb">ANH LAB · STUDY ${String(i + 1).padStart(2, "0")}</text></svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  };
  const mockItems = mockPalette.slice(0, 6).map((_, i) => ({
    imageId: `demo-${i + 1}`,
    fileName: [
      "morning-light.jpg",
      "quiet-corner.png",
      "blue-hour.jpg",
      "desert-study.webp",
      "greenhouse.jpg",
      "soft-form.png",
    ][i],
    status: "COMPLETED",
    originalSize: [2840000, 1940000, 3260000, 1510000, 2470000, 980000][i],
    thumbSize: [18000, 15000, 21000, 14000, 17000, 12000][i],
    mediumSize: [72000, 61000, 86000, 56000, 68000, 45000][i],
    hdSize: [248000, 196000, 305000, 180000, 224000, 140000][i],
    createdAt: new Date(Date.now() - i * 3600000 * 5).toISOString(),
    thumbUrl: svgArt(i),
    mediumUrl: svgArt(i),
    hdUrl: svgArt(i),
    _demo: true,
  }));
  let items = config.USE_MOCK ? [...mockItems] : [];
  let toastTimer;
  let pollTimer = null;
  let pollInFlight = false;
  const $ = (selector) => document.querySelector(selector);
  const gallery = $("#gallery-grid");
  const formatBytes = (bytes = 0) =>
    bytes < 1024 * 1024
      ? `${Math.max(1, Math.round(bytes / 1024))} KB`
      : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  const escapeHtml = (value = "") =>
    String(value).replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  const dateLabel = (date) => {
    const elapsed = Date.now() - new Date(date || Date.now()).getTime();
    if (elapsed < 60000) return "Vừa xong";
    if (elapsed < 3600000) return `${Math.floor(elapsed / 60000)} phút trước`;
    if (elapsed < 86400000) return `${Math.floor(elapsed / 3600000)} giờ trước`;
    return new Date(date).toLocaleDateString("vi-VN");
  };
  function showToast(message) {
    const toast = $("#toast");
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 2700);
  }
  function statusView(status) {
    const values = {
      COMPLETED: ["Hoàn tất", ""],
      PROCESSING: ["Đang xử lý", "pending"],
      PENDING: ["Đang chờ", "pending"],
      FAILED: ["Thất bại", "failed"],
    };
    return values[status] || ["Đang xử lý", "pending"];
  }
  function render() {
    const query = $("#search").value.trim().toLocaleLowerCase("vi");
    const filter = $("#status-filter").value;
    const visible = items.filter(
      (item) =>
        (!query || item.fileName.toLocaleLowerCase("vi").includes(query)) &&
        (filter === "all" || item.status === filter),
    );
    $("#image-count").textContent = items.length;
    if (!visible.length) {
      gallery.innerHTML = `<div class="empty"><b>${items.length ? "Không tìm thấy ảnh phù hợp" : "Chưa có ảnh nào"}</b>${items.length ? "Thử đổi từ khóa hoặc bộ lọc." : "Chọn ảnh ở phía trên để bắt đầu thư viện của bạn."}</div>`;
      return;
    }
    gallery.innerHTML = visible
      .map((item) => {
        const [statusText, statusClass] = statusView(item.status);
        const current = item._size || "medium";
        const variantSize = item[`${current}Size`] || item.hdSize;
        const savings = item.originalSize && variantSize
          ? Math.max(
              0,
              (1 - variantSize / item.originalSize) *
                100,
            ).toFixed(1)
          : "—";
        const url =
          item[`${current}Url`] ||
          item.thumbUrl ||
          item.mediumUrl ||
          item.hdUrl ||
          "";
        const image = url
          ? `<img src="${escapeHtml(url)}" alt="${escapeHtml(item.fileName)}" loading="lazy">`
          : `<div class="photo-placeholder">◌</div>`;
        const menu = `<button class="photo-menu" data-action="preview" data-id="${escapeHtml(item.imageId)}" aria-label="Xem ảnh lớn">↗</button>`;
        const tabs = ["thumb", "medium", "hd"]
          .map(
            (size) =>
              `<button class="${current === size ? "selected" : ""}" data-action="size" data-size="${size}" data-id="${escapeHtml(item.imageId)}">${size === "thumb" ? "Nhỏ" : size === "medium" ? "Vừa" : "HD"}</button>`,
          )
          .join("");
        const done = item.status === "COMPLETED";
        const elapsed = item.processingTimeMs ?? (item._startedAt && done ? Date.now() - item._startedAt : null);
        const canDelete = !item._local || item.status === "FAILED";
        const removeBtn = canDelete
          ? `<button class="photo-delete" data-action="delete" data-id="${escapeHtml(item.imageId)}" aria-label="Xóa ảnh" title="Xóa ảnh">×</button>`
          : "";
        const download = done && url ? `<a class="photo-download" href="${escapeHtml(url)}" download="${escapeHtml(item.fileName.replace(/\.[^.]+$/, ""))}-${current}.webp" aria-label="Tải ảnh ${current} về">↓</a>` : "";
        return `<article class="photo-card"><div class="photo-art" style="background:${item._local ? "#edf0ed" : mockPalette[Math.abs((item.imageId || "").length) % mockPalette.length][0]}">${image}<span class="photo-badge ${statusClass}">${statusText}</span>${removeBtn}${menu}${download}</div><div class="card-body"><div class="card-title-row"><span class="card-title" title="${escapeHtml(item.fileName)}">${escapeHtml(item.fileName)}</span><span class="card-date">${dateLabel(item.createdAt)}</span></div><div class="variant-tabs">${tabs}</div><div class="stats"><span>Gốc <b>${formatBytes(item.originalSize)}</b></span><span>WebP <b>${done ? formatBytes(variantSize) : "—"}</b></span><span class="saving">${done ? `−${savings}%` : ""}</span></div><div class="processing-time">Thời gian xử lý <b>${done && elapsed != null ? `${Number(elapsed).toLocaleString("vi-VN")} ms` : "—"}</b></div></div></article>`;
      })
      .join("");
  }
  async function api(path, options = {}) {
    const base = (config.API_BASE_URL || "").trim().replace(/\/$/, "");
    if (!base) throw new Error("Chưa cấu hình API_BASE_URL trong config.js");
    let response;
    try {
      response = await fetch(`${base}${path}`, options);
    } catch (error) {
      throw new Error(`Không kết nối được API (${error.message}). Kiểm tra URL và CORS.`);
    }
    if (response.status === 204) return null;
    const text = await response.text();
    let data;
    try { data = text ? JSON.parse(text) : {}; }
    catch { throw new Error(`API trả dữ liệu không phải JSON (HTTP ${response.status})`); }
    if (!response.ok) throw new Error(data.error || data.message || `API trả về ${response.status}`);
    return data;
  }
  async function loadImages() {
    if (config.USE_MOCK) {
      render();
      return;
    }
    if (pollInFlight) return;
    pollInFlight = true;
    try {
      const data = await api("/images");
      if (!Array.isArray(data.items)) throw new Error("GET /images cần trả { items: [...] }");
      const serverItems = data.items.map((item) => ({
        ...item,
        createdAt: item.createdAt || new Date().toISOString(),
      }));
      const byId = new Map(serverItems.map((item) => [item.imageId, item]));
      items = items.map((item) => byId.get(item.imageId) || item);
      const knownIds = new Set(items.map((item) => item.imageId));
      items = [...items, ...serverItems.filter((item) => !knownIds.has(item.imageId))];
      render();
      const busy = items.some((item) =>
        !item._local && ["PENDING", "PROCESSING"].includes(item.status),
      );
      if (busy) schedulePoll();
      else { clearTimeout(pollTimer); pollTimer = null; }
    } catch (error) {
      showToast(`Không tải được thư viện: ${error.message}`);
      schedulePoll();
    } finally { pollInFlight = false; }
  }
  function schedulePoll() {
    if (config.USE_MOCK || pollTimer) return;
    pollTimer = setTimeout(() => { pollTimer = null; loadImages(); }, Math.max(1000, Number(config.POLL_INTERVAL_MS) || 2000));
  }
  function putFileWithProgress(url, file, onProgress) {
    return new Promise((resolve, reject) => {
      const request = new XMLHttpRequest();
      request.open("PUT", url);
      request.setRequestHeader("Content-Type", file.type);
      request.upload.onprogress = (event) => {
        if (event.lengthComputable) onProgress(Math.round(event.loaded / event.total * 100));
      };
      request.onload = () => request.status >= 200 && request.status < 300
        ? resolve() : reject(new Error(`S3 trả về ${request.status}; kiểm tra CORS và URL tải lên`));
      request.onerror = () => reject(new Error("Không tải được lên S3; kiểm tra CORS của bucket"));
      request.onabort = () => reject(new Error("Tải ảnh đã bị hủy"));
      request.send(file);
    });
  }
  function queueRow(name, progress, message) {
    const row = document.createElement("div");
    row.className = "queue-item";
    row.innerHTML = `<span title="${escapeHtml(name)}">${escapeHtml(name)}</span><small>${escapeHtml(message)}</small><span class="progress"><i style="width:${progress}%"></i></span>`;
    $("#queue-list").append(row);
    $("#queue").hidden = false;
    return row;
  }
  async function uploadOne(file) {
    if (file.size > 10 * 1024 * 1024) {
      showToast(`${file.name} vượt quá giới hạn 10 MB`);
      return;
    }
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
      showToast(`${file.name}: chỉ hỗ trợ JPG, PNG và WebP`);
      return;
    }
    const localUrl = URL.createObjectURL(file);
    const item = {
      imageId: `local-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      fileName: file.name,
      status: "PENDING",
      originalSize: file.size,
      createdAt: new Date().toISOString(),
      thumbUrl: localUrl,
      mediumUrl: localUrl,
      hdUrl: localUrl,
      _local: true,
      _startedAt: Date.now(),
      _size: "medium",
    };
    items.unshift(item);
    render();
    const row = queueRow(
      file.name,
      8,
      config.USE_MOCK ? "Đang tải" : "Đang xin URL",
    );
    const updateRow = (progress, message) => {
      row.querySelector("small").textContent = message;
      row.querySelector("i").style.width = `${progress}%`;
    };
    try {
      if (!config.USE_MOCK) {
        const response = await api("/upload-url", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            fileName: file.name,
            contentType: file.type,
            fileSize: file.size,
          }),
        });
        const { uploadUrl, imageId, originalKey } = response;
        if (!uploadUrl || !imageId) throw new Error("POST /upload-url thiếu uploadUrl hoặc imageId");
        updateRow(5, "Đang tải lên S3");
        await putFileWithProgress(uploadUrl, file, (percent) => updateRow(5 + Math.round(percent * .9), `Đang tải lên ${percent}%`));
        item.imageId = imageId;
        item.originalKey = originalKey;
        item._local = false;
        item.status = "PROCESSING";
      }
      updateRow(100, "Đã tải lên");
      if (config.USE_MOCK) {
        item.status = "PROCESSING";
        render();
        setTimeout(
          () => {
            item.status = "COMPLETED";
            item.thumbSize = Math.round(file.size * 0.08);
            item.mediumSize = Math.round(file.size * 0.27);
            item.hdSize = Math.round(file.size * 0.58);
            item.processingTimeMs = Math.round(Date.now() - item._startedAt);
            render();
            updateRow(100, "Hoàn tất");
          },
          1600 + Math.random() * 1300,
        );
      } else {
        updateRow(100, "Đang xử lý ảnh");
        schedulePoll();
        loadImages();
      }
    } catch (error) {
      item.status = "FAILED";
      render();
      updateRow(100, "Thất bại");
      showToast(`Không tải được ${file.name}: ${error.message}`);
    }
    setTimeout(() => {
      row.style.opacity = ".55";
    }, 4500);
  }
  function handleFiles(fileList) {
    const files = [...fileList];
    if (!files.length) return;
    files.forEach((file) => uploadOne(file));
    $("#file-input").value = "";
  }
  $("#browse").addEventListener("click", () => $("#file-input").click());
  $("#top-upload").addEventListener("click", () => $("#file-input").click());
  $("#file-input").addEventListener("change", (event) =>
    handleFiles(event.target.files),
  );
  $("#search").addEventListener("input", render);
  $("#status-filter").addEventListener("change", render);
  $("#clear-queue").addEventListener("click", () => {
    $("#queue").hidden = true;
    $("#queue-list").replaceChildren();
  });
  gallery.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const item = items.find((entry) => entry.imageId === button.dataset.id);
    if (!item) return;
    if (button.dataset.action === "size") {
      item._size = button.dataset.size;
      render();
    }
    if (button.dataset.action === "preview") {
      const src =
        item[`${item._size || "medium"}Url`] ||
        item.mediumUrl ||
        item.thumbUrl ||
        item.hdUrl;
      if (src) {
        $("#preview-image").src = src;
        $("#preview-caption").textContent = item.fileName;
        $("#preview-dialog").showModal();
      }
    }
    if (button.dataset.action === "delete") {
      if (!confirm(`Xóa ảnh "${item.fileName}"?`)) return;
      if (config.USE_MOCK || item._local) {
        items = items.filter((entry) => entry.imageId !== item.imageId);
        render();
        showToast(`Đã xóa ${item.fileName}`);
        return;
      }
      button.disabled = true;
      api(`/images/${encodeURIComponent(item.imageId)}`, { method: "DELETE" })
        .then(() => {
          items = items.filter((entry) => entry.imageId !== item.imageId);
          render();
          showToast(`Đã xóa ${item.fileName}`);
        })
        .catch((error) => {
          button.disabled = false;
          showToast(`Không xóa được: ${error.message}`);
        });
    }
  });
  $("#close-preview").addEventListener("click", () =>
    $("#preview-dialog").close(),
  );
  $("#preview-dialog").addEventListener("click", (event) => {
    if (event.target === $("#preview-dialog")) $("#preview-dialog").close();
  });
  const dropzone = $("#upload");
  ["dragenter", "dragover"].forEach((type) =>
    dropzone.addEventListener(type, (event) => {
      event.preventDefault();
      dropzone.classList.add("dragover");
    }),
  );
  ["dragleave", "drop"].forEach((type) =>
    dropzone.addEventListener(type, (event) => {
      event.preventDefault();
      dropzone.classList.remove("dragover");
    }),
  );
  dropzone.addEventListener("drop", (event) =>
    handleFiles(event.dataTransfer.files),
  );
  $("#connection-label").textContent = config.USE_MOCK
    ? "Chế độ demo"
    : "Đang kết nối API";
  $(".connection i").style.background = config.USE_MOCK ? "#dfa84b" : "#4e9b72";
  render();
  if (!config.USE_MOCK) loadImages();
})();