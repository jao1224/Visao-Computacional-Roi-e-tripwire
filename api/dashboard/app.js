// api/dashboard/app.js — séries temporais e histograma via Chart.js CDN

let chartSerie = null;
let chartHist = null;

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

async function atualizarSeries() {
  const zona = document.getElementById('zona-select').value;
  const gran = document.getElementById('gran-select').value;
  const inicio = document.getElementById('inicio-input').value;
  const fim = document.getElementById('fim-input').value;

  const params = new URLSearchParams({ zona_id: zona, granularidade: gran });
  if (inicio) params.set('inicio', new Date(inicio).toISOString());
  if (fim) params.set('fim', new Date(fim).toISOString());

  const resp = await fetch(`/metricas/series?${params}`);
  const dados = await resp.json();

  const ctx = document.getElementById('chart-series').getContext('2d');
  if (chartSerie) chartSerie.destroy();
  chartSerie = new Chart(ctx, {
    type: 'line',
    data: {
      labels: dados.map(d => new Date(d.periodo).toLocaleString('pt-BR')),
      datasets: [{
        label: 'Ocupação média (pessoas)',
        data: dados.map(d => d.ocupacao_media),
        borderColor: '#4cc2ff',
        backgroundColor: 'rgba(76,194,255,.12)',
        tension: 0.35,
        fill: true,
        pointRadius: 2,
        pointHoverRadius: 5,
      }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: { beginAtZero: true, grid: { color: '#232a3a' }, ticks: { color: '#8b95a9' } },
        x: { grid: { display: false }, ticks: { color: '#8b95a9', maxRotation: 0, autoSkipPadding: 20 } }
      }
    }
  });

  await atualizarHistograma(zona);
}

async function atualizarHistograma(zona) {
  const resp = await fetch(`/metricas/histograma?zona_id=${zona}`);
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
  // Preenche data fim com agora e início com 24h atrás como padrão
  const agora = new Date();
  const ontemStr = new Date(agora - 86400000).toISOString().slice(0, 16);
  const agoraStr = agora.toISOString().slice(0, 16);
  document.getElementById('inicio-input').value = ontemStr;
  document.getElementById('fim-input').value = agoraStr;
  await atualizarSeries();
});
