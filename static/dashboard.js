// ================= Dashboard.js =================

// ---- THEME TOGGLE ----
const themeToggle = document.getElementById("themeToggle");
if (themeToggle) {
  themeToggle.addEventListener("click", () => {
    document.body.classList.toggle("dark");
    localStorage.setItem("theme", document.body.classList.contains("dark") ? "dark" : "light");
  });
}

// Persist theme
if (localStorage.getItem("theme") === "dark") {
  document.body.classList.add("dark");
}

// ---- PROJECT PROGRESS CHART (Chart.js) ----
document.addEventListener("DOMContentLoaded", () => {
  const ctx = document.getElementById("projectChart");
  if (!ctx) return;

  const labels = JSON.parse(ctx.dataset.labels);
  const progress = JSON.parse(ctx.dataset.progress);

  new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Completion (%)',
        data: progress,
        borderWidth: 1
      }]
    },
    options: {
      scales: { y: { beginAtZero: true, max: 100 } },
      plugins: { legend: { display: false } }
    }
  });
});
