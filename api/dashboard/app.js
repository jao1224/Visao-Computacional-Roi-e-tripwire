// api/dashboard/app.js — séries temporais e histograma via Chart.js CDN

let chartSerie = null;
let chartHist = null;
let filtroManual = false;
let extrasVisiveis = false;
const local = d => d.toLocaleString('sv-SE').replace(' ', 'T').slice(0, 16);

async function carregarZonas() {
  const resp = await fetch('/config/zonas');
  const zonas = await resp.json();
  const select = document.getElementById('zona-select');
  select.innerHTML = '';
  zonas.forEach(z => {
    const opt = document.createElement('option');
    opt.value = z.id;
    opt.textContent = z.nome || z.codigo_zona;
    select.appendChild(opt);
  });
}

function paramsPeriodo(zona) {
  const params = new URLSearchParams({ zona_id: zona });
  // Sem filtro manual, "fim" acompanha o relógio: janela nova não pode ficar fora da série.
  if (!filtroManual) document.getElementById('fim-input').value = local(new Date());
  const inicio = document.getElementById('inicio-input').value;
  const fim = document.getElementById('fim-input').value;
  if (inicio) params.set('inicio', new Date(inicio).toISOString());
  if (filtroManual && fim) params.set('fim', new Date(fim).toISOString());
  return params;
}

function alternarExtras() {
  extrasVisiveis = !extrasVisiveis;
  if (chartSerie) {
    chartSerie.setDatasetVisibility(1, extrasVisiveis);
    chartSerie.setDatasetVisibility(2, extrasVisiveis);
    chartSerie.update();
  }
  document.getElementById('toggle-extras').textContent =
    extrasVisiveis ? 'Ocultar pico e área' : 'Mostrar pico e área';
}

async function atualizarSeries() {
  const zona = document.getElementById('zona-select').value;
  const gran = document.getElementById('gran-select').value;
  const params = paramsPeriodo(zona);
  params.set('granularidade', gran);

  const resp = await fetch(`/metricas/series?${params}`);
  const dados = await resp.json();

  const ctx = document.getElementById('chart-series').getContext('2d');
  if (chartSerie) chartSerie.destroy();
  chartSerie = new Chart(ctx, {
    type: 'line',
    data: {
      labels: dados.map(d => new Date(d.periodo).toLocaleString('pt-BR')),
      datasets: [
        {
          label: 'Média (pessoas)',
          data: dados.map(d => d.ocupacao_media),
          borderColor: '#4cc2ff',
          backgroundColor: 'rgba(76,194,255,.12)',
          tension: 0.35, fill: true, pointRadius: 2, pointHoverRadius: 5,
        },
        {
          label: 'Pico (pessoas)',
          data: dados.map(d => d.ocupacao_maxima),
          borderColor: '#ffb454',
          borderDash: [5, 4],
          tension: 0.35, fill: false, pointRadius: 2, pointHoverRadius: 5,
        },
        {
          label: 'Área ocupada (%)',
          data: dados.map(d => d.pct_area_media),
          yAxisID: 'yArea',
          borderColor: '#3ddc97',
          borderDash: [2, 3],
          tension: 0.35, fill: false, pointRadius: 2, pointHoverRadius: 5,
        },
      ]
    },
    options: {
      responsive: true,
      plugins: {
        legend: {
          display: true, onClick: () => false,
          labels: {
            color: '#8b95a9', boxWidth: 14, font: { size: 11 },
            filter: item => item.datasetIndex === 0 || extrasVisiveis,
          },
        },
      },
      scales: {
        y: { beginAtZero: true, grid: { color: '#232a3a' }, ticks: { color: '#8b95a9' } },
        yArea: {
          position: 'right', beginAtZero: true, suggestedMax: 25,
          grid: { drawOnChartArea: false },
          ticks: { color: '#3ddc97', callback: v => `${v}%` },
        },
        x: { grid: { display: false }, ticks: { color: '#8b95a9', maxRotation: 0, autoSkipPadding: 20 } }
      }
    }
  });
  // Visibilidade vive no meta do Chart.js: reaplicar depois de recriar o gráfico.
  chartSerie.setDatasetVisibility(1, extrasVisiveis);
  chartSerie.setDatasetVisibility(2, extrasVisiveis);

  await atualizarHistograma(zona);
}

async function atualizarHistograma(zona) {
  const resp = await fetch(`/metricas/histograma?${paramsPeriodo(zona)}`);
  const dados = await resp.json();

  const ctx = document.getElementById('chart-hist').getContext('2d');
  if (chartHist) chartHist.destroy();
  chartHist = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: dados.map(d => d.faixa),
      datasets: [{
        label: 'Janelas',
        data: dados.map(d => d.contagem),
        backgroundColor: ['#4cc2ff55', '#4cc2ffaa', '#ffb454aa', '#ffb454ff'],
        borderColor: ['#4cc2ff', '#4cc2ff', '#ffb454', '#ffb454'],
        borderWidth: 1,
        borderRadius: 4,
      }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: { beginAtZero: true, ticks: { stepSize: 1, color: '#8b95a9' }, grid: { color: '#232a3a' } },
        x: { ticks: { color: '#8b95a9' }, grid: { display: false } }
      }
    }
  });
}

// Inicializa ao carregar a página
document.addEventListener('DOMContentLoaded', async () => {
  await carregarZonas();
  // datetime-local é hora local: preencher com UTC deslocaria o filtro em 3h.
  const agora = new Date();
  document.getElementById('inicio-input').value = local(new Date(agora - 86400000));
  document.getElementById('fim-input').value = local(agora);
  ['inicio-input', 'fim-input'].forEach(id =>
    document.getElementById(id).addEventListener('change', () => { filtroManual = true; }));
  await atualizarSeries();
});
