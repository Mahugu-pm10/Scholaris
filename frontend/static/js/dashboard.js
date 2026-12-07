// Renders the two dashboard charts (semester trend, subject averages) from
// data embedded server-side, so the dashboard works with a single page load.
(function () {
  const dataEl = document.getElementById("dashboard-data");
  if (!dataEl || typeof Chart === "undefined") return;

  const data = JSON.parse(dataEl.textContent);
  const INK = "#1C2541";
  const GOLD = "#B8862E";
  const GARNET = "#8C3547";
  const FOREST = "#3F6B4F";
  const LINE = "#E1E3EC";

  Chart.defaults.font.family = "Inter, sans-serif";
  Chart.defaults.color = "#5B6072";

  const semesterCanvas = document.getElementById("semesterChart");
  if (semesterCanvas && data.semesters && data.semesters.length) {
    new Chart(semesterCanvas, {
      type: "line",
      data: {
        labels: data.semesters.map((s) => s.label),
        datasets: [
          {
            label: "Semester average (%)",
            data: data.semesters.map((s) => s.average),
            borderColor: GOLD,
            backgroundColor: "rgba(184,134,46,0.12)",
            fill: true,
            tension: 0.25,
            pointBackgroundColor: GOLD,
            pointRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
          y: { min: 0, max: 100, grid: { color: LINE } },
          x: { grid: { display: false } },
        },
      },
    });
  }

  const subjectCanvas = document.getElementById("subjectChart");
  if (subjectCanvas && data.subjects && data.subjects.length) {
    const colors = data.subjects.map((s) =>
      s.average < 50 ? GARNET : s.average >= 70 ? FOREST : INK
    );
    new Chart(subjectCanvas, {
      type: "bar",
      data: {
        labels: data.subjects.map((s) => s.unit_name),
        datasets: [
          {
            label: "Average (%)",
            data: data.subjects.map((s) => s.average),
            backgroundColor: colors,
            borderRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
          y: { min: 0, max: 100, grid: { color: LINE } },
          x: { grid: { display: false }, ticks: { autoSkip: false, maxRotation: 40, minRotation: 0 } },
        },
      },
    });
  }
})();
