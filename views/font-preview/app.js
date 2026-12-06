const bridge = window.AstrBotPluginView;
const scaleSelect = document.getElementById("scale");
const weightSelect = document.getElementById("weight");
const fontInfo = document.getElementById("fontinfo");
const status = document.getElementById("status");
const preview = document.getElementById("preview");
const saveButton = document.getElementById("save");

let current = { scale: "1.00", weight: "400" };
let previewTimer = 0;
let previewSeq = 0;

function setStatus(text, kind = "") {
  status.textContent = text;
  status.className = `status ${kind}`.trim();
}

function payloadOf(result) {
  if (!result || typeof result !== "object") return result;
  if (result.image || result.scale || result.font_ready !== undefined) return result;
  if (result.data && typeof result.data === "object") return result.data;
  return result;
}

function fillOptions(select, options, selected) {
  select.replaceChildren();
  for (const option of options || []) {
    const node = document.createElement("option");
    node.value = String(option.value);
    node.textContent = option.label || String(option.value);
    if (String(option.value) === String(selected)) node.selected = true;
    select.append(node);
  }
}

function updateFontInfo(state) {
  const ready = state.font_ready ? "已找到" : "未找到";
  const name = state.font_name || "未知";
  const path = state.font_path ? `｜${state.font_path}` : "";
  fontInfo.textContent = `${ready}：${name}${path}`;
  fontInfo.classList.toggle("bad", !state.font_ready);
}

async function loadState() {
  if (!bridge) throw new Error("请从 AstrBot 插件页面打开此预览");
  await bridge.ready();
  const result = await bridge.apiGet("font-preview/state");
  const state = payloadOf(result);
  if (!state || !state.scale_options) {
    throw new Error(result?.message || "无法读取字体配置");
  }
  current = { scale: state.scale, weight: state.weight };
  fillOptions(scaleSelect, state.scale_options, state.scale);
  fillOptions(weightSelect, state.weight_options, state.weight);
  updateFontInfo(state);
  return state;
}

async function refreshPreview() {
  if (!bridge) return;
  const seq = ++previewSeq;
  setStatus("正在生成预览…");
  try {
    const result = await bridge.apiPost("font-preview/preview", {
      scale: scaleSelect.value,
      weight: weightSelect.value,
    });
    const payload = payloadOf(result);
    if (seq !== previewSeq) return;
    if (!payload || !payload.image) {
      throw new Error(result?.message || "预览生成失败");
    }
    preview.src = payload.image;
    current = { scale: payload.scale || scaleSelect.value, weight: payload.weight || weightSelect.value };
    setStatus(
      `预览：字号 ${Math.round(Number(current.scale) * 100)}%｜粗细 ${current.weight}`,
      "ok",
    );
  } catch (error) {
    if (seq !== previewSeq) return;
    setStatus(`预览失败：${error.message || error}`, "error");
  }
}

function schedulePreview() {
  window.clearTimeout(previewTimer);
  previewTimer = window.setTimeout(refreshPreview, 160);
}

async function saveSettings() {
  if (!bridge) return;
  saveButton.disabled = true;
  setStatus("正在保存并清理旧字号缓存…");
  try {
    const result = await bridge.apiPost("font-preview/save", {
      scale: scaleSelect.value,
      weight: weightSelect.value,
    });
    const payload = payloadOf(result);
    if (!payload || !payload.saved) {
      throw new Error(result?.message || "保存失败");
    }
    current = { scale: payload.scale || scaleSelect.value, weight: payload.weight || weightSelect.value };
    await refreshPreview();
    setStatus(
      `已保存：字号 ${Math.round(Number(current.scale) * 100)}%｜粗细 ${current.weight}；旧字号帮助图/说明图缓存已清理。`,
      "ok",
    );
  } catch (error) {
    setStatus(`保存失败：${error.message || error}`, "error");
  } finally {
    saveButton.disabled = false;
  }
}

scaleSelect.addEventListener("change", schedulePreview);
weightSelect.addEventListener("change", schedulePreview);
saveButton.addEventListener("click", saveSettings);

loadState()
  .then(refreshPreview)
  .catch((error) => {
    console.error(error);
    setStatus(`${error.message || error}`, "error");
  });
