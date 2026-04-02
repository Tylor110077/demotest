const sampleMarkdownPath = "/static/candidate_zhangsan.md";
const sampleQuery =
  "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验";

const markdownInput = document.querySelector("#markdown-input");
const searchInput = document.querySelector("#search-input");
const ingestStatus = document.querySelector("#ingest-status");
const candidateBrief = document.querySelector("#candidate-brief");
const querySummary = document.querySelector("#query-summary");
const queryChips = document.querySelector("#query-chips");
const resultsRoot = document.querySelector("#results");
const resultsMeta = document.querySelector("#results-meta");
const normalizationBadge = document.querySelector("#normalization-badge");
const normalizationMeta = document.querySelector("#normalization-meta");
const normalizedPreview = document.querySelector("#normalized-preview");
const resultTemplate = document.querySelector("#result-template");
const ingestButton = document.querySelector("#ingest-button");
const searchButton = document.querySelector("#search-button");
const resetButton = document.querySelector("#reset-button");

document.querySelector("#load-sample").addEventListener("click", async () => {
  const response = await fetch(sampleMarkdownPath);
  markdownInput.value = await response.text();
  setStatus("已加载样例 Markdown，可直接写入索引。", "success");
});

document.querySelector("#fill-query").addEventListener("click", () => {
  searchInput.value = sampleQuery;
});

resetButton.addEventListener("click", async () => {
  toggleBusy(resetButton, true);
  try {
    const response = await fetch("/reset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "重置失败");
    }
    markdownInput.value = "";
    searchInput.value = "";
    setStatus("演示数据已清空。", "success");
    candidateBrief.innerHTML = `<div class="brief-empty">导入后会显示候选人姓名、年限和生成的检索块数量。</div>`;
    resetNormalizationPanel();
    querySummary.textContent = "尚未执行查询。";
    queryChips.innerHTML = `<span class="chip chip-muted">等待查询解析</span>`;
    resultsRoot.className = "results-empty";
    resultsRoot.textContent = "先导入候选人，再执行检索。";
    resultsMeta.textContent = `当前候选人数量 ${payload.candidate_count}。`;
  } catch (error) {
    setStatus(error.message || "重置失败", "error");
  } finally {
    toggleBusy(resetButton, false);
  }
});

document.querySelectorAll(".preset-chip").forEach((button) => {
  button.addEventListener("click", () => {
    searchInput.value = button.dataset.query || "";
  });
});

document.querySelector("#ingest-button").addEventListener("click", async () => {
  const markdownText = markdownInput.value.trim();
  if (!markdownText) {
    setStatus("请先输入或加载候选人 Markdown。", "error");
    return;
  }

  toggleBusy(ingestButton, true);
  setStatus("正在写入索引...", "");
  try {
    const response = await fetch("/ingest", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ markdown_text: markdownText }),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "导入失败");
    }
    setStatus(
      `已写入候选人 ${payload.candidate.name}，生成 ${payload.chunk_count} 个检索文本块。`,
      "success",
    );
    renderCandidateBrief(payload);
  } catch (error) {
    setStatus(error.message || "导入失败", "error");
  } finally {
    toggleBusy(ingestButton, false);
  }
});

document.querySelector("#search-button").addEventListener("click", async () => {
  const query = searchInput.value.trim();
  if (!query) {
    querySummary.textContent = "请输入搜索需求。";
    return;
  }

  toggleBusy(searchButton, true);
  querySummary.textContent = "正在执行检索...";
  resultsMeta.textContent = "等待结果返回。";
  try {
    const response = await fetch("/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k: 5 }),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "检索失败");
    }
    renderQuerySummary(payload.query_parse);
    renderQueryChips(payload.query_parse);
    renderResults(payload.results, payload.search_meta);
  } catch (error) {
    querySummary.textContent = error.message || "检索失败";
    resultsMeta.textContent = "检索未完成。";
  } finally {
    toggleBusy(searchButton, false);
  }
});

function toggleBusy(button, isBusy) {
  button.disabled = isBusy;
  if (button.id === "ingest-button") {
    button.textContent = isBusy ? "写入中..." : "写入索引";
  }
  if (button.id === "search-button") {
    button.textContent = isBusy ? "检索中..." : "开始检索";
  }
  if (button.id === "reset-button") {
    button.textContent = isBusy ? "重置中..." : "Reset Demo Data";
  }
}

function setStatus(message, mode) {
  ingestStatus.textContent = message;
  ingestStatus.className = "status-box";
  if (mode === "success") ingestStatus.classList.add("status-success");
  if (mode === "error") ingestStatus.classList.add("status-error");
}

function renderCandidateBrief(payload) {
  candidateBrief.innerHTML = `
    <div class="brief-grid fade-in">
      <div class="brief-card">
        <span>候选人</span>
        <strong>${payload.candidate.name}</strong>
      </div>
      <div class="brief-card">
        <span>经验年限</span>
        <strong>${payload.candidate.years_experience} 年</strong>
      </div>
      <div class="brief-card">
        <span>检索块</span>
        <strong>${payload.chunk_count} 个</strong>
      </div>
      <div class="brief-card">
        <span>统一化模式</span>
        <strong>${payload.normalization_mode}</strong>
      </div>
    </div>
  `;
  renderNormalizationPanel(payload);
}

function renderQuerySummary(parsed) {
  const fragments = [];
  if (parsed.required_skills?.length) {
    fragments.push(`技能: ${parsed.required_skills.join(", ")}`);
  }
  const scoreKeys = Object.keys(parsed.score_filters || {});
  if (scoreKeys.length) {
    fragments.push(
      `评分约束: ${scoreKeys.map((key) => `${displayDimension(key)} >= ${parsed.score_filters[key]}`).join(" / ")}`,
    );
  }
  const preferenceKeys = Object.keys(parsed.preferences || {}).filter((key) => parsed.preferences[key]);
  if (preferenceKeys.length) {
    fragments.push(`偏好: ${preferenceKeys.map(displayPreference).join(", ")}`);
  }
  fragments.push(`语义查询: ${parsed.semantic_query}`);
  querySummary.textContent = fragments.join(" | ");
}

function renderQueryChips(parsed) {
  queryChips.innerHTML = "";
  const chips = [];

  (parsed.required_skills || []).forEach((skill) => chips.push(`技能 ${skill}`));

  Object.entries(parsed.score_filters || {}).forEach(([dimension, score]) => {
    chips.push(`${displayDimension(dimension)} >= ${score}`);
  });

  Object.entries(parsed.preferences || {})
    .filter(([, value]) => value)
    .forEach(([preference]) => chips.push(`偏好 ${displayPreference(preference)}`));

  if (!chips.length) {
    queryChips.innerHTML = `<span class="chip chip-muted">未识别出明确结构化条件，按语义检索执行</span>`;
    return;
  }

  chips.forEach((label) => {
    const chip = document.createElement("span");
    chip.className = "chip fade-in";
    chip.textContent = label;
    queryChips.appendChild(chip);
  });
}

function renderResults(results, meta = {}) {
  resultsRoot.innerHTML = "";
  resultsRoot.className = "";
  if (!results.length) {
    resultsRoot.className = "results-empty";
    resultsRoot.textContent = "没有匹配结果。请检查是否已导入候选人，或适当放宽约束。";
    resultsMeta.textContent = meta.total_candidates
      ? `扫描 ${meta.total_candidates} 名候选人，0 条结果。`
      : "0 条结果。";
    return;
  }
  resultsRoot.className = "results-list";

  const topScore = Math.round(results[0].match_score);
  const considered = meta.considered_candidates ?? results.length;
  const total = meta.total_candidates ?? considered;
  resultsMeta.textContent = `扫描 ${total} 名候选人，进入重排 ${considered} 人，返回 ${results.length} 条结果，最高匹配度 ${topScore}%。`;

  results.forEach((result, index) => {
    const node = resultTemplate.content.firstElementChild.cloneNode(true);
    node.classList.add("fade-in");
    node.style.animationDelay = `${index * 50}ms`;
    node.querySelector(".result-name").textContent = result.name;
    node.querySelector(".result-submeta").textContent = `候选人 ID ${result.candidate_id}`;
    node.querySelector(".score-value").textContent = `${Math.round(result.match_score)}%`;
    node.querySelector(".score-fill").style.width = `${Math.max(0, Math.min(result.match_score, 100))}%`;

    const reasonList = node.querySelector(".reason-list");
    result.reasons.forEach((reason) => {
      const item = document.createElement("li");
      item.textContent = reason;
      reasonList.appendChild(item);
    });

    const evidenceList = node.querySelector(".evidence-list");
    (result.evidences || []).forEach((evidence) => {
      const item = document.createElement("div");
      item.className = "evidence-item";
      item.innerHTML = `
        <span class="evidence-tag">${evidence.label}</span>
        <p class="evidence-snippet">${evidence.snippet}</p>
      `;
      evidenceList.appendChild(item);
    });

    resultsRoot.appendChild(node);
  });
}

function displayDimension(dimension) {
  const mapping = {
    stress_tolerance: "抗压能力",
    python: "Python 熟练度",
    communication: "沟通表达",
  };
  return mapping[dimension] || dimension;
}

function displayPreference(preference) {
  const mapping = {
    high_concurrency: "高并发经验",
    Kafka: "Kafka 经验",
  };
  return mapping[preference] || preference;
}

function renderNormalizationPanel(payload) {
  const mode = payload.normalization_mode || "unknown";
  normalizationBadge.textContent = mode;
  normalizationBadge.className = `mode-badge ${modeClass(mode)}`;
  if (payload.normalization_error) {
    normalizationMeta.textContent = `统一化错误: ${payload.normalization_error}`;
  } else {
    normalizationMeta.textContent = `Provider: ${payload.normalizer_provider}。当前请求已通过统一化层进入解析。`;
  }
  normalizedPreview.textContent = payload.normalized_markdown || "无统一化结果。";
}

function resetNormalizationPanel() {
  normalizationBadge.textContent = "等待导入";
  normalizationBadge.className = "mode-badge mode-idle";
  normalizationMeta.textContent = "原始简历会先被统一化，再进入解析与入库。";
  normalizedPreview.textContent = "等待导入。";
}

function modeClass(mode) {
  if (mode.includes("success")) return "mode-success";
  if (mode.includes("fallback")) return "mode-warn";
  if (mode.includes("error")) return "mode-error";
  return "mode-idle";
}
